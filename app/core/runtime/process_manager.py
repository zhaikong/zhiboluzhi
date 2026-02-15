import asyncio
import os
import queue
import threading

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
        if self.is_running:
            return

        self.is_running = True
        self.worker_thread = threading.Thread(target=self._process_tasks, daemon=False)
        self.worker_thread.start()
        logger.info("Background service started")

    def _process_tasks(self):
        """处理后台任务队列"""
        while self.is_running or not self.task_queue.empty():
            task_func = None
            args = None
            kwargs = None

            try:
                # 使用超时的 get，允许检查 is_running 标志
                task_func, args, kwargs = self.task_queue.get(timeout=0.5)
            except queue.Empty:
                # 队列为空，继续循环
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

        logger.info("All background tasks completed, service stopped")
        self.is_running = False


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
