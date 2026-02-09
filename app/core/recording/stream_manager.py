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

# DEBUG MARKER
logger.info("DEBUG_MARKER: Code Updated Step 553")

T = TypeVar("T")


class LiveStreamRecorder:
    DEFAULT_SEGMENT_TIME = "1800"
    DEFAULT_SAVE_FORMAT = "mp4"
    DEFAULT_QUALITY = VideoQuality.OD

    def __init__(self, app, recording, recording_info):
        self.app = app
        self.settings = app.settings
        self.recording = recording
        self.recording_info = recording_info
        self.subprocess_start_info = app.subprocess_start_up_info
        self.should_stop = False  # manually stopped

        self.user_config = self.settings.user_config
        self.account_config = self.settings.accounts_config
        self.platform_key = self._get_info("platform_key")
        self.cookies = self.settings.cookies_config.get(self.platform_key)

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
        self.app.language_manager.add_observer(self)
        self._ = {}
        self.load()

    def load(self):
        language = self.app.language_manager.language
        for key in ("recording_manager", "stream_manager"):
            self._.update(language.get(key, {}))

    def _get_info(self, key: str, default: T = None) -> T:
        return self.recording_info.get(key, default) or default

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
        self.app.page.run_task(self.app.record_manager.persist_recordings)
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

        stream_info = await handler.get_stream_info(self.live_url)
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
            if self.recording.rec_id in self.app.record_manager.active_recorders:
                old_recorder = self.app.record_manager.active_recorders[self.recording.rec_id]
                logger.warning(
                    f"Found existing recorder instance for {self.recording.rec_id}, id: {id(old_recorder)}, stopping it"
                )
                old_recorder.request_stop()

                await asyncio.sleep(1)
            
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

            self.app.page.run_task(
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
                logger.error(f"Failed to start FFmpeg recording: {e}")
                import traceback
                logger.error(f"Traceback: {traceback.format_exc()}")
                # 清理 active_recorders，避免阻塞后续的直播状态检测
                await self.remove_active_recorder()
                self.recording.is_recording = False
                self.recording.status_info = RecordingStatus.RECORDING_ERROR

        # 异步预生成时间校准片头（如果启用）
        if self.user_config.get("time_proof_enabled", False):
            try:
                self.start_intro_text = await self.intro_manager.get_beijing_time()
                logger.info(f"Recording start time: {self.start_intro_text}")
                # 使用 run_task 在后台预生成片头，不阻塞录制
                self.app.page.run_task(self._pre_generate_intro, save_path)
            except Exception as e:
                logger.warning(f"Failed to get Beijing time for intro: {e}")
                self.start_intro_text = f"Recording Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    async def remove_active_recorder(self):
        try:
            if self.recording.rec_id in self.app.record_manager.active_recorders:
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
                pix_fmt=pix_fmt
            )

            return intro_path if success else None

        except Exception as e:
            logger.error(f"Error generating adaptive intro: {e}")
            return None

    async def _merge_intro_to_video(self, source_path: str, output_path: str) -> None:
        """
        合并片头和主视频（使用 FFmpeg concat 协议）
        """
        try:
            output_dir = os.path.dirname(output_path)

            # 优先使用预生成片头
            intro_path = self.pre_generated_intro_path

            # 如果预生成片头不存在或分辨率不匹配，生成自适应片头
            if not intro_path or not os.path.exists(intro_path):
                logger.info("Pre-generated intro not available, generating adaptive intro...")
                intro_path = await self._generate_adaptive_intro(source_path)

            if not intro_path or not os.path.exists(intro_path):
                logger.warning("No intro available, skipping merge")
                # 直接复制源文件到目标路径
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)
                return

            # 创建 concat 文件列表
            concat_list_path = os.path.join(output_dir, "concat_list.txt")
            with open(concat_list_path, 'w', encoding='utf-8') as f:
                f.write(f"file '{intro_path}'\n")
                f.write(f"file '{source_path}'\n")

            # 使用 FFmpeg concat 协议合并
            ffmpeg_exe = get_ffmpeg_exe()
            cmd = [
                ffmpeg_exe, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_list_path,
                "-c", "copy",  # 无损合并
                output_path
            ]

            logger.info(f"Merging intro + main video: {output_path}")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.subprocess_start_info
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                logger.success(f"Intro merged successfully: {output_path}")
            else:
                logger.warning(f"Intro merge failed: {stderr.decode()}")
                # 回退：使用原始视频
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)

            # 清理 concat 文件
            try:
                os.remove(concat_list_path)
            except Exception:
                pass

        except Exception as e:
            logger.error(f"Error merging intro to video: {e}")
            # 回退：使用原始视频
            try:
                if source_path != output_path:
                    shutil.copy2(source_path, output_path)
            except Exception:
                pass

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

            # 导入 Whisper 服务
            from ...core.transcription.whisper_service import WhisperService, extract_audio_from_video

            # 提取音频
            logger.info("Extracting audio from video...")
            audio_path = await extract_audio_from_video(video_path=video_path)

            if not audio_path or not os.path.exists(audio_path):
                logger.warning("Failed to extract audio from video")
                return

            logger.success(f"Audio extracted: {audio_path}")

            # 获取模型选择
            model = self.user_config.get("whisper_model", "medium")

            # 开始转写
            logger.info(f"Starting Whisper transcription with model: {model}")
            whisper_service = WhisperService(self.app.settings)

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

    async def recheck_live_status(self):
        if not self.should_stop:
            # not manually stopped
            recording_duration = time.time() - self.recording_start_time
            if recording_duration > self.min_valid_recording_duration:
                if self.app.recording_enabled and not self.is_flv_preferred_platform:
                    self.app.page.run_task(self.app.record_manager.check_if_live, self.recording)
            else:
                self.recording.status_info = RecordingStatus.RECORDING_ERROR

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

            self.app.add_ffmpeg_process(process)
            self.recording.status_info = RecordingStatus.RECORDING
            self.recording.record_url = record_url
            logger.info(f"Recording in Progress: {live_url}")
            logger.log("STREAM", f"Recording Stream URL: {record_url}")
            self.recording_start_time = time.time()
            self.start_intro_text = f"Recording Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

            while True:
                if self.should_stop or self.recording.force_stop or not self.app.recording_enabled:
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
                    logger.error(f"FFmpeg Stderr Output: {str(stderr.decode()).splitlines()[0]}")
                    self.recording.status_info = RecordingStatus.RECORDING_ERROR

                    try:
                        self.app.record_manager.stop_recording(self.recording)
                        await self.app.record_card_manager.update_card(self.recording)
                        self.app.page.pubsub.send_others_on_topic("update", self.recording)
                        await self.app.snack_bar.show_snack_bar(
                            record_name + " " + self._["record_stream_error"], duration=2000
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
                        self.app.page.run_task(self.end_message_push)
                    
                    try:
                        self.recording.update({"display_title": display_title})
                        self.app.page.run_task(self.app.record_card_manager.update_card, self.recording)
                        self.app.page.pubsub.send_others_on_topic("update", self.recording)
                    except Exception as e:
                        logger.debug(f"Failed to update UI: {e}")

                if not self.app.recording_enabled:
                    self.recording.status_info = RecordingStatus.NOT_RECORDING_SPACE
                    self.app.page.run_task(self.stop_recording_notify)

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
                                    self.app.page.run_task(self.app.show_permission_dialog, segment_dir)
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

                if self.user_config.get("execute_custom_script") and script_command:
                    logger.info("Prepare a direct script in the background")
                    try:
                        self.app.page.run_task(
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
            self.recording.status_info = RecordingStatus.RECORDING_ERROR

            try:
                self.app.record_manager.stop_recording(self.recording)
                await self.app.record_card_manager.update_card(self.recording)
                self.app.page.pubsub.send_others_on_topic("update", self.recording)
                await self.app.snack_bar.show_snack_bar(
                    record_name + " " + self._["no_ffmpeg_tip"], duration=4000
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
        if not self.app.recording_enabled:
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
            if os.path.exists(converts_file_path) and os.path.getsize(converts_file_path) > 0:
                # 生成最终 MP4 文件名
                base_name = converts_file_path.rsplit(".", maxsplit=1)[0]
                save_path = base_name + ".mp4"

                # 简化的转码逻辑：直接转换为 MP4
                ffmpeg_command = [
                    get_ffmpeg_exe(),
                    "-i", converts_file_path,
                    "-c:v", "copy",
                    "-c:a", "copy",
                    "-f", "mp4",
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

                self.app.add_ffmpeg_process(process)
                task = asyncio.create_task(asyncio.wait_for(process.communicate(), timeout=1800.0))
                _, stderr = await task
                if process.returncode == 0:
                    converts_success = True
                    logger.info(f"Video transcoding completed: {save_path}")

                    # 片头合并逻辑
                    # 检查是否应该添加片头
                    should_add_intro = False
                    if add_intro_override is not None:
                        should_add_intro = add_intro_override
                    elif self.user_config.get("time_proof_enabled", False):
                        should_add_intro = True

                    if should_add_intro:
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

                    # 自动转写功能（录制完成后）
                    if self.user_config.get("auto_transcribe_after_record", False):
                        await self._trigger_auto_transcription(save_path)

                else:
                    logger.error(
                        f"Video transcoding failed! Error message: {stderr.decode() if stderr else 'Unknown error'}")

        except subprocess.CalledProcessError as e:
            logger.error(f"Video transcoding failed! Error message: {e.output.decode()}")

        try:
            if converts_success:
                if is_original_delete:
                    await asyncio.sleep(1)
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

        if not self.app.recording_enabled:
            logger.info("Application is closing, adding script execution task to background service")
            BackgroundService.get_instance().add_task(self.run_script_sync, script_command)
        else:
            self.app.page.run_task(self.run_script_async, script_command)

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
                if self.should_stop or self.recording.force_stop or not self.app.recording_enabled:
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
                    self.app.page.run_task(self.end_message_push)

                try:
                    self.recording.update({"display_title": display_title})
                    await self.app.record_card_manager.update_card(self.recording)
                    self.app.page.pubsub.send_others_on_topic("update", self.recording)
                except Exception as e:
                    logger.debug(f"Failed to update UI: {e}")

            if not self.app.recording_enabled:
                self.recording.status_info = RecordingStatus.NOT_RECORDING_SPACE
                self.app.page.run_task(self.stop_recording_notify)

            await self.recheck_live_status()

            if self.user_config.get("execute_custom_script") and script_command:
                logger.info("Prepare to execute custom script in the background")
                try:
                    self.app.page.run_task(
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
            self.recording.status_info = RecordingStatus.RECORDING_ERROR

            try:
                self.app.record_manager.stop_recording(self.recording)
                await self.app.record_card_manager.update_card(self.recording)
                self.app.page.pubsub.send_others_on_topic("update", self.recording)
                await self.app.snack_bar.show_snack_bar(
                    record_name + " " + self._["record_stream_error"], duration=2000
                )
            except Exception as e:
                logger.debug(f"Failed to update UI: {e}")
            return False
        finally:
            self.recording.record_url = None

    async def stop_recording_notify(self):
        if desktop_notify.should_push_notification(self.app):
            desktop_notify.send_notification(
                title=self._["notify"],
                message=self.recording.streamer_name + ' | ' + self._["live_recording_stopped_message"],
                app_icon=self.app.tray_manager.icon_path
            )

    async def end_message_push(self):
        msg_manager = message_pusher.MessagePusher(self.settings)
        user_config = self.settings.user_config

        if (self.app.recording_enabled and msg_manager.should_push_message(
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

            self.app.page.run_task(msg_manager.push_messages, msg_title, push_content)

    def request_stop(self):
        logger.info(f"Stop requested for recorder: {self.recording.url}, rec_id: {self.recording.rec_id}")
        logger.info(f"Recorder instance details - id: {id(self)}, recording: {self.recording.title}")

        old_value = self.should_stop
        self.should_stop = True

        logger.info(f"Set should_stop from {old_value} to {self.should_stop} for recorder: {self.recording.rec_id}")
