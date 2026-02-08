"""
下载任务数据模型

定义下载任务的数据结构和状态。
"""

from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class DownloadStatus(Enum):
    """下载状态枚举"""
    PENDING = "pending"
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


class DownloadTask:
    """
    下载任务模型

    包含视频下载任务的所有信息和状态。
    """

    def __init__(
        self,
        task_id: Optional[str] = None,
        url: Optional[str] = None,
        output_dir: Optional[str] = None,
        quality: str = "best",
        platform: Optional[str] = None,
        title: Optional[str] = None,
        thumbnail: Optional[str] = None,
    ):
        # 基本信息
        self.task_id: str = task_id or str(uuid.uuid4())
        self.url: str = url
        self.output_dir: str = output_dir
        self.quality: str = quality
        self.platform: str = platform
        self.title: str = title or "Unknown Title"
        self.thumbnail: str = thumbnail

        # 下载状态
        self.status: DownloadStatus = DownloadStatus.PENDING
        self.progress: float = 0.0  # 0-100
        self.downloaded_bytes: int = 0
        self.total_bytes: int = 0
        self.speed: float = 0  # bytes/s
        self.eta: int = 0  # 预计剩余时间（秒）

        # 格式化的显示信息
        self.speed_str: str = "0 KB/s"
        self.eta_str: str = "00:00:00"
        self.size_str: str = "0 MB"

        # 结果
        self.filepath: Optional[str] = None
        self.error: Optional[str] = None

        # 时间戳
        self.created_at: datetime = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'task_id': self.task_id,
            'url': self.url,
            'output_dir': self.output_dir,
            'quality': self.quality,
            'platform': self.platform,
            'title': self.title,
            'thumbnail': self.thumbnail,
            'status': self.status.value,
            'progress': self.progress,
            'downloaded_bytes': self.downloaded_bytes,
            'total_bytes': self.total_bytes,
            'speed': self.speed,
            'speed_str': self.speed_str,
            'eta': self.eta,
            'eta_str': self.eta_str,
            'size_str': self.size_str,
            'filepath': self.filepath,
            'error': self.error,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
        }

    def update_progress(self, progress_data: dict) -> None:
        """
        更新下载进度

        Args:
            progress_data: 进度数据字典
        """
        self.downloaded_bytes = progress_data.get('downloaded_bytes', 0)
        self.total_bytes = progress_data.get('total_bytes', 0)
        self.speed = progress_data.get('speed', 0)
        self.eta = progress_data.get('eta', 0)

        # 计算进度百分比
        if self.total_bytes > 0:
            self.progress = (self.downloaded_bytes / self.total_bytes) * 100
        else:
            self.progress = 0

        # 更新格式化的显示信息
        self._update_display_strings()

    def _update_display_strings(self) -> None:
        """更新格式化的显示信息"""
        # 速度显示
        if self.speed >= 1024 * 1024:
            self.speed_str = f"{self.speed / (1024 * 1024):.1f} MB/s"
        elif self.speed >= 1024:
            self.speed_str = f"{self.speed / 1024:.1f} KB/s"
        else:
            self.speed_str = f"{self.speed:.0f} B/s"

        # ETA 显示
        if self.eta > 0:
            hours = self.eta // 3600
            minutes = (self.eta % 3600) // 60
            seconds = self.eta % 60
            self.eta_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            self.eta_str = "00:00:00"

        # 文件大小显示
        if self.total_bytes >= 1024 * 1024 * 1024:
            self.size_str = f"{self.total_bytes / (1024 * 1024 * 1024):.1f} GB"
        elif self.total_bytes >= 1024 * 1024:
            self.size_str = f"{self.total_bytes / (1024 * 1024):.1f} MB"
        elif self.total_bytes >= 1024:
            self.size_str = f"{self.total_bytes / 1024:.1f} KB"
        else:
            self.size_str = f"{self.total_bytes} B"

    def start(self) -> None:
        """开始下载"""
        self.status = DownloadStatus.DOWNLOADING
        self.started_at = datetime.now()

    def complete(self, filepath: str) -> None:
        """完成下载"""
        self.status = DownloadStatus.COMPLETED
        self.completed_at = datetime.now()
        self.filepath = filepath
        self.progress = 100.0

    def fail(self, error: str) -> None:
        """下载失败"""
        self.status = DownloadStatus.FAILED
        self.completed_at = datetime.now()
        self.error = error

    def pause(self) -> None:
        """暂停下载"""
        self.status = DownloadStatus.PAUSED

    def cancel(self) -> None:
        """取消下载"""
        self.status = DownloadStatus.FAILED
        self.error = "Cancelled by user"
