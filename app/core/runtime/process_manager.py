import asyncio
import os
import queue
import threading
import time

from ...utils.logger import logger


class BackgroundService:

    _instance = None
    _lock = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = BackgroundService()
        return cls._instance

    def __init__(self):
        # 使用线程安全的 Queue 替代手动锁保护的列表
        self.task_queue = queue.Queue()
        self.is_running = False
        self.worker_thread = None
        self._idle_shutdown_seconds = 2.0
        # 添加线程锁保护共享资源
        if BackgroundService._lock is None:
            BackgroundService._lock = threading.Lock()

    def add_task(self, task_func, *args, **kwargs):
        """添加后台任务到队列"""
        self.task_queue.put((task_func, args, kwargs))
        logger.info(f"Added background task: {task_func.__name__}")

        if not self.is_running:
            self.start()

    def start(self):
        with BackgroundService._lock:
            if self.is_running:
                return

            if self.worker_thread and self.worker_thread.is_alive():
                self.is_running = True
                return

            self.is_running = True
            # 守护线程保证应用退出时不会因为后台收尾任务卡住整个进程。
            # stop(wait=True) 仍会优先尝试优雅等待已入队任务完成。
            self.worker_thread = threading.Thread(target=self._process_tasks, daemon=True)
            self.worker_thread.start()
            logger.info("Background service started")

    def stop(self, wait: bool = True, timeout: float = 600.0):
        """停止后台任务线程，已入队任务会继续执行直到队列清空。"""
        with BackgroundService._lock:
            self.is_running = False
            worker_thread = self.worker_thread

        if wait and worker_thread and worker_thread.is_alive():
            worker_thread.join(timeout=timeout)
            if worker_thread.is_alive():
                logger.warning("Background service did not stop within timeout")

    def _process_tasks(self):
        """处理后台任务队列"""
        last_activity_time = time.monotonic()

        while self.is_running or not self.task_queue.empty():
            task_func = None
            args = None
            kwargs = None

            try:
                # 使用超时的 get，允许检查 is_running 标志
                task_func, args, kwargs = self.task_queue.get(timeout=0.5)
                last_activity_time = time.monotonic()
            except queue.Empty:
                if not self.is_running and self.task_queue.empty():
                    break

                if self.is_running and self.task_queue.empty():
                    if time.monotonic() - last_activity_time >= self._idle_shutdown_seconds:
                        self.is_running = False
                continue

            try:
                logger.info(f"Executing background task: {task_func.__name__}")
                result = task_func(*args, **kwargs)
                if asyncio.iscoroutine(result):
                    # 如果是协程，需要在事件循环中运行
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            asyncio.create_task(result)
                        else:
                            loop.run_until_complete(result)
                    except RuntimeError:
                        # 没有事件循环，创建新的
                        asyncio.run(result)
                logger.info(f"Background task completed: {task_func.__name__}")
            except Exception as e:
                logger.error(f"Background task execution failed: {e}", exc_info=True)
            finally:
                # 标记任务完成
                self.task_queue.task_done()

            # 队列清空后自动退出，避免线程常驻阻塞进程退出
            if self.task_queue.empty() and self.is_running:
                last_activity_time = time.monotonic()

        logger.info("All background tasks completed, service stopped")
        self.is_running = False
        self.worker_thread = None


class AsyncProcessManager:
    def __init__(self):
        self.ffmpeg_processes = []

    def add_process(self, process):
        self.ffmpeg_processes.append(process)

    async def cleanup(self):
        for process in self.ffmpeg_processes[:]:
            try:
                if process.returncode is None:
                    logger.debug(f"Terminating process {process.pid}")
                    if os.name == "nt":
                        if process.stdin:
                            process.stdin.write(b"q")
                            await process.stdin.drain()
                    else:
                        process.terminate()

                    try:
                        await asyncio.wait_for(process.wait(), timeout=5.0)
                    except asyncio.TimeoutError:
                        logger.warning(f"Process {process.pid} did not terminate, killing it")
                        process.kill()
                        await process.wait()

                self.ffmpeg_processes.remove(process)
            except Exception as e:
                logger.error(f"Error cleaning up process: {e}")
                if process in self.ffmpeg_processes:
                    self.ffmpeg_processes.remove(process)

        logger.debug("All processes cleaned up")
