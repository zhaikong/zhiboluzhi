"""
下载模块

包含视频下载相关的核心功能：
- yt-dlp 封装器
- 视频下载管理器
- 下载任务模型
"""

from .ytdlp_wrapper import YtdlpWrapper
from .video_downloader import VideoDownloader

__all__ = [
    "YtdlpWrapper",
    "VideoDownloader",
]
