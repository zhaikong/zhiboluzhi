"""
短视频处理器

使用 yt-dlp 处理短视频下载请求，支持抖音、快手、TikTok 等平台。
"""

import asyncio
from typing import Optional
from .base import PlatformHandler
from streamget import StreamData
from ...download.ytdlp_wrapper import YtdlpWrapper
from ....utils.logger import logger


class VideoHandler(PlatformHandler):
    """
    通用短视频处理器

    使用 yt-dlp 处理短视频下载请求，支持多平台：
    - 抖音 (douyin.com)
    - 快手 (kuaishou.com)
    - TikTok (tiktok.com)
    - 其他 yt-dlp 支持的平台
    """

    platform = "video"

    def __init__(
        self,
        proxy: str | None = None,
        cookies: str | None = None,
        record_quality: str | None = None,
        platform: str | None = None,
        username: str | None = None,
        password: str | None = None,
        account_type: str | None = None,
    ) -> None:
        super().__init__(proxy, cookies, record_quality, platform, username, password, account_type)
        self._wrapper: Optional[YtdlpWrapper] = None

    async def get_stream_info(self, live_url: str) -> StreamData:
        """
        获取短视频信息

        Args:
            live_url: 短视频 URL

        Returns:
            StreamData 对象
        """
        try:
            logger.info(f"Fetching video info: {live_url}")

            # 检测平台
            detected_platform = self._detect_platform(live_url)
            if not self.platform:
                self.platform = detected_platform

            # 创建 yt-dlp 包装器（使用临时目录）
            import tempfile
            temp_dir = tempfile.gettempdir()

            self._wrapper = YtdlpWrapper(
                output_dir=temp_dir,
                quality=self.record_quality or "best",
            )

            # 获取视频信息
            loop = asyncio.get_event_loop()
            info = await loop.run_in_executor(
                None,
                self._wrapper._sync_get_video_info,
                live_url
            )

            # 构建返回数据
            return StreamData(
                platform=self.platform,
                anchor_name=info.get('uploader') or info.get('channel') or "Unknown",
                is_live=False,  # 短视频不是直播
                title=info.get('title') or "Untitled",
                quality=info.get('format') or info.get('format_note') or "unknown",
                m3u8_url=None,  # 短视频通常没有 m3u8
                flv_url=None,   # 短视频通常没有 flv
                record_url=live_url,
                extra={
                    'duration': info.get('duration'),
                    'thumbnail': info.get('thumbnail'),
                    'view_count': info.get('view_count'),
                    'like_count': info.get('like_count'),
                    'upload_date': info.get('upload_date'),
                    'webpage_url': info.get('webpage_url'),
                    'description': info.get('description'),
                    'uploader_id': info.get('uploader_id'),
                    'categories': info.get('categories'),
                    'tags': info.get('tags'),
                }
            )

        except Exception as e:
            logger.error(f"Failed to fetch video info: {e}")
            raise

    def _detect_platform(self, url: str) -> str:
        """
        检测视频平台

        Args:
            url: 视频 URL

        Returns:
            平台名称
        """
        url_lower = url.lower()

        # 抖音
        if 'douyin.com' in url_lower:
            return "抖音"
        # 快手
        elif 'kuaishou.com' in url_lower:
            return "快手"
        # TikTok
        elif 'tiktok.com' in url_lower:
            return "TikTok"
        # B站
        elif 'bilibili.com' in url_lower:
            return "哔哩哔哩"
        # YouTube
        elif 'youtube.com' in url_lower or 'youtu.be' in url_lower:
            return "YouTube"
        # 微博
        elif 'weibo.com' in url_lower:
            return "微博"
        # 小红书
        elif 'xiaohongshu.com' in url_lower:
            return "小红书"
        # 默认
        else:
            return "短视频"


# 注册短视频 URL 模式
VideoHandler.register(
    r"https://.*\.douyin\.com/video/",
    r"https://v\.douyin\.com/",
    r"https://.*\.kuaishou\.com/short-video/",
    r"https://.*\.kuaishou\.com/video/",
    r"https://.*\.tiktok\.com/@.*/video/",
    r"https://.*\.tiktok\.com/t/",
    r"https://.*\.tiktok\.com/fs/",
    r"https://.*\.bilibili\.com/video/",
    r"https://.*\.bilibili\.com/bangumi/play/",
)
