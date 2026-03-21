"""
Local speech-to-text service.

The public class name stays as ``WhisperService`` for compatibility with the
existing UI and recording pipeline, but the backend is now Fun-ASR-Nano-2512.
"""

import asyncio
import json
import os
import sys
import textwrap
from datetime import datetime
from typing import Callable, Optional, List, Any

from ...models.transcript.transcript_model import Transcript, Segment, TranscriptManager
from ...utils.logger import logger


async def extract_audio_from_video(
    video_path: str,
    output_dir: Optional[str] = None,
    sample_rate: int = 16000,
    channels: int = 1,
    progress_callback: Optional[Callable] = None
) -> str:
    """
    使用 ffmpeg 从视频中提取音频

    Args:
        video_path: 视频文件路径
        output_dir: 输出目录（默认与视频同目录）
        sample_rate: 采样率（默认 16000，Whisper 推荐）
        channels: 声道数（1=单声道，2=立体声）
        progress_callback: 进度回调

    Returns:
        提取的音频文件路径
    """
    from ...scripts.ffmpeg_install import get_ffmpeg_exe

    if not os.path.exists(video_path):
        raise FileNotFoundError(f"视频文件不存在: {video_path}")

    # 构造输出路径
    if output_dir is None:
        output_dir = os.path.dirname(video_path)

    video_name = os.path.splitext(os.path.basename(video_path))[0]
    audio_path = os.path.join(output_dir, f"{video_name}.wav")

    # 如果音频文件已存在且比视频新，直接返回
    if os.path.exists(audio_path):
        audio_mtime = os.path.getmtime(audio_path)
        video_mtime = os.path.getmtime(video_path)
        if audio_mtime >= video_mtime:
            logger.info(f"音频文件已存在且最新: {audio_path}")
            return audio_path

    # 获取 ffmpeg 路径
    ffmpeg_exe = get_ffmpeg_exe()

    # ffmpeg 命令
    cmd = [
        ffmpeg_exe,
        "-i", video_path,
        "-vn",  # 不处理视频流
        "-acodec", "pcm_s16le",  # WAV 编码
        "-ar", str(sample_rate),
        "-ac", str(channels),
        "-y",  # 覆盖输出文件
        audio_path
    ]

    logger.info(f"开始提取音频: {video_path}")

    if progress_callback:
        progress_callback("progress", 10, "正在提取音频...")

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        # 添加超时控制（30分钟）
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=1800.0)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            raise TimeoutError("音频提取超时（30分钟）")

        if process.returncode != 0:
            error_msg = stderr.decode('utf-8', errors='ignore')
            logger.error(f"FFmpeg 错误: {error_msg}")
            raise RuntimeError(f"音频提取失败: {error_msg}")

        logger.success(f"音频提取成功: {audio_path}")
        logger.info(f"文件大小: {os.path.getsize(audio_path) / 1024 / 1024:.2f} MB")

        if progress_callback:
            progress_callback("progress", 30, "音频提取完成")

        return audio_path

    except Exception as e:
        logger.error(f"音频提取出错: {e}")
        raise


