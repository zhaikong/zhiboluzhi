"""
yt-dlp 封装器

用于短视频下载功能，支持抖音、快手、TikTok 等主流平台。
"""

import asyncio
import inspect
import yt_dlp
from typing import Dict, Any, Optional, Callable, List
from ...utils.logger import logger


class YtdlpWrapper:
    """
    yt-dlp 封装器，用于短视频下载

    功能：
    - 下载视频（支持多种质量选择）
    - 获取视频信息（不下载）
    - 获取支持的视频格式列表
    - 进度回调通知
    """

    def __init__(
        self,
        output_dir: str,
        quality: str = "best",
        progress_hook: Optional[Callable] = None,
        cookie_header: Optional[str] = None,
    ):
        """
        初始化 yt-dlp 封装器

        Args:
            output_dir: 输出目录
            quality: 视频质量 (best, 1080p, 720p, 480p)
            progress_hook: 进度回调函数 (callback(status, data))
        """
        self.output_dir = output_dir
        self.quality = quality
        self.progress_hook = progress_hook
        self.cookie_header = cookie_header
        self.ydl_opts = self._get_default_opts()

    def _get_default_opts(self) -> Dict[str, Any]:
        """获取默认配置"""
        opts = {
            'outtmpl': f'{self.output_dir}/%(title)s.%(ext)s',
            'format': self._get_format_string(),
            'quiet': False,
            'no_warnings': False,
            'progress_hooks': [self._on_progress],
            'postprocessor_hooks': [self._on_post_process],
            # 字幕下载
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['zh-Hans', 'zh-Hant', 'en'],
            # 元数据
            'writethumbnail': True,
            'writeinfojson': True,
            # 代理设置（从配置读取）
            'proxy': None,
        }
        if self.cookie_header:
            opts['http_headers'] = {
                'Cookie': self.cookie_header,
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            }
        return opts

    def _get_format_string(self) -> str:
        """
        获取格式选择字符串

        参考：https://github.com/yt-dlp/yt-dlp#format-selection
        """
        quality_map = {
            'best': 'bestvideo+bestaudio/best',
            '1080p': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]',
            '720p': 'bestvideo[height<=720]+bestaudio/best[height<=720]',
            '480p': 'bestvideo[height<=480]+bestaudio/best[height<=480]',
        }
        return quality_map.get(self.quality, 'best')

    def _on_progress(self, d: Dict[str, Any]) -> None:
        """下载进度回调"""
        if d['status'] == 'downloading':
            progress_data = {
                'downloaded_bytes': d.get('downloaded_bytes', 0),
                'total_bytes': d.get('total_bytes') or d.get('total_bytes_estimate') or 0,
                'speed': d.get('speed', 0),
                'eta': d.get('eta', 0),
            }

            # 计算进度百分比
            if progress_data['total_bytes'] > 0:
                progress_data['progress'] = (progress_data['downloaded_bytes'] / progress_data['total_bytes']) * 100
            else:
                progress_data['progress'] = 0

            if self.progress_hook:
                self._dispatch_hook('progress', progress_data)

        elif d['status'] == 'finished':
            if self.progress_hook:
                self._dispatch_hook('finished', {'filepath': d['filename']})

    def _on_post_process(self, d: Dict[str, Any]) -> None:
        """后处理回调"""
        if d['status'] == 'finished':
            if self.progress_hook:
                self._dispatch_hook('post_process', d)

    def _dispatch_hook(self, status: str, data: Dict[str, Any]) -> None:
        """兼容同步/异步 progress hook。"""
        if not self.progress_hook:
            return

        try:
            result = self.progress_hook(status, data)
            if inspect.isawaitable(result):
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    asyncio.run(result)
                else:
                    loop.create_task(result)
        except Exception as e:
            logger.debug(f"Progress hook dispatch failed: {e}")

    async def download(self, url: str) -> Dict[str, Any]:
        """
        下载视频

        Args:
            url: 视频 URL

        Returns:
            下载结果：
            {
                'title': str,
                'uploader': str,
                'duration': int,
                'filepath': str,
                'thumbnail': str,
            }
        """
        try:
            logger.info(f"Starting download: {url}")

            # 在线程池中执行同步的 yt-dlp 下载
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._sync_download,
                url
            )

            logger.success(f"Download completed: {result.get('title', 'Unknown')}")
            return result

        except Exception as e:
            logger.error(f"Download failed: {e}")
            raise

    def _sync_download(self, url: str) -> Dict[str, Any]:
        """同步下载方法（在线程池中执行）"""
        with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
            # 提取信息并下载
            info = ydl.extract_info(url, download=True)

            result = {
                'title': info.get('title'),
                'uploader': info.get('uploader'),
                'uploader_id': info.get('uploader_id'),
                'duration': info.get('duration'),
                'view_count': info.get('view_count'),
                'like_count': info.get('like_count'),
                'filepath': ydl.prepare_filename(info),
                'thumbnail': info.get('thumbnail'),
                'description': info.get('description'),
                'upload_date': info.get('upload_date'),
                'webpage_url': info.get('webpage_url'),
            }

            return result

    async def get_video_info(self, url: str) -> Dict[str, Any]:
        """
        获取视频信息（不下载）

        Args:
            url: 视频 URL

        Returns:
            视频信息字典
        """
        try:
            logger.info(f"Fetching video info: {url}")

            loop = asyncio.get_event_loop()
            info = await loop.run_in_executor(
                None,
                self._sync_get_video_info,
                url
            )

            return {
                'id': info.get('id'),
                'title': info.get('title'),
                'uploader': info.get('uploader'),
                'uploader_id': info.get('uploader_id'),
                'duration': info.get('duration'),
                'thumbnail': info.get('thumbnail'),
                'view_count': info.get('view_count'),
                'like_count': info.get('like_count'),
                'upload_date': info.get('upload_date'),
                'webpage_url': info.get('webpage_url'),
                'description': info.get('description'),
            }
        except Exception as e:
            logger.error(f"Failed to get video info: {e}")
            raise

    def _sync_get_video_info(self, url: str) -> Dict[str, Any]:
        """同步获取视频信息（在线程池中执行）"""
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
            return ydl.extract_info(url, download=False)

    def get_supported_formats(self, url: str) -> List[Dict[str, Any]]:
        """
        获取支持的视频格式列表

        Args:
            url: 视频 URL

        Returns:
            格式列表：
            [
                {
                    'format_id': str,
                    'ext': str,
                    'quality': str,
                    'filesize': int,
                    'vcodec': str,
                    'acodec': str,
                    'width': int,
                    'height': int,
                }
            ]
        """
        try:
            info = self._sync_get_video_info(url)
            formats = []

            for fmt in info.get('formats', []):
                # 只包含有视频的格式
                if fmt.get('vcodec') and fmt.get('vcodec') != 'none':
                    formats.append({
                        'format_id': fmt.get('format_id'),
                        'ext': fmt.get('ext'),
                        'quality': fmt.get('format_note') or fmt.get('quality'),
                        'filesize': fmt.get('filesize'),
                        'vcodec': fmt.get('vcodec'),
                        'acodec': fmt.get('acodec'),
                        'width': fmt.get('width'),
                        'height': fmt.get('height'),
                        'fps': fmt.get('fps'),
                        'tbr': fmt.get('tbr'),  # 比特率
                    })

            # 按 tbr 降序排序
            formats.sort(key=lambda x: x.get('tbr', 0), reverse=True)
            return formats

        except Exception as e:
            logger.error(f"Failed to get supported formats: {e}")
            return []
