"""
Whisper Speech-to-Text Service

Handles audio transcription using OpenAI's Whisper model.
Supports multiple model sizes and languages with progress tracking.
"""

import asyncio
import glob
import os
import sys
from datetime import datetime
from typing import Callable, Optional, List, Tuple

from ...models.transcript.transcript_model import Transcript, Segment, TranscriptManager
from ...utils.logger import logger
from .progress_tracker import WhisperProgressTracker, TranscriptionProgress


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
    Whisper speech-to-text transcription service.

    Provides functionality to:
    - Install/check Whisper package
    - Transcribe audio files to text
    - Parse SRT subtitle files
    - Manage transcription records
    """

    MODELS = {
        "tiny": {"size": "39MB", "description": "最快"},
        "base": {"size": "74MB", "description": "快速"},
        "small": {"size": "244MB", "description": "平衡"},
        "medium": {"size": "1.5GB", "description": "中文最佳"},
        "large": {"size": "3.0GB", "description": "最高精度"}
    }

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
        self.progress_tracker = WhisperProgressTracker()

    async def check_whisper_installed(self) -> bool:
        """
        Check if Whisper is installed.

        Returns:
            True if Whisper is available
        """
        try:
            result = await asyncio.create_subprocess_exec(
                sys.executable, "-c", "import whisper",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def install_whisper(self) -> bool:
        """
        Install OpenAI Whisper package.

        Returns:
            True if installation successful
        """
        logger.info("Installing openai-whisper...")
        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pip", "install", "-U", "openai-whisper",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=300.0)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                logger.error("Whisper installation timeout")
                return False

            if process.returncode == 0:
                logger.success("Whisper installed successfully")
                return True
            else:
                logger.error(f"Failed to install Whisper: {stderr.decode()}")
                return False
        except Exception as e:
            logger.error(f"Error installing Whisper: {e}")
            return False

    async def transcribe(
        self,
        audio_path: Optional[str],
        video_path: str,
        model: str = "medium",
        language: str = "zh",
        progress_callback: Optional[Callable] = None
    ) -> Optional[Transcript]:
        """
        Transcribe audio file to text using Whisper.
        如果 audio_path 为 None 或不存在，会自动从视频提取音频。

        Args:
            audio_path: Path to audio file (可选，为 None 时自动提取)
            video_path: Path to original video file
            model: Whisper model size (tiny/base/small/medium/large)
            language: Language code (zh for Chinese)
            progress_callback: Optional callback for progress updates

        Returns:
            Transcript object or None if failed
        """
        if self.is_transcribing:
            logger.warning("Transcription already in progress")
            return None

        # Check if Whisper is installed
        if not await self.check_whisper_installed():
            logger.info("Whisper not installed, installing...")
            if not await self.install_whisper():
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

            # Build Whisper command
            cmd = [
                sys.executable, "-m", "whisper",
                audio_path,
                "--model", model,
                "--language", language,
                "--output_dir", output_dir,
                "--output_format", "txt,srt",
                "--verbose", "False"
            ]

            logger.info(f"Starting transcription with model: {model}")

            # Execute transcription
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            self.current_task = process

            # 初始化进度追踪器（传入进度回调）
            self.progress_tracker.reset(progress_callback=self.progress_callback)
            if self.progress_callback:
                self.progress_callback("progress", 0, "开始转写...")

            try:
                # 使用实时进度追踪（1小时超时控制）
                final_progress = await asyncio.wait_for(
                    self.progress_tracker.track_process(process, update_interval=0.3),
                    timeout=3600.0
                )

                # 等待进程完全结束
                await process.wait()

            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                self.current_task = None
                logger.error("Transcription timeout after 1 hour")
                if self.progress_callback:
                    self.progress_callback("error", 0, "转写超时（超过1小时）")
                return None

            self.current_task = None

            if process.returncode != 0:
                logger.error(f"Transcription failed with return code {process.returncode}")
                if self.progress_callback:
                    self.progress_callback("error", 0, f"转写失败（错误码：{process.returncode}）")
                return None

            # Find output files
            txt_files = glob.glob(os.path.join(output_dir, f"*{timestamp}.txt"))
            srt_files = glob.glob(os.path.join(output_dir, f"*{timestamp}.srt"))

            if not txt_files:
                logger.error("Transcription output file not found")
                return None

            # Read transcription text
            with open(txt_files[0], 'r', encoding='utf-8') as f:
                transcription_text = f.read().strip()

            # Parse SRT for segments
            segments = []
            if srt_files:
                segments = await self._parse_srt(srt_files[0])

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

            if self.progress_callback:
                self.progress_callback("complete", 100, f"转写完成！共 {len(transcription_text)} 字符")

            logger.success(f"Transcription completed: {len(transcription_text)} chars, {duration:.0f}s")
            return transcript

        except Exception as e:
            logger.error(f"Error during transcription: {e}")
            if self.progress_callback:
                self.progress_callback("error", 0, f"转写出错: {e}")
            return None
        finally:
            self.is_transcribing = False

    async def _parse_srt(self, srt_path: str) -> List[Segment]:
        """
        Parse SRT subtitle file into segments.

        Args:
            srt_path: Path to SRT file

        Returns:
            List of Segment objects
        """
        segments = []
        try:
            with open(srt_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            i = 0
            while i < len(lines):
                # Skip index number
                if i + 1 < len(lines) and '-->' in lines[i + 1]:
                    time_line = lines[i + 1].strip()
                    # Parse time format: 00:00:00,000 --> 00:00:05,000
                    if '-->' in time_line:
                        time_parts = time_line.split('-->')
                        start_time = self._parse_srt_time(time_parts[0].strip())
                        end_time = self._parse_srt_time(time_parts[1].strip())

                        # Extract text lines
                        text_lines = []
                        i += 2
                        while i < len(lines) and lines[i].strip():
                            text_lines.append(lines[i].strip())
                            i += 1

                        if text_lines:
                            segments.append(Segment(
                                start=start_time,
                                end=end_time,
                                text=' '.join(text_lines)
                            ))
                i += 1

            return segments
        except Exception as e:
            logger.error(f"Error parsing SRT file: {e}")
            return []

    def _parse_srt_time(self, time_str: str) -> float:
        """
        Parse SRT timestamp format to seconds.

        Args:
            time_str: Time string in format 00:00:00,000

        Returns:
            Time in seconds as float
        """
        try:
            time_str = time_str.replace(',', '.')
            h, m, s = time_str.split(':')
            return int(h) * 3600 + int(m) * 60 + float(s)
        except Exception:
            return 0.0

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
