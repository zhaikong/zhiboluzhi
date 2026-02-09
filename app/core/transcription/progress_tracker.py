"""
Whisper 转写实时进度追踪模块

解析 Whisper 命令行输出，提取实时进度信息。
"""

import re
import asyncio
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass
from datetime import datetime, timedelta

from ...utils.logger import logger


@dataclass
class TranscriptionProgress:
    """转写进度数据"""
    percent: int = 0           # 进度百分比 0-100
    current_time: str = ""      # 当前处理时间 (如 "00:05")
    total_time: str = ""        # 总时长 (如 "01:30")
    speed: float = 0.0          # 处理速度 (倍速)
    eta: Optional[timedelta] = None  # 预计剩余时间

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "percent": self.percent,
            "current_time": self.current_time,
            "total_time": self.total_time,
            "speed": self.speed,
            "eta_seconds": self.eta.total_seconds() if self.eta else None
        }


class WhisperProgressTracker:
    """
    Whisper 转写进度追踪器

    功能：
    - 解析 Whisper stderr 输出
    - 计算实时进度百分比
    - 估算剩余时间
    - 计算处理速度
    """

    # Whisper 输出格式的正则表达式
    # Whisper 输出示例: "[00:00>00:05] 10%" 或 "[00:00>00:05] Detecting language"
    PROGRESS_PATTERN = re.compile(r'\[(\d+:\d+)>(\d+:\d+)\]\s*(\d+)%?')

    # 时间格式解析 (分:秒)
    TIME_PATTERN = re.compile(r'(\d+):(\d+)')

    def __init__(self, progress_callback: Optional[Callable[[str, int, str], None]] = None):
        self.start_time: Optional[datetime] = None
        self.last_percent: int = 0
        self.last_update_time: Optional[datetime] = None
        # WhisperService 风格的进度回调: (status, percent, message)
        self.progress_callback = progress_callback

    def reset(self, progress_callback: Optional[Callable[[str, int, str], None]] = None):
        """重置追踪器状态"""
        self.start_time = None
        self.last_percent = 0
        self.last_update_time = None
        if progress_callback is not None:
            self.progress_callback = progress_callback

    def set_progress_callback(self, callback: Callable[[str, int, str], None]):
        """设置进度回调函数"""
        self.progress_callback = callback

    def _parse_time(self, time_str: str) -> float:
        """
        解析时间字符串为秒数

        Args:
            time_str: 时间字符串，格式 "分:秒"

        Returns:
            秒数 (浮点数)
        """
        match = self.TIME_PATTERN.search(time_str)
        if match:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            return minutes * 60 + seconds
        return 0.0

    def parse_line(self, line: str) -> Optional[TranscriptionProgress]:
        """
        解析一行 Whisper 输出

        Args:
            line: Whisper 的 stderr 输出的一行

        Returns:
            TranscriptionProgress 对象，如果该行不包含进度信息则返回 None
        """
        match = self.PROGRESS_PATTERN.search(line)
        if not match:
            return None

        current_time_str = match.group(1)
        total_time_str = match.group(2)
        percent = int(match.group(3))

        # 初始化开始时间
        if self.start_time is None:
            self.start_time = datetime.now()

        # 解析时间
        current_seconds = self._parse_time(current_time_str)
        total_seconds = self._parse_time(total_time_str)

        # 计算处理速度
        speed = 0.0
        if self.last_update_time:
            time_diff = (datetime.now() - self.last_update_time).total_seconds()
            if time_diff > 0:
                percent_diff = percent - self.last_percent
                speed = percent_diff / time_diff  # % per second
                # 转换为倍速 (相对于音频进度)
                audio_progress_diff = current_seconds - (self.last_percent * total_seconds / 100)
                if audio_progress_diff > 0 and time_diff > 0:
                    speed = audio_progress_diff / time_diff

        # 估算剩余时间
        eta = None
        if percent > 0 and speed > 0:
            remaining_percent = 100 - percent
            eta_seconds = remaining_percent / speed if speed > 0 else 0
            eta = timedelta(seconds=eta_seconds)
        elif self.start_time and percent > 0:
            # 基于已用时间估算
            elapsed = (datetime.now() - self.start_time).total_seconds()
            eta_seconds = (elapsed / percent) * (100 - percent)
            eta = timedelta(seconds=eta_seconds)

        # 更新状态
        self.last_percent = percent
        self.last_update_time = datetime.now()

        # 调用 WhisperService 风格的回调函数
        if self.progress_callback:
            try:
                # 格式化 ETA
                eta_str = ""
                if eta:
                    if eta.total_seconds() < 60:
                        eta_str = f"约剩 {int(eta.total_seconds())} 秒"
                    elif eta.total_seconds() < 3600:
                        eta_str = f"约剩 {int(eta.total_seconds() / 60)} 分钟"
                    else:
                        eta_str = f"约剩 {int(eta.total_seconds() / 3600)} 小时"

                message = f"转写中 {percent}% {eta_str}".strip()
                self.progress_callback("progress", percent, message)
            except Exception as e:
                logger.error(f"Progress callback error: {e}")

        return progress

    async def track_process(
        self,
        process: asyncio.subprocess.Process,
        update_interval: float = 0.5
    ) -> TranscriptionProgress:
        """
        异步追踪进程输出

        Args:
            process: Whisper 子进程
            update_interval: 进度更新间隔（秒）

        Returns:
            最终的 TranscriptionProgress 对象
        """
        self.reset()
        final_progress = TranscriptionProgress()

        try:
            while True:
                line = await process.stderr.readline()
                if not line:
                    break

                line_str = line.decode('utf-8', errors='ignore').strip()
                if not line_str:
                    continue

                # 解析进度
                progress = self.parse_line(line_str)
                if progress:
                    final_progress = progress
                    logger.debug(f"Transcription progress: {progress.percent}%")

                # 小延迟，避免过度读取
                await asyncio.sleep(update_interval)

        except Exception as e:
            logger.error(f"Error tracking progress: {e}")

        return final_progress


class ProgressTrackerManager:
    """
    进度追踪管理器

    管理多个转写任务的进度追踪。
    """

    def __init__(self):
        self.trackers: Dict[str, WhisperProgressTracker] = {}

    def get_tracker(self, task_id: str) -> WhisperProgressTracker:
        """获取或创建指定任务的追踪器"""
        if task_id not in self.trackers:
            self.trackers[task_id] = WhisperProgressTracker()
        return self.trackers[task_id]

    def remove_tracker(self, task_id: str):
        """移除指定任务的追踪器"""
        if task_id in self.trackers:
            del self.trackers[task_id]


# 单例实例
_progress_manager = ProgressTrackerManager()


def get_progress_manager() -> ProgressTrackerManager:
    """获取进度追踪管理器单例"""
    return _progress_manager
