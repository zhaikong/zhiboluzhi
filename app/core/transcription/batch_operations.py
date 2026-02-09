"""
批量转写操作模块

支持批量导入视频/音频文件，批量添加到转写队列。
"""

import os
import asyncio
from typing import List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ...utils.logger import logger


@dataclass
class BatchImportItem:
    """批量导入项"""
    file_path: str
    file_name: str
    file_size: int
    is_video: bool
    audio_exists: bool = False
    status: str = "pending"  # pending, added, failed


class BatchImportManager:
    """
    批量导入管理器

    功能：
    - 扫描目录查找视频/音频文件
    - 批量添加到转写队列
    - 进度跟踪
    """

    SUPPORTED_VIDEO_EXTS = {'.mp4', '.avi', '.mkv', '.mov', '.flv', '.ts', '.webm'}
    SUPPORTED_AUDIO_EXTS = {'.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg'}

    def __init__(self):
        self.items: List[BatchImportItem] = []
        self.progress_callback: Optional[Callable[[int, int, str], None]] = None

    def set_progress_callback(self, callback: Callable[[int, int, str], None]):
        """设置进度回调 (current, total, message)"""
        self.progress_callback = callback

    def scan_directory(
        self,
        directory: str,
        recursive: bool = False,
        include_videos: bool = True,
        include_audios: bool = True
    ) -> List[BatchImportItem]:
        """
        扫描目录查找视频/音频文件

        Args:
            directory: 目录路径
            recursive: 是否递归扫描子目录
            include_videos: 是否包含视频文件
            include_audios: 是否包含音频文件

        Returns:
            文件列表
        """
        self.items.clear()
        path = Path(directory)

        if not path.exists():
            logger.error(f"Directory not found: {directory}")
            return []

        # 确定支持的扩展
        extensions = set()
        if include_videos:
            extensions.update(self.SUPPORTED_VIDEO_EXTS)
        if include_audios:
            extensions.update(self.SUPPORTED_AUDIO_EXTS)

        # 扫描文件
        if recursive:
            files = path.rglob('*')
        else:
            files = path.glob('*')

        for file_path in files:
            if not file_path.is_file():
                continue

            if file_path.suffix.lower() not in extensions:
                continue

            file_stat = file_path.stat()
            is_video = file_path.suffix.lower() in self.SUPPORTED_VIDEO_EXTS

            # 检查对应的音频文件是否存在
            audio_exists = False
            if is_video:
                audio_path = file_path.with_suffix('.wav')
                audio_exists = audio_path.exists()

            item = BatchImportItem(
                file_path=str(file_path),
                file_name=file_path.name,
                file_size=file_stat.st_size,
                is_video=is_video,
                audio_exists=audio_exists
            )

            self.items.append(item)

        logger.info(f"Scanned {len(self.items)} files from {directory}")

        # 按文件名排序
        self.items.sort(key=lambda x: x.file_name)

        return self.items

    def get_selected_items(self, selected_indices: List[int]) -> List[BatchImportItem]:
        """获取选中的文件"""
        return [self.items[i] for i in selected_indices if 0 <= i < len(self.items)]

    def add_to_queue(
        self,
        items: List[BatchImportItem],
        model: str,
        language: str = "zh",
        task_queue=None
    ) -> List[str]:
        """
        批量添加到转写队列

        Args:
            items: 要添加的文件列表
            model: Whisper 模型
            language: 语言代码
            task_queue: 任务队列实例（可选）

        Returns:
            添加的任务 ID 列表
        """
        task_ids = []
        total = len(items)

        for i, item in enumerate(items):
            try:
                # 更新进度
                if self.progress_callback:
                    self.progress_callback(i + 1, total, f"添加: {item.file_name}")

                # 确定音频路径
                audio_path = None
                if item.is_video and item.audio_exists:
                    audio_path = str(Path(item.file_path).with_suffix('.wav'))
                elif not item.is_video:
                    audio_path = item.file_path

                # 如果有任务队列，添加到队列
                if task_queue:
                    task_id = task_queue.add_task(
                        video_path=item.file_path,
                        audio_path=audio_path,
                        model=model,
                        language=language
                    )
                    task_ids.append(task_id)
                    item.status = "added"
                else:
                    # 没有队列，直接返回空列表
                    logger.warning("No task queue provided")
                    return []

            except Exception as e:
                logger.error(f"Failed to add {item.file_name}: {e}")
                item.status = "failed"

        logger.info(f"Added {len(task_ids)} tasks to queue")

        return task_ids

    def calculate_total_size(self) -> int:
        """计算选中文件的总大小"""
        return sum(item.file_size for item in self.items)

    def filter_by_status(self, status: str) -> List[BatchImportItem]:
        """按状态筛选"""
        return [item for item in self.items if item.status == status]

    def clear(self):
        """清空列表"""
        self.items.clear()


