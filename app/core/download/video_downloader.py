"""
视频下载管理器

管理视频下载任务队列，支持并发下载、进度跟踪、暂停/恢复等功能。
"""

import asyncio
import os
from typing import List, Dict, Optional, Callable
from ...models.download.download_task_model import DownloadTask, DownloadStatus
from .ytdlp_wrapper import YtdlpWrapper
from ...utils.logger import logger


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

                # 创建 yt-dlp 包装器
                wrapper = YtdlpWrapper(
                    output_dir=task.output_dir,
                    quality=task.quality,
                    progress_hook=progress_wrapper,
                )

                # 先获取视频信息（更新标题等）
                try:
                    info = await wrapper.get_video_info(task.url)
                    if info.get('title'):
                        task.title = info['title']
                    if info.get('uploader'):
                        task.platform = task.platform or info['uploader']
                    if info.get('thumbnail'):
                        task.thumbnail = info['thumbnail']
                except Exception as e:
                    logger.warning(f"Failed to get video info, continuing: {e}")

                # 执行下载
                result = await wrapper.download(task.url)

                # 完成
                task.complete(result.get('filepath', ''))
                self.completed_downloads.append(task)

                logger.success(f"Download completed: {task.title}")

            except Exception as e:
                error_msg = str(e)
                task.fail(error_msg)
                self.failed_downloads.append(task)
                logger.error(f"Download failed: {task.task_id} - {error_msg}")

            finally:
                # 从活跃下载中移除
                self.active_downloads.pop(task.task_id, None)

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
