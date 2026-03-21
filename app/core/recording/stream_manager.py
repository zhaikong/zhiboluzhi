import asyncio
import glob
import re
import os
import shutil
import subprocess
import time
from datetime import datetime
from typing import TypeVar

from ...messages import desktop_notify, message_pusher
from ...models.media.video_quality_model import VideoQuality
from ...models.recording.recording_status_model import RecordingStatus
from ...models.recording.recording_error_model import RecordingErrorDetail, RecordingErrorType
from ...utils import utils
from ...utils.logger import logger
from ...scripts.ffmpeg_install import get_ffmpeg_exe
from ...scripts.node_install import check_nodejs_installed, install_nodejs
from ..media import ffmpeg_builders
from ..media.direct_downloader import DirectStreamDownloader
from ..platforms import platform_handlers
from ..platforms.platform_handlers import StreamData
from ..runtime.process_manager import BackgroundService
from ...utils.power_manager import prevent_sleep, allow_sleep
from ..media.intro_manager import IntroManager
from .recording_runtime import NullRecordingRuntime
from .recording_service_context import RecordingServiceContext

# DEBUG MARKER
logger.info("DEBUG_MARKER: Optimized video composition - TS-first merge with zero re-encoding")

T = TypeVar("T")


class LiveStreamRecorder:
    DEFAULT_SEGMENT_TIME = "1800"
    DEFAULT_SAVE_FORMAT = "mp4"
    DEFAULT_QUALITY = VideoQuality.OD

    def __init__(self, app, recording, recording_info, service_context: RecordingServiceContext | None = None):
        self.app = app
        self.context = service_context
        self.settings = self.context.settings if self.context else app.settings
        self.runtime = getattr(app, "record_runtime", None) or NullRecordingRuntime()
        self.recording = recording
        self.recording_info = recording_info
        self.subprocess_start_info = (
            self.context.subprocess_start_info if self.context else app.subprocess_start_up_info
        )
        self.should_stop = False  # manually stopped

        self.user_config = self.settings.user_config
        self.account_config = self.settings.accounts_config
        self.platform_key = self._get_info("platform_key")
        self.cookies = self._resolve_platform_cookies()

        self.platform = self._get_info("platform")
        self.live_url = self._get_info("live_url")
        self.output_dir = self._get_info("output_dir")
        self.segment_record = self._get_info("segment_record", default=False)
        self.segment_time = self._get_info("segment_time", default=self.DEFAULT_SEGMENT_TIME)
        self.quality = self._get_info("quality", default=self.DEFAULT_QUALITY)
        self.save_format = self._get_info("save_format", default=self.DEFAULT_SAVE_FORMAT).lower()
        self.proxy = self.is_use_proxy()
        self.direct_downloader = None
        self.min_valid_recording_duration = 25
        self.recording_start_time = 0
        self.start_intro_text = None  # Text for the intro video
        self.pre_generated_intro_path = None  # 预生成的时间认证视频路径
        self.intro_manager = IntroManager(app)  # 片头管理器
        os.makedirs(self.output_dir, exist_ok=True)
        if self.context:
            self.context.add_language_observer(self)
        else:
            self.app.language_manager.add_observer(self)
        self._ = {}
        self.load()

    def _resolve_platform_cookies(self) -> str | None:
        cookie_keys = [self.platform_key, f"{self.platform_key}_cookie"]
        if self.platform_key == "kuaishou":
            cookie_keys.insert(1, "kuaishou_cookie")
        for key in cookie_keys:
            value = self.settings.cookies_config.get(key)
            if value:
                return value
        return None

    def load(self):
        language = self.context.get_language() if self.context else self.app.language_manager.language
        for key in ("recording_manager", "stream_manager"):
            self._.update(language.get(key, {}))

    def _schedule(self, callback, *args):
        return self.runtime.schedule(callback, *args)

    def _persist_recordings(self):
        if self.context:
            return self.context.schedule_persist_recordings()
        return self._schedule(self.app.record_manager.persist_recordings)

    def _recording_enabled(self) -> bool:
        return self.context.recording_enabled if self.context else self.app.recording_enabled

    def _add_process(self, process) -> None:
        if self.context:
            self.context.add_process(process)
        else:
            self.app.add_ffmpeg_process(process)

    def _stop_recording(self) -> None:
        if self.context:
            self.context.stop_recording(self.recording)
        else:
            self.app.record_manager.stop_recording(self.recording)

    def _schedule_check_if_live(self):
        if self.context:
            return self.context.schedule_check_if_live(self.recording)
        return self._schedule(self.app.record_manager.check_if_live, self.recording)

    def _is_kuaishou_portrait_video(self, width: int, height: int) -> bool:
        return self.platform_key == "kuaishou" and height > width

    async def _build_ts_to_mp4_audio_args(self, media_path: str) -> list[str]:
        props = await self.intro_manager.probe_file(media_path)
        if not props:
            return ["-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2"]

        audio_stream = next(
            (stream for stream in props.get("streams", []) if stream.get("codec_type") == "audio"),
            None,
        )
        if not audio_stream:
            return ["-an"]

        sample_rate = str(audio_stream.get("sample_rate", "44100"))
        bit_rate = audio_stream.get("bit_rate", "128000")
        try:
            bit_rate_kbps = f"{max(64, int(int(bit_rate) / 1000))}k"
        except (TypeError, ValueError, ZeroDivisionError):
            bit_rate_kbps = "128k"

        # 快手竖屏 TS -> MP4 主要问题出在音频封装阶段，统一重写 AAC 更稳。
        return ["-c:a", "aac", "-b:a", bit_rate_kbps, "-ar", sample_rate, "-ac", "2"]

    async def _sync_recording_ui(self, *, message: str | None = None, publish: bool = True, **snackbar_kwargs):
        try:
            await self.runtime.update_card(self.recording)
            if publish:
                self.runtime.publish_recording_update(self.recording)
            if message:
                await self.runtime.show_snack_bar(message, **snackbar_kwargs)
        except Exception as exc:
            logger.debug(f"Failed to sync recording UI: {exc}")

    def _get_info(self, key: str, default: T = None) -> T:
        return self.recording_info.get(key, default) or default

    def set_recording_error(self, error_detail: RecordingErrorDetail) -> None:
        """
        Set recording error with detailed information.

        This method:
        1. Sets the error_details property on the recording
        2. Sets the status_info to RECORDING_ERROR
        3. Logs the error with appropriate level
        4. Persists the recording state

        Args:
            error_detail: The detailed error information
        """
        self.recording.error_details = error_detail
        self.recording.status_info = RecordingStatus.RECORDING_ERROR

        # Log the error with technical details if available
        if error_detail.technical_details:
            logger.error(f"Recording error [{error_detail.error_type.value}]: {error_detail.message} - {error_detail.technical_details}")
        else:
            logger.error(f"Recording error [{error_detail.error_type.value}]: {error_detail.message}")

        # Log troubleshooting hint if available
        if error_detail.troubleshooting_hint:
            logger.info(f"Troubleshooting hint: {error_detail.troubleshooting_hint}")

    def is_use_proxy(self):
        default_proxy_platform = self.user_config.get("default_platform_with_proxy", "")
        proxy_list = default_proxy_platform.replace("，", ",").replace(" ", "").split(",")
        if self.user_config.get("enable_proxy") and self.platform_key in proxy_list:
            self.proxy = self.user_config.get("proxy_address")
            return self.proxy

    def _get_filename(self, stream_info: StreamData) -> str:
        live_title = None
        stream_info.title = utils.clean_name(stream_info.title, None)
        if self.user_config.get("filename_includes_title") and stream_info.title:
            stream_info.title = self._clean_and_truncate_title(stream_info.title)
            live_title = stream_info.title

        if self.recording.streamer_name and self.recording.streamer_name != self._["live_room"]:
            stream_info.anchor_name = utils.clean_name(self.recording.streamer_name)
        else:
            stream_info.anchor_name = utils.clean_name(stream_info.anchor_name, self._["live_room"])

        now = time.strftime("%Y-%m-%d_%H-%M-%S", time.localtime())

        custom_template = self.user_config.get("custom_filename_template")
        if custom_template:
            filename = custom_template
            filename = filename.replace("{anchor_name}", stream_info.anchor_name or "")
            filename = filename.replace("{title}", live_title or "")
            filename = filename.replace("{time}", now)
            filename = filename.replace("{platform}", stream_info.platform or "")

            while "__" in filename:
                filename = filename.replace("__", "_")

            filename = filename.strip("_")

            if not filename:
                full_filename = "_".join([i for i in (stream_info.anchor_name, live_title, now) if i])
            else:
                full_filename = filename
        else:
            full_filename = "_".join([i for i in (stream_info.anchor_name, live_title, now) if i])

        return full_filename

    def _get_output_dir(self, stream_info: StreamData) -> str:
        if self.recording.recording_dir:
            # 检查日期是否匹配
            if self.user_config.get("folder_name_time"):
                current_date = datetime.today().strftime("%Y-%m-%d")
                if current_date in self.recording.recording_dir:
                    return self.recording.recording_dir
            else:
                return self.recording.recording_dir

        # 生成新的录制目录
        now = datetime.today().strftime("%Y-%m-%d_%H-%M-%S")
        output_dir = self.output_dir.rstrip("/").rstrip("\\")

        # 平台目录
        if self.user_config.get("folder_name_platform"):
            output_dir = os.path.join(output_dir, stream_info.platform)

        # 主播目录
        if self.user_config.get("folder_name_author"):
            output_dir = os.path.join(output_dir, stream_info.anchor_name)

        # 按原有逻辑
        if self.user_config.get("folder_name_time"):
            output_dir = os.path.join(output_dir, now[:10])
        if self.user_config.get("folder_name_title") and stream_info.title:
            live_title = self._clean_and_truncate_title(stream_info.title)
            if self.user_config.get("folder_name_time"):
                output_dir = os.path.join(output_dir, f"{live_title}_{stream_info.anchor_name}")
            else:
                output_dir = os.path.join(output_dir, f"{now[:10]}_{live_title}")

        os.makedirs(output_dir, exist_ok=True)
        self.recording.recording_dir = output_dir
        self._persist_recordings()
        return output_dir

    def _get_save_path(self, filename: str, use_direct_download: bool = False) -> str:
        suffix = self.save_format
        suffix = "_%03d." + suffix if self.segment_record and not use_direct_download else "." + suffix
        save_file_path = os.path.join(self.output_dir, filename + suffix).replace(" ", "_")
        return save_file_path.replace("\\", "/")

    @staticmethod
    def _clean_and_truncate_title(title: str) -> str | None:
        if not title:
            return None
        cleaned_title = title[:30].replace("，", ",").replace(" ", "")
        return cleaned_title

    @property
    def is_flv_preferred_platform(self):
        return self.platform_key in {"douyin", "tiktok"}

    def _select_source_url(self, stream_info: StreamData):
        if (
                self.user_config.get("default_live_source") != "HLS"
                and self.is_flv_preferred_platform
        ):
            codec = utils.get_query_params(stream_info.flv_url, "codec")
            if codec and codec[0] == 'h265':
                logger.warning("FLV is not supported for h265 codec, use HLS source instead")
            else:
                return stream_info.flv_url

        return stream_info.record_url

    def _get_record_url(self, stream_info: StreamData):

        url = self._select_source_url(stream_info)

        http_record_list = ["shopee", "migu"]
        if self.user_config.get("force_https_recording") and url.startswith("http://"):
            url = url.replace("http://", "https://")

        if self.platform_key in http_record_list:
            url = url.replace("https://", "http://")
        return url

    def set_preview_url(self, stream_info: StreamData):
        self.recording.preview_url = stream_info.m3u8_url or stream_info.flv_url

    def _get_record_format(self, stream_info: StreamData):
        use_flv_record = ["shopee"]
        if stream_info.flv_url:
            if self.platform_key in use_flv_record or self.recording.flv_use_direct_download:
                self.save_format = "flv"
                self.recording.record_format = self.save_format
                self.recording.segment_record = False
                return self.save_format, True

            elif self.save_format == "flv":
                codec = utils.get_query_params(stream_info.flv_url, "codec")
                if codec and codec[0] == 'h265':
                    logger.warning("FLV is not supported for h265 codec, use TS format instead")
                    self.save_format = "ts"

        return self.save_format, False

    async def fetch_stream(self) -> StreamData:
        logger.info(f"Live URL: {self.live_url}")
        logger.info(f"Use Proxy: {self.proxy or None}")
        self.recording.use_proxy = bool(self.proxy)
        handler = platform_handlers.get_platform_handler(
            live_url=self.live_url,
            proxy=self.proxy,
            cookies=self.cookies,
            record_quality=self.quality,
            platform=self.platform,
            username=self.account_config.get(self.platform_key, {}).get("username"),
            password=self.account_config.get(self.platform_key, {}).get("password"),
            account_type=self.account_config.get(self.platform_key, {}).get("account_type")
        )

        max_attempts = 3 if self.platform_key in {"douyin", "kuaishou"} else 1
        stream_info = None
        for attempt in range(1, max_attempts + 1):
            stream_info = await handler.get_stream_info(self.live_url)
            is_retryable_error = (
                isinstance(stream_info, utils.StreamFetchError)
                and stream_info.error_type in {"rate_limited", "js_error", "unknown"}
                and attempt < max_attempts
            )
            if not is_retryable_error:
                break
            delay_seconds = min(attempt * 2, 5)
            logger.warning(
                f"Retry fetch stream for {self.platform_key}: attempt={attempt}/{max_attempts}, "
                f"error_type={stream_info.error_type}, delay={delay_seconds}s"
            )
            await asyncio.sleep(delay_seconds)
        self.recording.is_checking = False
        return stream_info

    async def start_recording(self, stream_info: StreamData):
        """
        Construct ffmpeg recording parameters and start recording
        """

        self.save_format, use_direct_download = self._get_record_format(stream_info)
        filename = self._get_filename(stream_info)
        self.output_dir = self._get_output_dir(stream_info)
        save_path = self._get_save_path(filename, use_direct_download)
        logger.info(f"Save Path: {save_path}")
        self.recording.recording_dir = os.path.dirname(save_path)
        os.makedirs(self.recording.recording_dir, exist_ok=True)
        record_url = self._get_record_url(stream_info)
        self.set_preview_url(stream_info)

        try:
            old_recorder = self.context.get_active_recorder(self.recording.rec_id) if self.context else None
            if old_recorder:
                logger.warning(
                    f"Found existing recorder instance for {self.recording.rec_id}, id: {id(old_recorder)}, stopping it"
                )
                old_recorder.request_stop()

                await asyncio.sleep(1)
            
            if self.context:
                self.context.set_active_recorder(self.recording.rec_id, self)
            else:
                self.app.record_manager.active_recorders[self.recording.rec_id] = self
            logger.info(f"Saved recorder instance for {self.recording.rec_id}, id: {id(self)}")
        except Exception as e:
            logger.error(f"Failed to save recorder instance: {e}")

        if use_direct_download:
            logger.info(f"Use Direct Downloader to Download FLV Stream: {record_url}")
            headers = {}
            header_params = self.get_headers_params(record_url, self.platform_key)
            if header_params:
                key, value = header_params.split(":", 1)
                headers[key] = value

            self.direct_downloader = DirectStreamDownloader(
                record_url=record_url,
                save_path=save_path,
                headers=headers,
                proxy=self.proxy
            )

            self._schedule(
                self.start_direct_download,
                stream_info.anchor_name,
                self.live_url,
                record_url,
                save_path,
                self.save_format,
                self.user_config.get("custom_script_command")
            )
        else:
            ffmpeg_builder = ffmpeg_builders.create_builder(
                self.save_format,
                record_url=record_url,
                proxy=self.proxy,
                segment_record=self.segment_record,
                segment_time=self.segment_time,
                full_path=save_path,
                headers=self.get_headers_params(record_url, self.platform_key)
            )
            ffmpeg_command = ffmpeg_builder.build_command()
            
            # 使用绝对路径替换 ffmpeg 命令（解决打包环境 PATH 问题）
            ffmpeg_exe = get_ffmpeg_exe()
            if ffmpeg_command and ffmpeg_command[0] == "ffmpeg":
                ffmpeg_command[0] = ffmpeg_exe
                logger.debug(f"Using absolute ffmpeg path: {ffmpeg_exe}")

            logger.info(f"FFmpeg Command: {ffmpeg_command}")
            logger.info(f"Save Path: {save_path}")
            logger.info(f"CWD: {os.getcwd()}")

            # 直接await执行start_ffmpeg，避免run_task可能的静默失败
            try:
                await self.start_ffmpeg(
                    stream_info.anchor_name,
                    self.live_url,
                    record_url,
                    ffmpeg_command,
                    self.save_format,
                    self.user_config.get("custom_script_command")
                )
            except Exception as e:
                import traceback
                error_details = traceback.format_exc()
                logger.error(f"Failed to start FFmpeg recording: {e}")
                logger.error(f"Traceback: {error_details}")

                # Set detailed error
                error_detail = RecordingErrorDetail.create_ffmpeg_start_failed(
                    command=" ".join(ffmpeg_command) if ffmpeg_command else "unknown",
                    error_message=str(e)
                )
                self.set_recording_error(error_detail)

                # 清理 active_recorders，避免阻塞后续的直播状态检测
                await self.remove_active_recorder()
                self.recording.is_recording = False

        # 获取录制开始时间（用于日志记录）
        if self.user_config.get("time_proof_enabled", False):
            try:
                self.start_intro_text = await self.intro_manager.get_beijing_time()
                logger.info(f"Recording start time: {self.start_intro_text}")
                # 注释：不再预生成片头，因为无法预知视频分辨率
                # 片头将在录制结束后根据实际视频参数生成
                # self.app.page.run_task(self._pre_generate_intro, save_path)
            except Exception as e:
                logger.warning(f"Failed to get Beijing time for intro: {e}")
                self.start_intro_text = f"Recording Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    async def remove_active_recorder(self):
        try:
            if self.context:
                self.context.remove_active_recorder(self.recording.rec_id)
            elif self.recording.rec_id in self.app.record_manager.active_recorders:
                del self.app.record_manager.active_recorders[self.recording.rec_id]
            logger.info(f"Removed recorder from active_recorders: {self.recording.rec_id}")
        except Exception as e:
            logger.error(f"Failed to remove recorder instance: {e}")

    async def _pre_generate_intro(self, save_file_path: str) -> None:
        """
        预生成时间校准片头视频（异步后台任务）
        使用通用参数生成，确保兼容性
        """
        try:
            output_dir = os.path.dirname(save_file_path)
            intro_path = os.path.join(output_dir, "pre_intro.mp4")

            # 获取配置
            time_proof_url = self.user_config.get("time_proof_url", "https://bjtime.org.cn")
            duration = int(self.user_config.get("time_proof_duration_seconds", 10))
            fps = int(self.user_config.get("time_proof_capture_fps", 30))

            logger.info(f"Pre-generating intro video: {intro_path}")

            # 使用通用参数生成（1920x1080, 30fps）
            success = await self.intro_manager.generate_time_proof_video(
                page_url=time_proof_url,
                output_path=intro_path,
                width=1920,
                height=1080,
                duration=duration,
                capture_fps=fps
            )

            if success:
                self.pre_generated_intro_path = intro_path
                logger.success(f"Pre-generated intro video saved: {intro_path}")
            else:
                logger.warning("Failed to pre-generate intro video")
                self.pre_generated_intro_path = None

        except Exception as e:
            logger.error(f"Error pre-generating intro: {e}")
            self.pre_generated_intro_path = None

    async def _generate_adaptive_intro_with_fps(self, video_path: str, target_fps: float) -> str:
        """
        根据视频分辨率和指定帧率生成匹配的片头
        用于确保片头和主视频帧率一致，避免卡顿

        Args:
            video_path: 主视频路径
            target_fps: 目标帧率（浮点数）

        Returns:
            生成的片头路径，失败返回 None
        """
        try:
            # 1. 探测原始视频参数
            props = await self.intro_manager.probe_file(video_path)
            if not props:
                logger.warning("Failed to probe video for adaptive intro")
                return None

            video_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "video"),
                None
            )

            if not video_stream:
                logger.warning("No video stream found in probe data")
                return None

            # 2. 提取分辨率参数
            width = video_stream.get("width", 1280)
            height = video_stream.get("height", 720)
            pix_fmt = video_stream.get("pix_fmt", "yuv420p")

            # 音频参数
            audio_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "audio"),
                None
            )
            sample_rate = str(audio_stream.get("sample_rate", "48000")) if audio_stream else "48000"
            channel_layout = audio_stream.get("channel_layout", "stereo") if audio_stream else "stereo"
            if channel_layout == "unknown":
                channels = audio_stream.get("channels", 2) if audio_stream else 2
                channel_layout = "stereo" if channels == 2 else "mono"
            
            # 提取音频比特率
            bit_rate = audio_stream.get("bit_rate", "192000") if audio_stream else "192000"
            try:
                bit_rate_kbps = str(int(int(bit_rate) / 1000)) + "k"
            except (ValueError, ZeroDivisionError):
                bit_rate_kbps = "192k"
            
            # 检测 AAC profile
            aac_profile = "aac"
            if audio_stream:
                audio_profile = audio_stream.get("profile", "LC").lower()
                if "he" in audio_profile or "aac_he" in audio_profile:
                    aac_profile = "aac_he"
                else:
                    aac_profile = "aac"

            # 3. 判断方向（竖屏 vs 横屏）
            is_portrait = width < height

            logger.info(f"Generating adaptive intro: {width}x{height} @ {target_fps}fps ({'portrait' if is_portrait else 'landscape'})")

            # 4. 生成片头
            output_dir = os.path.dirname(video_path)
            intro_path = os.path.join(output_dir, "temp_intro.mp4")

            # 获取时间证明配置
            time_proof_url = self.user_config.get("time_proof_url", "https://bjtime.org.cn")
            duration = int(self.user_config.get("time_proof_duration_seconds", 10))
            capture_fps = int(self.user_config.get("time_proof_capture_fps", 30))

            # 将帧率转换为字符串格式
            frame_rate_str = f"{int(target_fps)}/1"

            # 使用网页录制方法生成片头（录制 bjtime.org.cn 网页）
            success = await self.intro_manager.generate_webpage_recording(
                page_url=time_proof_url,
                output_path=intro_path,
                width=width,
                height=height,
                duration=duration,
                capture_fps=capture_fps,
                frame_rate=frame_rate_str,
                pix_fmt=pix_fmt,
                sample_rate=sample_rate,
                channel_layout=channel_layout,
                aac_profile=aac_profile,
                bit_rate=bit_rate_kbps
            )

            return intro_path if success else None

        except Exception as e:
            logger.error(f"Error generating adaptive intro with fps: {e}")
            return None

    async def _generate_adaptive_intro(self, video_path: str) -> str:
        """
        根据视频分辨率生成匹配的片头
        自适应手机竖屏/电脑横屏

        Returns:
            生成的片头路径，失败返回 None
        """
        try:
            # 1. 探测原始视频参数
            props = await self.intro_manager.probe_file(video_path)
            if not props:
                logger.warning("Failed to probe video for adaptive intro")
                return None

            video_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "video"),
                None
            )

            if not video_stream:
                logger.warning("No video stream found in probe data")
                return None

            # 2. 提取分辨率参数
            width = video_stream.get("width", 1280)
            height = video_stream.get("height", 720)
            pix_fmt = video_stream.get("pix_fmt", "yuv420p")
            frame_rate = video_stream.get("r_frame_rate", "30/1")
            if frame_rate == "0/0":
                frame_rate = "30/1"

            # 3. 判断方向（竖屏 vs 横屏）
            is_portrait = width < height

            # 4. 手机竖屏：调整片头为竖屏格式
            # 例如 1080x1920 → 片头也应该是 1080x1920（竖屏）
            if is_portrait:
                # 竖屏视频保持竖屏比例
                pass  # 保持 width < height
            else:
                # 横屏视频保持横屏比例
                pass  # 保持 width > height

            logger.info(f"Generating adaptive intro: {width}x{height} ({'portrait' if is_portrait else 'landscape'})")

            # 提取音频参数
            audio_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "audio"),
                None
            )
            sample_rate = str(audio_stream.get("sample_rate", "48000")) if audio_stream else "48000"
            channel_layout = audio_stream.get("channel_layout", "stereo") if audio_stream else "stereo"
            if channel_layout == "unknown":
                channels = audio_stream.get("channels", 2) if audio_stream else 2
                channel_layout = "stereo" if channels == 2 else "mono"
            
            # 提取音频比特率
            bit_rate = audio_stream.get("bit_rate", "192000") if audio_stream else "192000"
            try:
                bit_rate_kbps = str(int(int(bit_rate) / 1000)) + "k"
            except (ValueError, ZeroDivisionError):
                bit_rate_kbps = "192k"
            
            # 检测 AAC profile
            aac_profile = "aac"
            if audio_stream:
                audio_profile = audio_stream.get("profile", "LC").lower()
                if "he" in audio_profile or "aac_he" in audio_profile:
                    aac_profile = "aac_he"
                else:
                    aac_profile = "aac"

            # 5. 生成片头
            output_dir = os.path.dirname(video_path)
            intro_path = os.path.join(output_dir, "temp_intro.mp4")

            # 获取时间证明配置
            time_proof_url = self.user_config.get("time_proof_url", "https://bjtime.org.cn")
            duration = int(self.user_config.get("time_proof_duration_seconds", 10))
            capture_fps = int(self.user_config.get("time_proof_capture_fps", 30))

            # 使用网页录制方法生成片头（录制 bjtime.org.cn 网页）
            success = await self.intro_manager.generate_webpage_recording(
                page_url=time_proof_url,
                output_path=intro_path,
                width=width,
                height=height,
                duration=duration,
                capture_fps=capture_fps,
                frame_rate=frame_rate,
                pix_fmt=pix_fmt,
                sample_rate=sample_rate,
                channel_layout=channel_layout,
                aac_profile=aac_profile,
                bit_rate=bit_rate_kbps
            )

            return intro_path if success else None

        except Exception as e:
            logger.error(f"Error generating adaptive intro: {e}")
            return None

    async def _create_streamer_homepage_intro_segment(
        self,
        *,
        output_dir: str,
        width: int,
        height: int,
        duration: int,
        frame_rate: str,
        pix_fmt: str,
        sample_rate: str,
        channel_layout: str,
        output_format: str,
        temp_files: list[str],
    ) -> str | None:
        page_url = (self.recording.streamer_page_url or "").strip()
        if not page_url:
            return None

        screenshot_path = os.path.join(output_dir, "temp_streamer_page.png")
        suffix = "ts" if output_format.lower() == "ts" else "mp4"
        segment_path = os.path.join(output_dir, f"temp_streamer_page.{suffix}")
        temp_files.extend([screenshot_path, segment_path])

        screenshot_success = await self.intro_manager.capture_page_screenshot_with_cookie(
            page_url,
            screenshot_path,
            cookie_header=self.cookies,
        )
        if not screenshot_success:
            logger.warning("Failed to capture streamer homepage screenshot, skipping homepage intro")
            return None

        segment_success = await self.intro_manager.generate_screenshot_video(
            screenshot_path=screenshot_path,
            output_path=segment_path,
            width=width,
            height=height,
            duration=duration,
            frame_rate=frame_rate,
            pix_fmt=pix_fmt,
            sample_rate=sample_rate,
            channel_layout=channel_layout,
            output_format=output_format,
        )
        if not segment_success or not os.path.exists(segment_path):
            logger.warning("Failed to generate streamer homepage intro segment, skipping homepage intro")
            return None

        logger.info(f"Streamer homepage intro segment ready: {segment_path}")
        return segment_path

    async def _merge_intro_to_ts(self, source_ts_path: str, output_ts_path: str) -> bool:
        """
        直接合并片头和原始 TS 文件

        原则：
        1. 以主视频原始 TS 的参数为主
        2. 片头 TS 匹配主视频参数
        3. 全程使用 -c copy，零修改
        4. 输出合并后的 TS 文件

        Args:
            source_ts_path: 原始录制的 TS 文件路径
            output_ts_path: 合并后的 TS 文件路径

        Returns:
            合并是否成功
        """
        temp_files = []
        try:
            output_dir = os.path.dirname(output_ts_path)
            ffmpeg_exe = get_ffmpeg_exe()

            # 1. 探测原始 TS 的参数（不做任何假设）
            props = await self.intro_manager.probe_file(source_ts_path)
            if not props:
                logger.warning(f"Failed to probe source TS: {source_ts_path}")
                return False

            # 先获取 video_stream（width/height 在 streams 中，不在顶层）
            video_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "video"),
                None
            )
            if not video_stream:
                logger.warning(f"No video stream found in source TS: {source_ts_path}")
                return False

            # 提取视频参数 - 从 video_stream 中获取
            width = video_stream.get("width", 1920)
            height = video_stream.get("height", 1080)
            pix_fmt = video_stream.get("pix_fmt", "yuv420p")

            # 提取帧率
            frame_rate_str = video_stream.get("r_frame_rate", "30/1")
            if frame_rate_str == "0/0":
                frame_rate_str = "30/1"
            try:
                parts = frame_rate_str.split("/")
                main_fps = int(parts[0]) / int(parts[1]) if len(parts) == 2 else 30
            except (ValueError, ZeroDivisionError):
                main_fps = 30

            # 提取音频参数
            audio_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "audio"),
                None
            )
            
            # 快手竖屏分辨率跨度较大，不能再依赖 width <= 720 的旧判断。
            is_kuaishou_portrait = self._is_kuaishou_portrait_video(width, height)
            
            if is_kuaishou_portrait:
                logger.info(f"Detected Kuaishou portrait video: {width}x{height}@{main_fps}fps")
            
            # 提取音频参数并检测 HE-AAC
            if audio_stream:
                sample_rate = str(audio_stream.get("sample_rate", "48000"))
                channel_layout = audio_stream.get("channel_layout", "stereo")
                if channel_layout == "unknown":
                    channels = audio_stream.get("channels", 2)
                    channel_layout = "stereo" if channels == 2 else "mono"

                # 提取音频比特率
                bit_rate = audio_stream.get("bit_rate", "192000")
                try:
                    bit_rate_kbps = str(int(int(bit_rate) / 1000)) + "k"
                except (ValueError, ZeroDivisionError):
                    bit_rate_kbps = "192k"

                # 检测 AAC profile（HE-AAC 或 LC）
                # FFmpeg 内置 AAC 编码器只支持 AAC LC，不支持 HE-AAC
                # 统一使用 AAC LC 编码，如果主视频是 HE-AAC 则需要转换
                audio_profile = audio_stream.get("profile", "LC").lower()
                is_he_aac = "he" in audio_profile or "aac_he" in audio_profile
                
                if is_he_aac:
                    # 所有 HE-AAC 视频都需要转换为 AAC LC 以便与片头合并
                    aac_profile = "aac"
                    logger.info(f"Detected HE-AAC audio profile, will convert to AAC LC for compatibility")
                else:
                    aac_profile = "aac"
                    logger.info(f"Detected AAC LC audio profile")
                
                logger.info(f"Source TS: {width}x{height} @ {main_fps}fps, {sample_rate}Hz, {bit_rate_kbps}")
            else:
                sample_rate = "48000"
                channel_layout = "stereo"
                aac_profile = "aac"
                bit_rate_kbps = "192k"
                is_he_aac = False
                
                logger.info(f"Source TS: {width}x{height} @ {main_fps}fps, {sample_rate}Hz, {bit_rate_kbps}")

            # HE-AAC 转换处理（适用于所有 HE-AAC 视频）
            # FFmpeg 内置 AAC 编码器只支持 AAC LC，需要先转换主视频
            source_for_merge = source_ts_path
            if audio_stream and is_he_aac:
                converted_ts = os.path.join(output_dir, "temp_converted.ts")
                temp_files.append(converted_ts)
                
                logger.info(f"Converting HE-AAC to AAC LC for compatibility with intro video")
                
                convert_cmd = [
                    ffmpeg_exe, "-y",
                    "-i", source_ts_path,
                    "-c:v", "copy",
                    "-c:a", "aac",
                    "-b:a", bit_rate_kbps,
                    "-ar", sample_rate,
                    "-ac", "2",
                    "-f", "mpegts",
                    converted_ts
                ]
                
                process = await asyncio.create_subprocess_exec(
                    *convert_cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    startupinfo=self.subprocess_start_info
                )
                stdout, stderr = await process.communicate()
                
                if process.returncode == 0:
                    logger.info(f"Successfully converted HE-AAC to AAC LC")
                    source_for_merge = converted_ts
                else:
                    logger.warning(f"Failed to convert HE-AAC to AAC LC: {stderr.decode()}")
                    source_for_merge = source_ts_path

            # 2. 生成匹配的片头 TS（直接输出 TS 格式）
            intro_ts = os.path.join(output_dir, "temp_intro.ts")
            temp_files.append(intro_ts)

            # 确保输出目录存在（修复：目录不存在导致片头生成失败）
            os.makedirs(output_dir, exist_ok=True)

            time_proof_url = self.user_config.get("time_proof_url", "https://bjtime.org.cn")
            duration = int(self.user_config.get("time_proof_duration_seconds", 10))
            homepage_duration = int(self.user_config.get("streamer_page_duration_seconds", 5))

            config_capture_fps = int(self.user_config.get("time_proof_capture_fps", 30))
            if main_fps <= 20:
                capture_fps = 25
            elif main_fps >= 50:
                capture_fps = 30 if config_capture_fps < 60 else 30
            else:
                capture_fps = 30

            frame_rate_str = f"{max(1, int(round(main_fps or 30)))}" + "/1"

            if is_kuaishou_portrait:
                logger.info(
                    f"Using portrait-compatible intro settings for Kuaishou: "
                    f"{width}x{height}@{frame_rate_str}"
                )

            success = await self.intro_manager.generate_webpage_recording(
                page_url=time_proof_url,
                output_path=intro_ts,
                width=width,
                height=height,
                duration=duration,
                capture_fps=capture_fps,
                frame_rate=frame_rate_str,
                pix_fmt=pix_fmt,
                sample_rate=sample_rate,
                channel_layout=channel_layout,
                aac_profile="aac",
                bit_rate=bit_rate_kbps,
                output_format="ts"
            )

            if not success or not os.path.exists(intro_ts):
                logger.warning(f"Failed to generate intro TS. Will use original TS without intro")
                # 即使片头生成失败，也要尝试使用原始TS文件
                # 这样至少能保证生成完整的视频文件
                try:
                    if source_ts_path != output_ts_path:
                        shutil.copy2(source_ts_path, output_ts_path)
                        logger.info(f"Copied original TS to output: {output_ts_path}")
                        return True
                except Exception as e:
                    logger.error(f"Failed to copy original TS: {e}")
                return False

            homepage_ts = await self._create_streamer_homepage_intro_segment(
                output_dir=output_dir,
                width=width,
                height=height,
                duration=homepage_duration,
                frame_rate=frame_rate_str,
                pix_fmt=pix_fmt,
                sample_rate=sample_rate,
                channel_layout=channel_layout,
                output_format="ts",
                temp_files=temp_files,
            )

            # 3. 使用 concat demuxer 合并 TS 文件（全 -c copy）
            concat_list = os.path.join(output_dir, "concat_list.txt")
            temp_files.append(concat_list)

            with open(concat_list, 'w', encoding='utf-8') as f:
                f.write(f"file '{intro_ts}'\n")
                if homepage_ts:
                    f.write(f"file '{homepage_ts}'\n")
                # 使用转换后的 TS（快手竖屏）或原始 TS
                f.write(f"file '{source_for_merge}'\n")

            cmd = [
                ffmpeg_exe, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_list,
                "-c", "copy",  # 流复制，零修改
                output_ts_path
            ]

            logger.info(f"Merging TS files (preserving original quality): {output_ts_path}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                logger.warning(f"TS merge failed: {stderr.decode()}")
                return False

            logger.success(f"TS merged successfully: {output_ts_path}")
            return True

        except Exception as e:
            logger.error(f"Error in TS merge: {e}")
            return False
        finally:
            # 清理临时文件
            for temp_file in temp_files:
                try:
                    if os.path.exists(temp_file) and temp_file != output_ts_path:
                        os.remove(temp_file)
                except Exception as e:
                    logger.debug(f"Failed to cleanup {temp_file}: {e}")

    async def _merge_intro_to_video(self, source_path: str, output_path: str) -> None:
        """
        合并片头和主视频（使用 TS 中间格式方案）

        修复无声音和卡顿问题：
        1. TS 格式容错性强，合并更稳定
        2. 主视频使用 -c copy，速度快且质量无损
        3. 统一帧率，确保视频流畅

        流程：
        1. 探测主视频参数（分辨率、帧率、音频编码）
        2. 生成匹配的片头 TS 文件（统一 AAC 音频 + 匹配帧率）
        3. 将主视频转为 TS（流复制，快速）
        4. 合并两个 TS 文件（流复制）
        5. 转回 MP4（流复制）
        """
        temp_files = []
        try:
            output_dir = os.path.dirname(output_path)
            ffmpeg_exe = get_ffmpeg_exe()
            audio_stream = None
            sample_rate = "48000"
            audio_profile = "lc"
            bit_rate_kbps = "192k"
            is_he_aac = False

            # 1. 探测主视频参数
            props = await self.intro_manager.probe_file(source_path)
            if not props:
                logger.warning("Failed to probe source video, using default parameters")
                width = 1920
                height = 1080
                main_fps = 30
                sample_rate = "48000"
                pix_fmt = "yuv420p"
            else:
                # 先获取 video_stream（width/height 在 streams 中，不在顶层）
                video_stream = next(
                    (s for s in props.get("streams", []) if s.get("codec_type") == "video"),
                    None
                )
                audio_stream = next(
                    (s for s in props.get("streams", []) if s.get("codec_type") == "audio"),
                    None
                )

                if not video_stream:
                    logger.warning("No video stream found, using default parameters")
                    width = 1920
                    height = 1080
                    pix_fmt = "yuv420p"
                    main_fps = 30
                else:
                    # 从 video_stream 中提取视频参数
                    width = video_stream.get("width", 1920)
                    height = video_stream.get("height", 1080)
                    pix_fmt = video_stream.get("pix_fmt", "yuv420p")

                    # 获取帧率
                    frame_rate_str = video_stream.get("r_frame_rate", "30/1")
                    if frame_rate_str == "0/0":
                        frame_rate_str = "30/1"
                    main_fps = eval(frame_rate_str) if "/" in frame_rate_str else 30

                if audio_stream:
                    sample_rate = str(audio_stream.get("sample_rate", "48000"))
                    bit_rate = audio_stream.get("bit_rate", "192000")
                    try:
                        bit_rate_kbps = str(int(int(bit_rate) / 1000)) + "k"
                    except (ValueError, ZeroDivisionError):
                        bit_rate_kbps = "192k"

                    # 检测 AAC profile（仅用于判断主视频是否需要先转 AAC LC）
                    audio_profile = audio_stream.get("profile", "LC").lower()
                    is_he_aac = "he" in audio_profile or "aac_he" in audio_profile
                else:
                    sample_rate = "48000"
                    audio_profile = "LC"
                    bit_rate_kbps = "192k"
                    is_he_aac = False

            logger.info(
                f"Main video: {width}x{height} @ {main_fps}fps, {sample_rate}Hz, "
                f"{bit_rate_kbps}, profile={audio_profile}"
            )

            # 快手竖屏只看方向和平台，不再限制分辨率。
            is_kuaishou_portrait = self._is_kuaishou_portrait_video(width, height)

            # 2. 生成片头 TS 文件（使用主视频参数）
            intro_ts = os.path.join(output_dir, "temp_intro.ts")
            temp_files.append(intro_ts)

            # 确保输出目录存在（修复：目录不存在导致片头生成失败）
            os.makedirs(output_dir, exist_ok=True)

            # 获取时间证明配置
            time_proof_url = self.user_config.get("time_proof_url", "https://bjtime.org.cn")
            duration = int(self.user_config.get("time_proof_duration_seconds", 10))
            homepage_duration = int(self.user_config.get("streamer_page_duration_seconds", 5))

            # 计算片头录制帧率（Playwright 只支持 25 或 30）
            # 如果主视频帧率 ≤ 20，使用 25fps；否则使用 30fps
            # FFmpeg 的 fps 滤镜会转换到正确的目标帧率
            config_capture_fps = int(self.user_config.get("time_proof_capture_fps", 30))
            if main_fps <= 20:
                capture_fps = 25  # 低帧率视频用 25fps 录制
            elif main_fps >= 50:
                capture_fps = 60 if config_capture_fps >= 60 else 30  # 高帧率视频
            else:
                capture_fps = 30  # 默认 30fps

            # 生成片头 TS（直接输出 TS 格式）
            # frame_rate 参数用于 FFmpeg 输出（实际目标帧率）
            # capture_fps 用于 Playwright 录制（只能是 25/30）
            frame_rate_str = f"{int(main_fps)}/1"

            # 片头始终使用 AAC LC。
            # 如果主视频是 HE-AAC，则在主视频 TS 侧先转 AAC LC 再做 concat。
            intro_aac_profile = "aac"

            success = await self.intro_manager.generate_webpage_recording(
                page_url=time_proof_url,
                output_path=intro_ts,
                width=width,
                height=height,
                duration=duration,
                capture_fps=capture_fps,  # Playwright 录制帧率
                frame_rate=frame_rate_str,  # FFmpeg 输出帧率（匹配主视频）
                sample_rate=sample_rate,
                channel_layout="stereo",
                aac_profile=intro_aac_profile,
                bit_rate=bit_rate_kbps,
                output_format="ts"
            )

            if not success or not os.path.exists(intro_ts):
                logger.warning("Failed to generate intro TS, skipping merge")
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)
                return

            homepage_ts = await self._create_streamer_homepage_intro_segment(
                output_dir=output_dir,
                width=width,
                height=height,
                duration=homepage_duration,
                frame_rate=frame_rate_str,
                pix_fmt=pix_fmt,
                sample_rate=sample_rate,
                channel_layout="stereo",
                output_format="ts",
                temp_files=temp_files,
            )

            # 3. 将主视频转为 TS（流复制，快速）
            main_ts = os.path.join(output_dir, "temp_main.ts")
            temp_files.append(main_ts)

            cmd = [
                ffmpeg_exe, "-y",
                "-i", source_path,
                "-c", "copy",  # 流复制，不重新编码，保持原始质量
                "-f", "mpegts",
                # 注意：不使用 -fps_mode，因为 -c copy 已经不重新编码
                main_ts
            ]

            logger.info(f"Converting main video to TS: {source_path}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                logger.warning(f"Failed to convert main video to TS: {stderr.decode()}")
                # 回退到重编码方案
                await self._merge_intro_to_video_fallback(source_path, output_path)
                return

            source_for_merge = main_ts
            if audio_stream and is_he_aac:
                converted_main_ts = os.path.join(output_dir, "temp_main_aac_lc.ts")
                temp_files.append(converted_main_ts)

                logger.info("Detected HE-AAC in main video, converting main TS audio to AAC LC before concat")
                convert_cmd = [
                    ffmpeg_exe, "-y",
                    "-i", main_ts,
                    "-c:v", "copy",
                    "-c:a", "aac",
                    "-b:a", bit_rate_kbps,
                    "-ar", sample_rate,
                    "-ac", "2",
                    "-f", "mpegts",
                    converted_main_ts
                ]

                process = await asyncio.create_subprocess_exec(
                    *convert_cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    startupinfo=self.subprocess_start_info
                )
                stdout, stderr = await process.communicate()

                if process.returncode == 0:
                    source_for_merge = converted_main_ts
                    logger.info("Main TS audio converted to AAC LC successfully")
                else:
                    logger.warning(
                        f"Failed to convert main TS audio to AAC LC: {stderr.decode()}"
                    )
                    await self._merge_intro_to_video_fallback(source_path, output_path)
                    return

            # 4. 合并两个 TS 文件
            concat_list = os.path.join(output_dir, "concat_list.txt")
            temp_files.append(concat_list)

            with open(concat_list, 'w', encoding='utf-8') as f:
                f.write(f"file '{intro_ts}'\n")
                if homepage_ts:
                    f.write(f"file '{homepage_ts}'\n")
                # 使用转换后的 TS（快手竖屏）或原始 main_ts
                f.write(f"file '{source_for_merge}'\n")

            output_ts = os.path.join(output_dir, "temp_output.ts")
            temp_files.append(output_ts)

            cmd = [
                ffmpeg_exe, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_list,
                "-c", "copy",  # 流复制合并
                output_ts
            ]

            logger.info(f"Merging TS files: {output_ts}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                logger.warning(f"Failed to merge TS files: {stderr.decode()}")
                # 回退到重编码方案
                await self._merge_intro_to_video_fallback(source_path, output_path)
                return

            # 5. 转回 MP4。TS -> MP4 时统一重写音频，避免播放器对快手竖屏音频兼容性差。
            audio_args = await self._build_ts_to_mp4_audio_args(output_ts)
            cmd = [
                ffmpeg_exe, "-y",
                "-i", output_ts,
                "-c:v", "copy",
                *audio_args,
                "-movflags", "+faststart",  # 优化播放
                output_path
            ]

            logger.info(f"Converting merged TS to MP4: {output_path}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )
            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                logger.success(f"Intro merged successfully (TS method): {output_path}")
            else:
                logger.warning(f"Failed to convert to MP4: {stderr.decode()}")
                # 回退到重编码方案
                await self._merge_intro_to_video_fallback(source_path, output_path)

        except Exception as e:
            logger.error(f"Error in TS merge method: {e}")
            # 回退到重编码方案
            try:
                await self._merge_intro_to_video_fallback(source_path, output_path)
            except Exception as fallback_error:
                logger.error(f"Fallback also failed: {fallback_error}")
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)
        finally:
            # 清理临时文件
            for temp_file in temp_files:
                try:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                except Exception as e:
                    logger.debug(f"Failed to cleanup temp file {temp_file}: {e}")

    async def _merge_intro_to_video_fallback(self, source_path: str, output_path: str) -> None:
        """
        回退方案：使用 filter_complex 重编码合并
        当 TS 方案失败时使用
        """
        try:
            logger.info("Using fallback re-encode merge method")
            output_dir = os.path.dirname(output_path)
            ffmpeg_exe = get_ffmpeg_exe()

            # 探测主视频参数
            props = await self.intro_manager.probe_file(source_path)
            if not props:
                logger.warning("Failed to probe source video for fallback")
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)
                return

            width = int(props.get("width", 1920))
            height = int(props.get("height", 1080))

            video_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "video"),
                None
            )
            audio_stream = next(
                (s for s in props.get("streams", []) if s.get("codec_type") == "audio"),
                None
            )

            if video_stream:
                frame_rate_str = video_stream.get("r_frame_rate", "30/1")
                if frame_rate_str == "0/0":
                    frame_rate_str = "30/1"
                main_fps = eval(frame_rate_str) if "/" in frame_rate_str else 30
            else:
                main_fps = 30

            if audio_stream:
                sample_rate = int(audio_stream.get("sample_rate", 48000))
            else:
                sample_rate = 48000

            # 生成片头
            intro_path = await self._generate_adaptive_intro_with_fps(source_path, main_fps)

            if not intro_path or not os.path.exists(intro_path):
                logger.warning("No intro available for fallback")
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)
                return

            # 使用 filter_complex 重新编码合并
            filter_complex = (
                f"[0:v]fps={main_fps},setpts=PTS-STARTPTS[v0];"
                f"[1:v]fps={main_fps},setpts=PTS-STARTPTS[v1];"
                f"[v0][v1]concat=n=2:v=1:a=0[vout];"
                f"[0:a][1:a]concat=n=2:v=0:a=1[aout]"
            )

            cmd = [
                ffmpeg_exe, "-y",
                "-i", intro_path,
                "-i", source_path,
                "-filter_complex", filter_complex,
                "-map", "[vout]",
                "-map", "[aout]",
                "-c:v", "libx264",
                "-preset", "fast",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", str(sample_rate),
                "-strict", "experimental",
                "-movflags", "+faststart",
                output_path
            ]

            logger.info(f"Fallback merging: {output_path}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )
            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                logger.success(f"Fallback merge successful: {output_path}")
            else:
                logger.warning(f"Fallback merge failed: {stderr.decode()}")
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)

        except Exception as e:
            logger.error(f"Error in fallback merge: {e}")
            if source_path != output_path:
                shutil.copy2(source_path, output_path)

    async def _trigger_auto_transcription(self, video_path: str) -> None:
        """
        录制完成后自动触发语音转写

        Args:
            video_path: 视频文件路径
        """
        try:
            if not os.path.exists(video_path):
                logger.warning(f"Video file not found for transcription: {video_path}")
                return

            logger.info(f"Starting automatic transcription for: {video_path}")

            # 导入本地语音转写服务
            from ...core.transcription.whisper_service import WhisperService, extract_audio_from_video

            # 提取音频
            logger.info("Extracting audio from video...")
            audio_path = await extract_audio_from_video(video_path=video_path)

            if not audio_path or not os.path.exists(audio_path):
                logger.warning("Failed to extract audio from video")
                return

            logger.success(f"Audio extracted: {audio_path}")

            # 获取模型选择，兼容旧版 whisper_model 配置
            model = (
                self.user_config.get("transcription_model")
                or self.user_config.get("whisper_model")
                or WhisperService.DEFAULT_MODEL
            )
            model = WhisperService.normalize_model_name(model)

            # 开始转写
            logger.info(f"Starting local transcription with model: {model}")
            whisper_service = WhisperService(self.app.config_manager)

            # 获取视频文件名用于显示
            video_name = os.path.basename(video_path)

            await whisper_service.transcribe(
                audio_path=audio_path,
                video_path=video_path,
                model=model,
                language="zh"
            )

            logger.success(f"Automatic transcription completed for: {video_name}")

        except Exception as e:
            logger.error(f"Error during automatic transcription: {e}")

    async def _postprocess_transcript_assets(self, video_path: str) -> None:
        """为语音转文字准备同名音频，并在开启时自动转写。"""
        if not video_path or not os.path.exists(video_path):
            return

        try:
            from ...core.transcription.whisper_service import extract_audio_from_video
            await extract_audio_from_video(video_path=video_path)
            logger.info(f"Sidecar audio extracted for transcript import: {video_path}")
        except Exception as audio_error:
            logger.warning(f"Sidecar audio extraction skipped: {audio_error}")

        if self.user_config.get("auto_transcribe_after_record", False):
            await self._trigger_auto_transcription(video_path)

    async def recheck_live_status(self):
        if not self.should_stop:
            # not manually stopped
            recording_duration = time.time() - self.recording_start_time
            if recording_duration > self.min_valid_recording_duration:
                if self._recording_enabled() and not self.is_flv_preferred_platform:
                    self._schedule_check_if_live()
            else:
                # === Fix: Distinguish between "Recording Error" and "Not Live" status ===
                # When recording duration < 25 seconds, check the actual live stream status
                # instead of directly marking it as an error.
                # This fixes the issue where Douyin horizontal streams show "RECORDING_ERROR"
                # when the streamer is not actually live.

                # Try to recheck the live stream status
                try:
                    stream_info = await self.fetch_stream()

                    if stream_info and stream_info.is_live:
                        # If the stream is actually live but recording failed quickly -> This is a real error
                        error_detail = RecordingErrorDetail.create_quick_recording_failed(
                            duration=recording_duration,
                            url=self.live_url
                        )
                        self.set_recording_error(error_detail)
                        logger.warning(
                            f"Stream is live but recording failed quickly: "
                            f"duration={recording_duration:.1f}s, url={self.live_url}"
                        )
                    else:
                        # If stream is not live or has ended -> Return to monitoring status
                        if self.recording.monitor_status:
                            self.recording.status_info = RecordingStatus.MONITORING
                            logger.info(
                                f"Stream not live, returning to monitoring: "
                                f"duration={recording_duration:.1f}s"
                            )
                        else:
                            self.recording.status_info = RecordingStatus.STOPPED_MONITORING
                except Exception as e:
                    # Status check failed, maintain error status but log the exception
                    error_detail = RecordingErrorDetail.create_unknown_error(
                        message="重新检查直播状态失败",
                        details=str(e)
                    )
                    self.set_recording_error(error_detail)
                    logger.warning(f"Failed to recheck stream status: {e}")

    async def start_ffmpeg(
            self,
            record_name: str,
            live_url: str,
            record_url: str,
            ffmpeg_command: list,
            save_type: str,
            script_command: str | None = None
    ) -> bool:
        """
        The child process executes ffmpeg for recording
        """

        logger.info(f"Starting ffmpeg recording - recorder id: {id(self)}, rec_id: {self.recording.rec_id}")
        self.should_stop = False
        
        # 防止系统休眠
        prevent_sleep()

        try:
            save_file_path = ffmpeg_command[-1]

            process = await asyncio.create_subprocess_exec(
                *ffmpeg_command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )

            self._add_process(process)
            self.recording.status_info = RecordingStatus.RECORDING
            self.recording.record_url = record_url
            logger.info(f"Recording in Progress: {live_url}")
            logger.log("STREAM", f"Recording Stream URL: {record_url}")
            self.recording_start_time = time.time()
            self.start_intro_text = f"Recording Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

            while True:
                if self.should_stop or self.recording.force_stop or not self._recording_enabled():
                    logger.info(f"Preparing to End Recording: {live_url}")
                    await self.remove_active_recorder()
                    self.recording.is_recording = False
                    try:
                        if os.name == "nt":
                            if process.stdin:
                                process.stdin.write(b"q")
                                await process.stdin.drain()
                                await asyncio.sleep(5)
                        else:
                            import signal
                            process.send_signal(signal.SIGINT)
                            # process.terminate()
                            await asyncio.sleep(5)

                        if process.stdin:
                            process.stdin.close()

                        await asyncio.wait_for(process.wait(), timeout=15.0)
                    except asyncio.TimeoutError:
                        logger.warning(f"FFmpeg process did not exit gracefully, forcing termination: {live_url}")
                        process.kill()
                        await process.wait()

                    self.recording.force_stop = False
                    break

                if process.returncode is not None:
                    logger.info(f"Exit loop recording (normal 0 | abnormal 1): code={process.returncode}, {live_url}")
                    await self.remove_active_recorder()
                    self.recording.is_recording = False
                    break

                await asyncio.sleep(1)

            return_code = process.returncode
            safe_return_code = [0, 255]
            # 添加30秒超时控制
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=30.0)
            except asyncio.TimeoutError:
                logger.warning(f"FFmpeg process communication timeout, forcing termination")
                process.kill()
                await process.wait()
                stdout, stderr = b'', b'Communication timeout'
            
            if return_code not in safe_return_code and stderr:
                if not self.recording.is_recording:
                    stderr_output = str(stderr.decode()).splitlines()[0] if stderr else ""
                    logger.error(f"FFmpeg Stderr Output: {stderr_output}")

                    # Set detailed error
                    error_detail = RecordingErrorDetail.create_ffmpeg_process_error(
                        return_code=return_code,
                        stderr=stderr_output
                    )
                    self.set_recording_error(error_detail)

                    try:
                        self._stop_recording()
                        await self._sync_recording_ui(
                            message=record_name + " " + self._["record_stream_error"],
                            duration=2000,
                        )
                    except Exception as e:
                        logger.debug(f"Failed to update UI: {e}")

            if return_code in safe_return_code:
                self.recording.is_live = False
                if not self.recording.is_recording:
                    if self.recording.monitor_status:
                        self.recording.status_info = RecordingStatus.MONITORING
                        display_title = self.recording.title
                    else:
                        self.recording.status_info = RecordingStatus.STOPPED_MONITORING
                        display_title = self.recording.display_title

                    self.recording.live_title = None
                    if self.should_stop:
                        logger.success(f"Live recording has stopped: {record_name}")
                    else:
                        logger.success(f"Live recording completed: {record_name}")
                        self._schedule(self.end_message_push)
                    
                    try:
                        self.recording.update({"display_title": display_title})
                        self.runtime.schedule_update_card(self.recording)
                        self.runtime.publish_recording_update(self.recording)
                    except Exception as e:
                        logger.debug(f"Failed to update UI: {e}")

                if not self._recording_enabled():
                    self.recording.status_info = RecordingStatus.NOT_RECORDING_SPACE
                    self._schedule(self.stop_recording_notify)

                await self.recheck_live_status()

                convert_to_mp4 = self.settings.get_config_value("convert_to_mp4", False)
                if isinstance(convert_to_mp4, str):
                    convert_to_mp4 = convert_to_mp4.strip().lower() == "true"
                should_convert = convert_to_mp4 and save_file_path.lower().endswith(".ts")
                if should_convert:
                    delete_original = self.user_config.get("delete_original", False)
                    if self.segment_record:
                        segment_dir = os.path.dirname(save_file_path)
                        base_name = os.path.basename(save_file_path)
                        timestamp_match = re.search(r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}", base_name)
                        if timestamp_match:
                            timestamp = timestamp_match.group(0)
                            segment_pattern = os.path.join(segment_dir, f"*_{timestamp}_*.ts")
                        else:
                            segment_pattern = save_file_path
                            if "%03d" in segment_pattern:
                                segment_pattern = segment_pattern.replace("%03d", "*")
                        matches = []
                        for _ in range(5):
                            matches = [
                                path for path in glob.glob(segment_pattern)
                                if path.lower().endswith(".ts")
                            ]
                            if matches:
                                break
                            await asyncio.sleep(1)
                        matches = sorted(set(matches))
                        if not matches:
                            try:
                                dir_files = sorted(os.listdir(segment_dir))
                            except OSError as e:
                                logger.warning(f"Failed to list segment directory: {segment_dir}, error={e}")
                                if isinstance(e, PermissionError) or getattr(e, "errno", None) in (1, 13):
                                    self.runtime.schedule_show_permission_dialog(segment_dir)
                                dir_files = []
                            ts_files = [f for f in dir_files if f.lower().endswith(".ts")]
                            if timestamp_match:
                                matches = [
                                    os.path.join(segment_dir, f)
                                    for f in ts_files
                                    if f"_{timestamp}_".lower() in f.lower()
                                ]
                            else:
                                matches = [os.path.join(segment_dir, f) for f in ts_files]
                            matches = sorted(set(matches))
                            if matches:
                                logger.info(
                                    "Fallback matched TS segments for conversion: "
                                    f"count={len(matches)}, dir={segment_dir}"
                                )
                            else:
                                sample = ", ".join(ts_files[:5]) if ts_files else "none"
                                logger.warning(
                                    "No TS segments found for conversion: "
                                    f"pattern={segment_pattern}, dir={segment_dir}, sample_ts={sample}"
                                )
                        else:
                            logger.info(f"Starting mp4 conversion for {len(matches)} segments")
                            # 按文件名排序，确保时间顺序
                            matches.sort()
                            for i, path in enumerate(matches):
                                # 只对第一个分段添加 Intro（如果开启）
                                is_first_segment = (i == 0)
                                await self.converts_mp4(path, delete_original, add_intro_override=is_first_segment)
                    else:
                        # 单文件模式，默认添加 Intro
                        await self.converts_mp4(save_file_path, delete_original, add_intro_override=True)
                else:
                    logger.info(
                        "Skip mp4 conversion: "
                        f"convert_to_mp4={convert_to_mp4}, save_format={self.save_format}, "
                        f"save_file={save_file_path}"
                    )

                    # === 新增：TS 格式的独立片头合成逻辑 ===
                    # 当不进行 MP4 转换但保存格式为 TS 时，仍然需要合成片头
                    should_add_intro = self.user_config.get("time_proof_enabled", False)

                    if should_add_intro and save_file_path.lower().endswith(".ts"):
                        output_dir = os.path.dirname(save_file_path)
                        merged_ts_path = save_file_path.replace(".ts", "_merged.ts")

                        logger.info(f"Adding intro to TS file (no MP4 conversion): {save_file_path}")

                        # 合并片头到 TS
                        merge_success = await self._merge_intro_to_ts(save_file_path, merged_ts_path)

                        if merge_success and os.path.exists(merged_ts_path) and os.path.getsize(merged_ts_path) > 0:
                            # 合并成功，用合并后的 TS 替换原始 TS
                            shutil.move(merged_ts_path, save_file_path)
                            logger.success(f"Intro added to TS file: {save_file_path}")
                        else:
                            logger.warning("Failed to add intro to TS file, keeping original")

                    await self._postprocess_transcript_assets(save_file_path)

                if self.user_config.get("execute_custom_script") and script_command:
                    logger.info("Prepare a direct script in the background")
                    try:
                        self._schedule(
                            self.custom_script_execute,
                            script_command,
                            record_name,
                            save_file_path,
                            save_type,
                            self.segment_record,
                            self.user_config.get("convert_to_mp4")
                        )
                        logger.success("Successfully added script execution")
                    except Exception as e:
                        logger.error(f"Failed to execute custom script: {e}")
                        await self.custom_script_execute(
                            script_command,
                            record_name,
                            save_file_path,
                            save_type,
                            self.segment_record,
                            self.user_config.get("convert_to_mp4")
                        )

        except Exception as e:
            logger.error(f"An error occurred during the subprocess execution: {e}")

            # Set detailed error - check if FFmpeg not installed
            error_msg = str(e).lower()
            if "ffmpeg" in error_msg and ("not found" in error_msg or "not installed" in error_msg or "no such file" in error_msg):
                error_detail = RecordingErrorDetail.create_ffmpeg_not_installed()
            else:
                error_detail = RecordingErrorDetail.create_ffmpeg_start_failed(
                    command=" ".join(ffmpeg_command) if ffmpeg_command else "unknown",
                    error_message=str(e)
                )
            self.set_recording_error(error_detail)

            try:
                self._stop_recording()
                await self._sync_recording_ui(
                    message=record_name + " " + self._["no_ffmpeg_tip"],
                    duration=4000,
                )
            except Exception as e:
                logger.debug(f"Failed to update UI: {e}")
            return False
        finally:
            self.recording.record_url = None
            # 恢复正常电源管理
            allow_sleep()

        return True

    async def converts_mp4(self, converts_file_path: str, is_original_delete: bool = True, add_intro_override: bool = None) -> None:
        """Asynchronous transcoding method, can be added to the background service to continue execution"""
        if not self._recording_enabled():
            logger.info(f"Application is closing, adding transcoding task to background service: {converts_file_path}")
            BackgroundService.get_instance().add_task(
                self.converts_mp4_sync, converts_file_path, is_original_delete, add_intro_override
            )
            return

        # Otherwise, execute transcoding normally
        await self._do_converts_mp4(converts_file_path, is_original_delete, add_intro_override)

    def converts_mp4_sync(self, converts_file_path: str, is_original_delete: bool = True, add_intro_override: bool = None) -> None:
        """Synchronous version of the transcoding method, used for background service"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._do_converts_mp4(converts_file_path, is_original_delete, add_intro_override))
        finally:
            loop.close()

    async def _do_converts_mp4(self, converts_file_path: str, is_original_delete: bool = True, add_intro_override: bool = None) -> None:
        """Actual execution method for transcoding"""
        converts_success = False
        save_path = None
        source_for_conversion = converts_file_path  # 默认使用原始文件
        should_add_intro = False
        merged_ts_path = None

        try:
            converts_file_path = converts_file_path.replace("\\", "/")
            file_ready = False
            for _ in range(5):
                if os.path.exists(converts_file_path) and os.path.getsize(converts_file_path) > 0:
                    file_ready = True
                    break
                await asyncio.sleep(1)
            if not file_ready:
                logger.warning(f"Convert skipped, file not ready: {converts_file_path}")
                return

            # 检查是否应该添加片头
            if add_intro_override is not None:
                should_add_intro = add_intro_override
            elif self.user_config.get("time_proof_enabled", False):
                should_add_intro = True

            # === 优化：在 TS → MP4 转换之前先合并片头（针对原始 TS 文件）===
            if should_add_intro and converts_file_path.lower().endswith(".ts"):
                output_dir = os.path.dirname(converts_file_path)
                merged_ts_path = converts_file_path.replace(".ts", "_merged.ts")

                logger.info(f"Processing original TS with intro: {converts_file_path}")

                # 直接在 TS 上合并片头
                merge_success = await self._merge_intro_to_ts(converts_file_path, merged_ts_path)

                if merge_success and os.path.exists(merged_ts_path) and os.path.getsize(merged_ts_path) > 0:
                    # 使用合并后的 TS 进行 MP4 转换
                    source_for_conversion = merged_ts_path
                    logger.info(f"Using merged TS for MP4 conversion: {merged_ts_path}")
                else:
                    # 合并失败，使用原始 TS
                    source_for_conversion = converts_file_path
                    logger.warning("TS merge failed, using original TS")

            if os.path.exists(source_for_conversion) and os.path.getsize(source_for_conversion) > 0:
                # 生成最终 MP4 文件名
                base_name = source_for_conversion.rsplit(".", maxsplit=1)[0]
                # 如果是合并后的 TS，去掉 _merged 后缀
                if "_merged" in base_name:
                    base_name = base_name.replace("_merged", "")
                save_path = base_name + ".mp4"

                if source_for_conversion.lower().endswith(".ts"):
                    audio_args = await self._build_ts_to_mp4_audio_args(source_for_conversion)
                else:
                    audio_args = ["-c:a", "copy"]

                # TS → MP4 转换（仅此一次转换）
                ffmpeg_command = [
                    get_ffmpeg_exe(),
                    "-i", source_for_conversion,
                    "-c:v", "copy",
                    *audio_args,
                    "-f", "mp4",
                    "-movflags", "+faststart",
                    "-y",
                    save_path
                ]
                process = await asyncio.create_subprocess_exec(
                    *ffmpeg_command,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    startupinfo=self.subprocess_start_info
                )

                self._add_process(process)
                task = asyncio.create_task(asyncio.wait_for(process.communicate(), timeout=1800.0))
                _, stderr = await task
                if process.returncode == 0:
                    converts_success = True
                    logger.success(f"Video transcoding completed: {save_path}")

                    # 对于非 TS 文件或未预先合并的情况，使用原有方法合并片头
                    # （保留原有逻辑作为回退方案）
                    if should_add_intro and not converts_file_path.lower().endswith(".ts"):
                        # 创建临时文件路径用于合并后的输出
                        temp_output_path = save_path.replace(".mp4", "_with_intro.mp4")
                        await self._merge_intro_to_video(save_path, temp_output_path)

                        # 如果合并成功，替换原文件
                        if os.path.exists(temp_output_path) and os.path.getsize(temp_output_path) > 0:
                            try:
                                os.remove(save_path)
                                os.rename(temp_output_path, save_path)
                                logger.success(f"Intro merged and replaced: {save_path}")
                            except Exception as e:
                                logger.error(f"Failed to replace merged video: {e}")
                                # 如果替换失败，至少保留带片头的版本
                                if os.path.exists(temp_output_path):
                                    os.remove(temp_output_path)
                        else:
                            logger.warning("Intro merge skipped, using original video")

                    await self._postprocess_transcript_assets(save_path)

                else:
                    logger.error(
                        f"Video transcoding failed! Error message: {stderr.decode() if stderr else 'Unknown error'}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Video transcoding failed! Error message: {e.output.decode()}")

        try:
            if converts_success:
                if is_original_delete:
                    await asyncio.sleep(1)
                    # 删除原始文件（如果是合并后的 TS，删除原始 TS）
                    if os.path.exists(converts_file_path):
                        os.remove(converts_file_path)
                    logger.info(f"Delete Original File: {converts_file_path}")
                else:
                    converts_dir = f"{os.path.dirname(save_path)}/original"
                    os.makedirs(converts_dir, exist_ok=True)
                    shutil.move(converts_file_path, converts_dir)
                    logger.info(f"Move Transcoding Files: {converts_file_path}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Error occurred during conversion: {e}")
        except Exception as e:
            logger.error(f"An unknown error occurred: {e}")
        finally:
            # 清理合并后的临时 TS 文件
            if merged_ts_path and os.path.exists(merged_ts_path):
                try:
                    os.remove(merged_ts_path)
                    logger.debug(f"Cleaned up merged TS: {merged_ts_path}")
                except Exception as e:
                    logger.debug(f"Failed to cleanup merged TS: {e}")

    async def custom_script_execute(
            self,
            script_command: str,
            record_name: str,
            save_file_path: str,
            save_type: str,
            split_video_by_time: bool,
            converts_to_mp4: bool
    ):
        from ..runtime.process_manager import BackgroundService

        if "python" in script_command:
            params = [
                f'--record_name "{record_name}"',
                f'--save_file_path "{save_file_path}"',
                f'--save_type {save_type}',
                f'--split_video_by_time {split_video_by_time}',
                f'--converts_to_mp4 {converts_to_mp4}',
            ]
        else:
            params = [
                f'"{record_name.split(" ", maxsplit=1)[-1]}"',
                f'"{save_file_path}"',
                save_type,
                f"split_video_by_time: {split_video_by_time}",
                f"converts_to_mp4: {converts_to_mp4}"
            ]
        script_command = script_command.strip() + " " + " ".join(params)

        if not self._recording_enabled():
            logger.info("Application is closing, adding script execution task to background service")
            BackgroundService.get_instance().add_task(self.run_script_sync, script_command)
        else:
            self._schedule(self.run_script_async, script_command)

        logger.success("Script command execution initiated!")

    def run_script_sync(self, command: str) -> None:
        """Synchronous version of the script execution method, used for background service"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self.run_script_async(command))
        finally:
            loop.close()

    async def run_script_async(self, command: str) -> None:
        try:
            process = await asyncio.create_subprocess_exec(
                *command.split(),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info,
                text=False
            )

            # 自定义脚本执行超时控制（5分钟）
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=300.0)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                logger.error("Custom script execution timeout (5 minutes)")
                raise TimeoutError("脚本执行超时（5分钟）")

            if stdout:
                logger.info(stdout.splitlines()[0].decode())
            if stderr:
                logger.error(stderr.splitlines()[0].decode())

            if process.returncode != 0:
                logger.info(f"Custom Script process exited with return code {process.returncode}")

        except PermissionError:
            logger.error(
                "Script has no execution permission!, If it is a Linux environment, "
                "please first execute: chmod+x your_script.sh to grant script executable permission"
            )
        except OSError:
            logger.error("Please add `#!/bin/bash` at the beginning of your bash script file.")
        except Exception as e:
            logger.error(f"An error occurred: {e}")

    @staticmethod
    def get_headers_params(live_url, platform_key):
        live_domain = "/".join(live_url.split("/")[0:3])
        record_headers = {
            "pandalive": "origin:https://www.pandalive.co.kr",
            "winktv": "origin:https://www.winktv.co.kr",
            "popkontv": "origin:https://www.popkontv.com",
            "flextv": "origin:https://www.flextv.co.kr",
            "qiandurebo": "referer:https://qiandurebo.com",
            "17live": "referer:https://17.live/en/live/6302408",
            "lang": "referer:https://www.lang.live",
            "shopee": "origin:" + live_domain,
            "blued": "referer:https://app.blued.cn",
        }
        return record_headers.get(platform_key)

    async def start_direct_download(
            self,
            record_name: str,
            live_url: str,
            record_url: str,
            save_file_path: str,
            save_type: str,
            script_command: str | None = None
    ) -> bool:
        """
        Use the direct downloader to download the live stream
        """
        
        logger.info(f"Starting direct download - recorder id: {id(self)}, rec_id: {self.recording.rec_id}")
        self.should_stop = False
        
        try:
            await self.direct_downloader.start_download()

            self.recording.status_info = RecordingStatus.RECORDING
            self.recording.record_url = record_url
            logger.info(f"Direct Downloading: {live_url}")
            logger.log("STREAM", f"Direct Download Stream URL: {record_url}")
            self.recording_start_time = time.time()
            self.start_intro_text = f"Recording Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

            while True:
                if self.should_stop or self.recording.force_stop or not self._recording_enabled():
                    logger.info(f"Prepare to end direct download: {live_url}")
                    await self.remove_active_recorder()
                    self.recording.is_recording = False
                    await self.direct_downloader.stop_download()
                    self.recording.force_stop = False
                    break

                await asyncio.sleep(1)

                if self.direct_downloader.download_task and self.direct_downloader.download_task.done():
                    break

            await self.remove_active_recorder()
            self.recording.is_recording = False

            if not self.recording.is_recording:
                self.recording.is_live = False
                if self.recording.monitor_status:
                    self.recording.status_info = RecordingStatus.MONITORING
                    display_title = self.recording.title
                else:
                    self.recording.status_info = RecordingStatus.STOPPED_MONITORING
                    display_title = self.recording.display_title

                self.recording.live_title = None
                if self.should_stop:
                    logger.success(f"Direct Downloading Stopped: {record_name}")
                else:
                    logger.success(f"Direct Downloading Completed: {record_name}")
                    self._schedule(self.end_message_push)

                try:
                    self.recording.update({"display_title": display_title})
                    await self._sync_recording_ui()
                except Exception as e:
                    logger.debug(f"Failed to update UI: {e}")

            if not self._recording_enabled():
                self.recording.status_info = RecordingStatus.NOT_RECORDING_SPACE
                self._schedule(self.stop_recording_notify)

            await self.recheck_live_status()

            if self.user_config.get("execute_custom_script") and script_command:
                logger.info("Prepare to execute custom script in the background")
                try:
                    self._schedule(
                        self.custom_script_execute,
                        script_command,
                        record_name,
                        save_file_path,
                        save_type,
                        False,
                        False
                    )
                    logger.success("Successfully added script execution")
                except Exception as e:
                    logger.error(f"Failed to execute custom script: {e}")
                    await self.custom_script_execute(
                        script_command,
                        record_name,
                        save_file_path,
                        save_type,
                        False,
                        False
                    )

            return True

        except Exception as e:
            logger.error(f"Error occurred during direct download: {e}")

            # Set detailed error
            error_detail = RecordingErrorDetail.create_direct_download_failed(
                url=self.live_url,
                details=str(e)
            )
            self.set_recording_error(error_detail)

            try:
                self._stop_recording()
                await self._sync_recording_ui(
                    message=record_name + " " + self._["record_stream_error"],
                    duration=2000,
                )
            except Exception as e:
                logger.debug(f"Failed to update UI: {e}")
            return False
        finally:
            self.recording.record_url = None

    async def stop_recording_notify(self):
        if self.context and self.context.should_push_desktop_notification():
            self.context.send_desktop_notification(
                title=self._["notify"],
                message=self.recording.streamer_name + ' | ' + self._["live_recording_stopped_message"],
            )
        elif desktop_notify.should_push_notification(self.app):
            desktop_notify.send_notification(
                title=self._["notify"],
                message=self.recording.streamer_name + ' | ' + self._["live_recording_stopped_message"],
                app_icon=self.app.tray_manager.icon_path
            )

    async def end_message_push(self):
        msg_manager = message_pusher.MessagePusher(self.settings)
        user_config = self.settings.user_config

        if (self._recording_enabled() and msg_manager.should_push_message(
                self.settings, self.recording, check_manually_stopped=True, message_type='end') and
                not self.recording.notified_live_end):
            self.recording.notified_live_end = True
            push_content = self._["push_content_end"]
            end_push_message_text = user_config.get("custom_stream_end_content")
            if end_push_message_text:
                push_content = end_push_message_text

            push_at = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
            push_content = push_content.replace("[room_name]", self.recording.streamer_name).replace(
                "[time]", push_at).replace("[title]", self.recording.live_title or "None")
            msg_title = user_config.get("custom_notification_title").strip()
            msg_title = msg_title or self._["status_notify"]

            self._schedule(msg_manager.push_messages, msg_title, push_content)

    def request_stop(self):
        logger.info(f"Stop requested for recorder: {self.recording.url}, rec_id: {self.recording.rec_id}")
        logger.info(f"Recorder instance details - id: {id(self)}, recording: {self.recording.title}")

        old_value = self.should_stop
        self.should_stop = True

        logger.info(f"Set should_stop from {old_value} to {self.should_stop} for recorder: {self.recording.rec_id}")