class WhisperService:
    """
    Compatibility wrapper around the local Fun-ASR backend.
    """

    MODELS = {
        "funasr_nano_2512": {
            "size": "0.8B 参数",
            "description": "宁夏口音/中文方言推荐",
            "model_id": "FunAudioLLM/Fun-ASR-Nano-2512",
        },
    }
    LEGACY_MODEL_ALIASES = {
        "tiny": "funasr_nano_2512",
        "base": "funasr_nano_2512",
        "small": "funasr_nano_2512",
        "medium": "funasr_nano_2512",
        "large": "funasr_nano_2512",
    }
    DEFAULT_MODEL = "funasr_nano_2512"
    INSTALL_PACKAGES = [
        "funasr>=1.2.6",
        "modelscope>=1.22.3",
        "huggingface-hub>=0.30.0",
        "torch>=2.2.0",
        "torchaudio>=2.2.0",
        "transformers>=4.40.0",
        "openai-whisper>=20250625",
    ]

    def __init__(self, config_manager):
        """
        Initialize Whisper service.

        Args:
            config_manager: Application configuration manager
        """
        self.config_manager = config_manager
        self.transcript_manager = TranscriptManager(
            config_manager.config_path
        )
        self.current_task = None
        self.progress_callback: Optional[Callable] = None
        self.is_transcribing = False

    @classmethod
    def normalize_model_name(cls, model: Optional[str]) -> str:
        normalized = (model or cls.DEFAULT_MODEL).strip().lower()
        return cls.LEGACY_MODEL_ALIASES.get(normalized, normalized)

    @classmethod
    def get_model_config(cls, model: Optional[str]) -> dict:
        return cls.MODELS.get(cls.normalize_model_name(model), cls.MODELS[cls.DEFAULT_MODEL])

    async def check_whisper_installed(self) -> bool:
        """
        Check if the local transcription backend is installed.

        Returns:
            True if Fun-ASR runtime is available
        """
        try:
            result = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "import funasr, modelscope, huggingface_hub, torch, torchaudio, transformers, whisper",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def install_whisper(self) -> bool:
        """
        Install local transcription dependencies.

        Returns:
            True if installation successful
        """
        logger.info("Installing Fun-ASR runtime dependencies...")
        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "pip",
                "install",
                "-U",
                *self.INSTALL_PACKAGES,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=300.0)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                logger.error("Fun-ASR installation timeout")
                return False

            if process.returncode == 0:
                logger.success("Fun-ASR runtime installed successfully")
                return True
            else:
                logger.error(f"Failed to install Fun-ASR runtime: {stderr.decode()}")
                return False
        except Exception as e:
            logger.error(f"Error installing Fun-ASR runtime: {e}")
            return False

    async def transcribe(
        self,
        audio_path: Optional[str],
        video_path: str,
        model: str = DEFAULT_MODEL,
        language: str = "zh",
        progress_callback: Optional[Callable] = None
    ) -> Optional[Transcript]:
        """
        Transcribe audio file to text using Fun-ASR-Nano-2512.
        如果 audio_path 为 None 或不存在，会自动从视频提取音频。

        Args:
            audio_path: Path to audio file (可选，为 None 时自动提取)
            video_path: Path to original video file
            model: Transcription model key
            language: Reserved for compatibility
            progress_callback: Optional callback for progress updates

        Returns:
            Transcript object or None if failed
        """
        if self.is_transcribing:
            logger.warning("Transcription already in progress")
            return None

        model = self.normalize_model_name(model)

        if not await self.check_whisper_installed():
            logger.info("Fun-ASR runtime not installed, installing...")
            if not await self.install_whisper():
                if progress_callback:
                    progress_callback("error", 0, "Fun-ASR 依赖安装失败，请检查网络后重试")
                return None

        self.is_transcribing = True
        self.progress_callback = progress_callback

        try:
            # Generate output paths
            output_dir = os.path.dirname(video_path)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # Notify start
            if self.progress_callback:
                self.progress_callback("start", 0, "准备转写...")

            # 如果音频文件不存在，从视频提取
            if not audio_path or not os.path.exists(audio_path):
                if progress_callback:
                    progress_callback("progress", 5, "正在从视频提取音频...")
                logger.info("音频文件不存在，开始从视频提取音频")
                audio_path = await extract_audio_from_video(
                    video_path=video_path,
                    output_dir=output_dir,
                    progress_callback=progress_callback
                )

            cmd = [
                sys.executable,
                "-c",
                self._build_runner_script(),
                audio_path,
                model,
                language,
            ]

            logger.info(f"Starting transcription with Fun-ASR model: {model}")

            # Execute transcription
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            self.current_task = process
            if self.progress_callback:
                self.progress_callback("progress", 35, "正在加载 Fun-ASR 模型...")

            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=7200.0)

            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                self.current_task = None
                logger.error("Transcription timeout after 2 hours")
                if self.progress_callback:
                    self.progress_callback("error", 0, "转写超时（超过2小时）")
                return None

            self.current_task = None

            if process.returncode != 0:
                logger.error(f"Transcription failed with return code {process.returncode}")
                if self.progress_callback:
                    error_message = stderr.decode("utf-8", errors="ignore").strip() or f"错误码：{process.returncode}"
                    self.progress_callback("error", 0, f"转写失败：{error_message}")
                return None

            payload = self._parse_runner_output(stdout.decode("utf-8", errors="ignore"))
            if not payload:
                logger.error("Transcription output payload not found")
                return None

            transcription_text = (payload.get("text") or "").strip()
            if not transcription_text:
                logger.error("Transcription text is empty")
                if self.progress_callback:
                    self.progress_callback("error", 0, "未识别到有效文字内容")
                return None

            segments = self._build_segments(payload.get("segments"))

            # Get file info
            file_size = os.path.getsize(video_path)
            duration = await self._get_audio_duration(audio_path)

            # Create Transcript object
            transcript = Transcript(
                transcript_id=f"tr_{timestamp}",
                video_file_path=video_path,
                audio_file_path=audio_path,
                transcription_text=transcription_text,
                segments=segments,
                model_used=model,
                language=language,
                duration=duration,
                created_at=datetime.now().isoformat(),
                file_size=file_size
            )

            # Save to manager
            self.transcript_manager.add(transcript)

            txt_output_path = os.path.join(output_dir, f"{os.path.splitext(os.path.basename(audio_path))[0]}.txt")
            with open(txt_output_path, "w", encoding="utf-8") as f:
                f.write(self.render_transcript_text(transcript))

            if self.progress_callback:
                self.progress_callback("complete", 100, f"转写完成！共 {len(transcription_text)} 字符")

            logger.success(
                f"Transcription completed: {len(transcription_text)} chars, "
                f"{duration:.0f}s, device={payload.get('device', 'unknown')}"
            )
            return transcript

        except Exception as e:
            logger.error(f"Error during transcription: {e}")
            if self.progress_callback:
                self.progress_callback("error", 0, f"转写出错: {e}")
            return None
        finally:
            self.is_transcribing = False

    @classmethod
    def _build_runner_script(cls) -> str:
        model_mapping = {key: value["model_id"] for key, value in cls.MODELS.items()}
        script = f"""
import json
import sys

MODEL_MAPPING = {json.dumps(model_mapping, ensure_ascii=False)}
ALIAS_MAPPING = {json.dumps(cls.LEGACY_MODEL_ALIASES, ensure_ascii=False)}

audio_path = sys.argv[1]
model_key = sys.argv[2]
language = sys.argv[3] if len(sys.argv) > 3 else "zh"
resolved_model_key = ALIAS_MAPPING.get(model_key, model_key)
model_id = MODEL_MAPPING.get(resolved_model_key, MODEL_MAPPING[{json.dumps(cls.DEFAULT_MODEL)}])

def load_result_text(payload):
    if isinstance(payload, dict):
        return payload.get("text") or payload.get("sentence") or payload.get("value") or ""
    return str(payload or "")

def get_segment_candidates(payload):
    if not isinstance(payload, dict):
        return []
    for key in ("sentence_info", "sentences", "segments", "timestamp"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
    return []

def get_device_candidates():
    candidates = []
    try:
        import torch
        if torch.cuda.is_available():
            candidates.append("cuda:0")
        mps_backend = getattr(torch.backends, "mps", None)
        if mps_backend and mps_backend.is_available():
            candidates.append("mps")
    except Exception:
        pass
    candidates.append("cpu")
    deduped = []
    for item in candidates:
        if item not in deduped:
            deduped.append(item)
    return deduped

def get_hub_candidates():
    candidates = []
    env_hub = __import__("os").environ.get("VOXCAP_FUNASR_HUB")
    if env_hub:
        candidates.append(env_hub)
    else:
        from pathlib import Path

        def has_local_hf_cache():
            safe_model_id = model_id.replace("/", "--")
            cache_dir = Path.home() / ".cache" / "huggingface" / "hub" / f"models--{{safe_model_id}}"
            blobs_dir = cache_dir / "blobs"
            if not blobs_dir.exists():
                return False
            try:
                total_size = sum(
                    item.stat().st_size
                    for item in blobs_dir.iterdir()
                    if item.is_file()
                )
            except OSError:
                return False
            return total_size >= 512 * 1024 * 1024

        def has_local_ms_cache():
            model_name = model_id.split("/")[-1]
            cache_dir = Path.home() / ".cache" / "modelscope" / "hub" / "models" / "FunAudioLLM" / model_name
            model_file = cache_dir / "model.pt"
            return model_file.exists() and model_file.stat().st_size >= 64 * 1024 * 1024

        if has_local_hf_cache():
            candidates.append("hf")
        if has_local_ms_cache():
            candidates.append("ms")

    candidates.extend(["ms", "hf"])
    deduped = []
    for item in candidates:
        if item and item not in deduped:
            deduped.append(item)
    return deduped

def normalize_language(value):
    mapping = {{
        "zh": "中文",
        "zh-cn": "中文",
        "zh_cn": "中文",
        "cn": "中文",
        "en": "English",
        "english": "English",
        "ja": "日本語",
        "jp": "日本語",
        "japanese": "日本語",
    }}
    normalized = (value or "zh").strip().lower()
    return mapping.get(normalized, "中文")

def register_fun_asr_nano():
    try:
        import importlib.util
        from pathlib import Path
        import funasr

        nano_dir = Path(funasr.__file__).resolve().parent / "models" / "fun_asr_nano"
        model_py = nano_dir / "model.py"
        if not model_py.exists():
            return

        if str(nano_dir) not in sys.path:
            sys.path.insert(0, str(nano_dir))

        spec = importlib.util.spec_from_file_location("voxcap_fun_asr_nano_model", model_py)
        if not spec or not spec.loader:
            return

        module = importlib.util.module_from_spec(spec)
        sys.modules["voxcap_fun_asr_nano_model"] = module
        spec.loader.exec_module(module)
    except Exception as exc:
        print(f"[funasr-runner] FunASRNano registration skipped: {{exc}}", file=sys.stderr, flush=True)

errors = []
register_fun_asr_nano()
from funasr import AutoModel

for hub in get_hub_candidates():
    for device in get_device_candidates():
        try:
            print(f"[funasr-runner] trying hub={{hub}} device={{device}}", file=sys.stderr, flush=True)
            model_kwargs = {{
                "model": model_id,
                "trust_remote_code": True,
                "device": device,
                "disable_update": True,
            }}
            model_kwargs["hub"] = hub
            model = AutoModel(**model_kwargs)
            result = model.generate(
                input=[audio_path],
                cache={{}},
                batch_size=1,
                batch_size_s=300,
                language=normalize_language(language),
                itn=True,
            )
            payload = result[0] if isinstance(result, list) and result else result
            text = load_result_text(payload)
            print(json.dumps({{"ok": True, "text": text, "segments": get_segment_candidates(payload), "device": device, "hub": hub}}, ensure_ascii=False))
            raise SystemExit(0)
        except Exception as exc:
            errors.append(f"{{hub}}/{{device}}: {{exc}}")

print(json.dumps({{"ok": False, "error": " | ".join(errors)}}, ensure_ascii=False))
raise SystemExit(2)
"""
        return textwrap.dedent(script)

    @staticmethod
    def _parse_runner_output(stdout: str) -> Optional[dict]:
        lines = [line.strip() for line in stdout.splitlines() if line.strip()]
        for line in reversed(lines):
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                if not payload.get("ok", True):
                    logger.error(payload.get("error", "Fun-ASR runner failed"))
                    return None
                return payload
        return None

    @staticmethod
    def _normalize_time_value(value: Any) -> float:
        if value is None:
            return 0.0
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 0.0
        if value > 1000:
            return value / 1000.0
        return value

    def _build_segments(self, raw_segments: Any) -> List[Segment]:
        segments: List[Segment] = []
        if not isinstance(raw_segments, list):
            return segments

        for item in raw_segments:
            if not isinstance(item, dict):
                continue

            text = (
                item.get("text")
                or item.get("sentence")
                or item.get("value")
                or ""
            ).strip()
            if not text:
                continue

            start = self._normalize_time_value(
                item.get("start")
                or item.get("start_time")
                or item.get("begin")
                or item.get("begin_time")
            )
            end = self._normalize_time_value(
                item.get("end")
                or item.get("end_time")
                or item.get("stop")
                or item.get("stop_time")
            )
            if end < start:
                end = start

            segments.append(Segment(start=start, end=end, text=text))

        return segments

    @classmethod
    def render_transcript_text(cls, transcript: Transcript) -> str:
        if transcript.segments:
            lines = []
            for segment in transcript.segments:
                start_str = cls.format_duration(segment.start)
                end_str = cls.format_duration(segment.end)
                lines.append(f"[{start_str} - {end_str}] {segment.text.strip()}")
            return "\n".join(lines)
        return transcript.transcription_text

    async def _get_audio_duration(self, audio_path: str) -> float:
        """
        Get audio file duration using ffprobe.

        Args:
            audio_path: Path to audio file

        Returns:
            Duration in seconds
        """
        try:
            from ...scripts.ffmpeg_install import get_ffmpeg_exe
            ffprobe_exe = get_ffmpeg_exe().replace('ffmpeg', 'ffprobe')

            cmd = [
                ffprobe_exe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                audio_path
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            try:
                stdout, _ = await asyncio.wait_for(process.communicate(), timeout=30.0)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                logger.debug("ffprobe timeout when getting audio duration")
                return 0.0

            if process.returncode == 0 and stdout.strip():
                return float(stdout.strip())
        except Exception as e:
            logger.debug(f"Could not get audio duration: {e}")

        return 0.0

    def cancel(self):
        """Cancel current transcription task."""
        if self.current_task:
            self.current_task.kill()
            self.current_task = None
            self.is_transcribing = False
            logger.info("Transcription cancelled")

    @staticmethod
    def format_duration(seconds: float) -> str:
        """
        Format duration in seconds to HH:MM:SS.

        Args:
            seconds: Duration in seconds

        Returns:
            Formatted time string
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    @staticmethod
    def format_file_size(bytes_size: int) -> str:
        """
        Format file size to human readable string.

        Args:
            bytes_size: Size in bytes

        Returns:
            Formatted size string
        """
        for unit in ['GB', 'MB', 'KB']:
            size = bytes_size / (1024 ** (['GB', 'MB', 'KB'].index(unit) + 1))
            if size >= 1:
                return f"{size:.1f}{unit}"
        return f"{bytes_size}B"