class BatchExportManager:
    """
    批量导出管理器

    功能：
    - 批量导出转写结果为不同格式
    - 生成字幕文件
    - 打包导出
    """

    EXPORT_FORMATS = {
        'txt': '纯文本',
        'srt': 'SRT 字幕',
        'vtt': 'VTT 字幕',
        'json': 'JSON 数据',
    }

    def __init__(self):
        self.transcript_manager = None

    def set_transcript_manager(self, manager):
        """设置转写管理器"""
        self.transcript_manager = manager

    async def export_batch(
        self,
        transcript_ids: List[str],
        output_dir: str,
        format: str = 'txt',
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> List[str]:
        """
        批量导出转写结果

        Args:
            transcript_ids: 转写记录 ID 列表
            output_dir: 输出目录
            format: 导出格式
            progress_callback: 进度回调

        Returns:
            导出的文件路径列表
        """
        if not self.transcript_manager:
            logger.error("Transcript manager not set")
            return []

        output_files = []
        total = len(transcript_ids)

        for i, transcript_id in enumerate(transcript_ids):
            try:
                # 更新进度
                if progress_callback:
                    progress_callback(i + 1, total, f"导出: {transcript_id}")

                # 获取转写记录
                transcript = self.transcript_manager.get(transcript_id)
                if not transcript:
                    logger.warning(f"Transcript not found: {transcript_id}")
                    continue

                # 生成输出文件路径
                base_name = Path(transcript.video_file_path).stem
                output_path = os.path.join(output_dir, f"{base_name}.{format}")

                # 根据格式导出
                if format == 'txt':
                    await self._export_txt(transcript, output_path)
                elif format == 'srt':
                    await self._export_srt(transcript, output_path)
                elif format == 'vtt':
                    await self._export_vtt(transcript, output_path)
                elif format == 'json':
                    await self._export_json(transcript, output_path)

                output_files.append(output_path)

            except Exception as e:
                logger.error(f"Failed to export {transcript_id}: {e}")

        logger.info(f"Exported {len(output_files)} files to {output_dir}")

        return output_files

    async def _export_txt(self, transcript, output_path: str):
        """导出为纯文本"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(transcript.transcription_text)

    async def _export_srt(self, transcript, output_path: str):
        """导出为 SRT 字幕"""
        with open(output_path, 'w', encoding='utf-8') as f:
            if transcript.segments:
                # 使用 segments 生成 SRT
                for i, segment in enumerate(transcript.segments, 1):
                    f.write(f"{i}\n")
                    f.write(f"{self._format_srt_time(segment.start)} --> {self._format_srt_time(segment.end)}\n")
                    f.write(f"{segment.text}\n\n")
            else:
                # 没有 segments，只写文本
                f.write(transcript.transcription_text)

    async def _export_vtt(self, transcript, output_path: str):
        """导出为 VTT 字幕"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("WEBVTT\n\n")
            if transcript.segments:
                for i, segment in enumerate(transcript.segments, 1):
                    f.write(f"{i}\n")
                    f.write(f"{self._format_vtt_time(segment.start)} --> {self._format_vtt_time(segment.end)}\n")
                    f.write(f"{segment.text}\n\n")
            else:
                f.write(transcript.transcription_text)

    async def _export_json(self, transcript, output_path: str):
        """导出为 JSON"""
        import json
        data = {
            "transcript_id": transcript.transcript_id,
            "video_file_path": transcript.video_file_path,
            "audio_file_path": transcript.audio_file_path,
            "transcription_text": transcript.transcription_text,
            "model_used": transcript.model_used,
            "language": transcript.language,
            "duration": transcript.duration,
            "created_at": transcript.created_at,
            "segments": [
                {
                    "start": s.start,
                    "end": s.end,
                    "text": s.text
                }
                for s in (transcript.segments or [])
            ]
        }
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _format_srt_time(self, seconds: float) -> str:
        """格式化 SRT 时间 (00:00:00,000)"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def _format_vtt_time(self, seconds: float) -> str:
        """格式化 VTT 时间 (00:00:00.000)"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
