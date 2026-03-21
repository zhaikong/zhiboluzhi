"""
视频下载管理器

管理视频下载任务队列，支持并发下载、进度跟踪、暂停/恢复等功能。
"""

import asyncio
import os
import httpx
from typing import List, Dict, Optional, Callable
from ...models.download.download_task_model import DownloadTask, DownloadStatus
from .ytdlp_wrapper import YtdlpWrapper
from .short_video_api import DouyinVideoAPI, KuaishouVideoAPI
from ...utils.logger import logger
from ...scripts.ffmpeg_install import get_ffmpeg_exe


class VideoDownloader:
    """
    视频下载管理器

    功能：
    - 添加下载任务
    - 并发下载控制
    - 进度跟踪
    - 暂停/恢复/取消下载
    - 任务状态查询
    """

    def __init__(self, max_concurrent: int = 3):
        """
        初始化下载管理器

        Args:
            max_concurrent: 最大并发下载数
        """
        self.max_concurrent: int = max_concurrent
        self.download_queue: List[DownloadTask] = []
        self.active_downloads: Dict[str, DownloadTask] = {}
        self.completed_downloads: List[DownloadTask] = []
        self.failed_downloads: List[DownloadTask] = []
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._cancel_flags: Dict[str, bool] = {}
        self.douyin_api = DouyinVideoAPI()
        self.kuaishou_api = KuaishouVideoAPI()
        self.supported_patterns = {
            "douyin": ("douyin.com", "iesdouyin.com", "v.douyin.com"),
            "kuaishou": ("kuaishou.com", "kuaishouapp.com", "v.kuaishou.com", "chenzhongtech.com"),
            "tiktok": ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com"),
        }

    async def _prepare_fallback_url(self, url: str, platform: Optional[str]) -> str:
        if platform == "douyin" and "v.douyin.com" in (url or ""):
            return await self.douyin_api._resolve_short_url(url)
        return url

    async def add_download(
        self,
        url: str,
        output_dir: str,
        quality: str = "best",
        platform: Optional[str] = None,
        title: Optional[str] = None,
        thumbnail: Optional[str] = None,
        progress_callback: Optional[Callable] = None,
    ) -> DownloadTask:
        """
        添加下载任务

        Args:
            url: 视频 URL
            output_dir: 输出目录
            quality: 视频质量
            platform: 平台名称
            title: 视频标题
            thumbnail: 缩略图 URL
            progress_callback: 进度回调函数

        Returns:
            下载任务对象
        """
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

        # 创建任务
        platform = platform or self.detect_platform(url)
        if platform is None:
            raise ValueError("当前仅支持抖音、快手、TikTok 的单个短视频链接")

        task = DownloadTask(
            url=url,
            output_dir=output_dir,
            quality=quality,
            platform=platform,
            title=title,
            thumbnail=thumbnail,
        )

        self.download_queue.append(task)

        # 启动下载任务
        asyncio.create_task(self._process_download(task, progress_callback))

        logger.info(f"Download task added: {task.task_id} - {task.title}")
        return task

    def detect_platform(self, url: str) -> Optional[str]:
        url_lower = (url or "").lower()
        for platform_name, patterns in self.supported_patterns.items():
            if any(pattern in url_lower for pattern in patterns):
                return platform_name
        return None

    def _should_use_native_api(self, url: str) -> bool:
        """
        判断是否应该使用原生 API

        Args:
            url: 视频 URL

        Returns:
            是否使用原生 API
        """
        platform = self.detect_platform(url)
        return platform in {"douyin", "kuaishou"}

    async def _get_video_info_native(self, url: str) -> Optional[Dict]:
        """
        使用原生 API 获取视频信息

        Args:
            url: 视频 URL

        Returns:
            视频信息字典，如果失败返回 None
        """
        try:
            platform = self.detect_platform(url)
            if platform == 'douyin':
                return await self.douyin_api.get_video_info(url)
            elif platform == 'kuaishou':
                return await self.kuaishou_api.get_video_info(url)
            else:
                return None
        except Exception as e:
            logger.warning(f"Native API get_video_info failed: {e}")
            return None

    async def _download_video_native(
        self,
        video_url: str,
        output_path: str,
        progress_callback: Optional[Callable] = None
    ) -> str:
        """
        使用原生 API 下载视频

        Args:
            video_url: 视频 URL
            output_path: 输出路径
            progress_callback: 进度回调

        Returns:
            下载的文件路径
        """
        if ".m3u8" in video_url:
            return await self._download_hls_with_ffmpeg(video_url, output_path, progress_callback)

        try:
            async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
                async with client.stream("GET", video_url) as response:
                    response.raise_for_status()

                    total_size = int(response.headers.get('content-length', 0))
                    downloaded = 0
                    with open(output_path, 'wb') as f:
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            f.write(chunk)
                            downloaded += len(chunk)

                            if total_size > 0 and progress_callback:
                                progress = {
                                    'downloaded_bytes': downloaded,
                                    'total_bytes': total_size,
                                    'progress': (downloaded / total_size) * 100,
                                }
                                progress_callback('progress', progress)
        except Exception as primary_error:
            logger.warning(f"httpx direct download failed, falling back to curl: {primary_error}")
            return await self._download_with_curl(video_url, output_path, progress_callback)

        return output_path

    async def _download_with_curl(
        self,
        video_url: str,
        output_path: str,
        progress_callback: Optional[Callable] = None
    ) -> str:
        process = await asyncio.create_subprocess_exec(
            "curl",
            "-L",
            "--fail",
            "-A",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "-o",
            output_path,
            video_url,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode != 0 or not os.path.exists(output_path) or os.path.getsize(output_path) <= 0:
            error_msg = stderr.decode("utf-8", errors="ignore") if stderr else "curl download failed"
            raise ValueError(f"curl 下载失败: {error_msg.strip()}")

        if progress_callback:
            file_size = os.path.getsize(output_path)
            progress_callback(
                "progress",
                {"downloaded_bytes": file_size, "total_bytes": file_size, "progress": 100},
            )
        return output_path

    async def _download_hls_with_ffmpeg(
        self,
        video_url: str,
        output_path: str,
        progress_callback: Optional[Callable] = None
    ) -> str:
        ffmpeg_exe = get_ffmpeg_exe()
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            video_url,
            "-c",
            "copy",
            "-bsf:a",
            "aac_adtstoasc",
            "-movflags",
            "+faststart",
            output_path,
        ]

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode != 0:
            error_msg = stderr.decode("utf-8", errors="ignore") if stderr else "Unknown ffmpeg error"
            raise ValueError(f"HLS 下载失败: {error_msg}")

        if progress_callback:
            progress_callback("progress", {"downloaded_bytes": 1, "total_bytes": 1, "progress": 100})

        return output_path

    async def _download_with_ytdlp(
        self,
        task: DownloadTask,
        progress_wrapper: Callable[[str, dict], None],
    ) -> None:
        """使用 yt-dlp 执行下载，作为通用或失败回退路径。"""
        target_url = await self._prepare_fallback_url(task.url, self.detect_platform(task.url))
        wrapper = YtdlpWrapper(
            output_dir=task.output_dir,
            quality=task.quality,
            progress_hook=progress_wrapper,
        )

        result = await wrapper.download(target_url)
        task.complete(result.get('filepath', ''))
        self.completed_downloads.append(task)
        logger.success(f"Download completed (yt-dlp): {task.title}")

    async def _process_download(
        self,
        task: DownloadTask,
        progress_callback: Optional[Callable] = None,
    ) -> None:
        """
        处理下载任务

        Args:
            task: 下载任务
            progress_callback: 进度回调
        """
        async with self._semaphore:
            # 检查是否被取消
            if self._cancel_flags.get(task.task_id, False):
                self._cancel_flags.pop(task.task_id, None)
                return

            # 移动到活跃下载
            if task in self.download_queue:
                self.download_queue.remove(task)
            self.active_downloads[task.task_id] = task

            # 创建进度回调包装器
            def progress_wrapper(status: str, data: dict):
                if status == 'progress':
                    task.update_progress(data)
                elif status == 'finished':
                    task.complete(data.get('filepath', ''))
                elif status == 'post_process':
                    logger.debug(f"Post-processing: {task.task_id}")

                # 调用外部回调
                if progress_callback:
                    progress_callback(task)

            try:
                # 开始下载
                task.start()

                # 判断使用哪种下载方式
                use_native_api = self._should_use_native_api(task.url)

                # 先获取视频信息（更新标题等）
                if use_native_api:
                    # 使用原生 API 获取视频信息
                    try:
                        info = await self._get_video_info_native(task.url)
                        if info:
                            if info.get('title'):
                                task.title = info['title']
                            if info.get('author', {}).get('nickname'):
                                task.platform = task.platform or info['author']['nickname']
                            if info.get('cover'):
                                task.thumbnail = info['cover']
                            logger.info(f"Native API got video info: {task.title}")
                    except Exception as e:
                        logger.warning(f"Native API get_video_info failed: {e}")
                else:
                    # 使用 yt-dlp 获取视频信息
                    wrapper = YtdlpWrapper(
                        output_dir=task.output_dir,
                        quality=task.quality,
                        progress_hook=progress_wrapper,
                    )
                    try:
                        info = await wrapper.get_video_info(task.url)
                        if info.get('title'):
                            task.title = info['title']
                        if info.get('uploader'):
                            task.platform = task.platform or info['uploader']
                        if info.get('thumbnail'):
                            task.thumbnail = info['thumbnail']
                    except Exception as e:
                        logger.warning(f"yt-dlp get_video_info failed: {e}")

                # 执行下载
                if use_native_api:
                    try:
                        # 使用原生 API 下载
                        info = await self._get_video_info_native(task.url)
                        if not info or not info.get('video_url'):
                            raise ValueError("无法获取视频下载链接")

                        # 生成文件名
                        filename = self._generate_filename(info)
                        output_path = os.path.join(task.output_dir, filename)

                        # 下载视频
                        await self._download_video_native(
                            info['video_url'],
                            output_path,
                            lambda status, data: progress_wrapper(status, data)
                        )

                        # 完成
                        task.complete(output_path)
                        self.completed_downloads.append(task)
                        logger.success(f"Download completed (native API): {task.title}")
                    except Exception as native_error:
                        logger.warning(
                            f"Native API download failed for {task.platform}, falling back to yt-dlp: {native_error}"
                        )
                        await self._download_with_ytdlp(task, progress_wrapper)
                else:
                    await self._download_with_ytdlp(task, progress_wrapper)

            except Exception as e:
                error_msg = str(e)
                task.fail(error_msg)
                self.failed_downloads.append(task)
                logger.error(f"Download failed: {task.task_id} - {error_msg}")

            finally:
                # 从活跃下载中移除
                self.active_downloads.pop(task.task_id, None)

    def _generate_filename(self, video_info: Dict) -> str:
        """
        生成安全的文件名

        Args:
            video_info: 视频信息字典

        Returns:
            文件名（不含扩展名）
        """
        # 获取标题
        title = video_info.get('title', 'video')

        # 清理文件名：移除非法字符
        import re
        title = re.sub(r'[<>:"/\\|?*]', '', title)
        title = title.strip()

        # 限制长度
        if len(title) > 100:
            title = title[:100]

        # 如果标题为空，使用默认名称
        if not title:
            title = f"video_{video_info.get('aweme_id', video_info.get('video_id', 'unknown'))}"

        return f"{title}.mp4"

    async def cancel_download(self, task_id: str) -> bool:
        """
        取消下载任务

        Args:
            task_id: 任务 ID

        Returns:
            是否成功取消
        """
        # 设置取消标志
        self._cancel_flags[task_id] = True

        # 从队列中移除（如果还在队列中）
        for task in self.download_queue:
            if task.task_id == task_id:
                task.cancel()
                self.download_queue.remove(task)
                return True

        # 如果正在下载，等待取消完成
        if task_id in self.active_downloads:
            task = self.active_downloads[task_id]
            # 等待任务完成取消
            for _ in range(50):  # 最多等待5秒
                if task_id not in self.active_downloads:
                    return True
                await asyncio.sleep(0.1)
            return False

        return False

    async def pause_download(self, task_id: str) -> bool:
        """
        暂停下载任务

        注意：yt-dlp 不支持真正的暂停，这里只是取消下载
        可以在将来实现断点续传功能

        Args:
            task_id: 任务 ID

        Returns:
            是否成功暂停
        """
        return await self.cancel_download(task_id)

    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """
        获取任务状态

        Args:
            task_id: 任务 ID

        Returns:
            任务状态字典，如果任务不存在返回 None
        """
        # 在队列中查找
        for task in self.download_queue:
            if task.task_id == task_id:
                return task.to_dict()

        # 在活跃下载中查找
        if task_id in self.active_downloads:
            return self.active_downloads[task_id].to_dict()

        # 在已完成下载中查找
        for task in self.completed_downloads:
            if task.task_id == task_id:
                return task.to_dict()

        # 在失败下载中查找
        for task in self.failed_downloads:
            if task.task_id == task_id:
                return task.to_dict()

        return None

    def get_all_tasks(self) -> List[Dict]:
        """
        获取所有任务

        Returns:
            所有任务的字典列表
        """
        tasks = []

        for task in self.download_queue:
            tasks.append(task.to_dict())

        for task in self.active_downloads.values():
            tasks.append(task.to_dict())

        for task in self.completed_downloads:
            tasks.append(task.to_dict())

        for task in self.failed_downloads:
            tasks.append(task.to_dict())

        return tasks

    def get_active_count(self) -> int:
        """获取活跃下载数"""
        return len(self.active_downloads)

    def get_queue_count(self) -> int:
        """获取队列中的任务数"""
        return len(self.download_queue)

    def clear_completed(self) -> int:
        """
        清除已完成的任务

        Returns:
            清除的任务数量
        """
        count = len(self.completed_downloads)
        self.completed_downloads.clear()
        return count

    def clear_failed(self) -> int:
        """
        清除失败的任务

        Returns:
            清除的任务数量
        """
        count = len(self.failed_downloads)
        self.failed_downloads.clear()
        return count
