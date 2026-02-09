"""
语音转写任务队列管理模块

管理多个转写任务的排队、并发控制、取消等操作。
"""

import asyncio
import uuid
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field

from ...utils.logger import logger


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"       # 排队中
    RUNNING = "running"       # 执行中
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"         # 失败
    CANCELLED = "cancelled"   # 已取消
    PAUSED = "paused"         # 暂停


@dataclass
class TranscriptionTask:
    """转写任务"""
    task_id: str
    video_path: str
    audio_path: Optional[str]
    model: str
    language: str
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0
    message: str = ""
    result: Optional[Any] = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    process: Optional[asyncio.subprocess.Process] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "video_path": self.video_path,
            "audio_path": self.audio_path,
            "model": self.model,
            "language": self.language,
            "status": self.status.value,
            "progress": self.progress,
            "message": self.message,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class TranscriptionTaskQueue:
    """
    转写任务队列管理器

    功能：
    - 添加任务到队列
    - 控制并发执行数量
    - 取消任务
    - 查询队列状态
    - 任务完成回调
    """

    def __init__(self, max_concurrent: int = 1):
        """
        初始化任务队列

        Args:
            max_concurrent: 最大并发任务数（默认 1）
        """
        self.max_concurrent = max_concurrent
        self.tasks: Dict[str, TranscriptionTask] = {}
        self.queue: List[str] = []  # 待执行任务 ID 列表
        self.running: List[str] = []  # 正在执行的任务 ID 列表
        self._worker_task: Optional[asyncio.Task] = None
        self._is_running = False
        self._completion_callbacks: List[Callable[[TranscriptionTask], None]] = []

    def add_completion_callback(self, callback: Callable[[TranscriptionTask], None]):
        """添加任务完成回调"""
        self._completion_callbacks.append(callback)

    def add_task(
        self,
        video_path: str,
        audio_path: Optional[str],
        model: str,
        language: str = "zh"
    ) -> str:
        """
        添加任务到队列

        Args:
            video_path: 视频文件路径
            audio_path: 音频文件路径（可选）
            model: Whisper 模型
            language: 语言代码

        Returns:
            任务 ID
        """
        task_id = str(uuid.uuid4())

        task = TranscriptionTask(
            task_id=task_id,
            video_path=video_path,
            audio_path=audio_path,
            model=model,
            language=language,
            status=TaskStatus.PENDING
        )

        self.tasks[task_id] = task
        self.queue.append(task_id)

        logger.info(f"Task added: {task_id} ({video_path})")

        # 如果队列未启动，启动 worker
        if not self._is_running:
            asyncio.create_task(self._start_worker())

        return task_id

    def cancel_task(self, task_id: str) -> bool:
        """
        取消任务

        Args:
            task_id: 任务 ID

        Returns:
            是否成功取消
        """
        if task_id not in self.tasks:
            logger.warning(f"Task not found: {task_id}")
            return False

        task = self.tasks[task_id]

        # 如果任务在队列中，直接移除
        if task_id in self.queue:
            self.queue.remove(task_id)
            task.status = TaskStatus.CANCELLED
            logger.info(f"Pending task cancelled: {task_id}")
            return True

        # 如果任务正在运行，终止进程
        if task_id in self.running and task.process:
            try:
                task.process.kill()
                # 给进程一些时间来终止
                asyncio.create_task(self._wait_for_process_termination(task.process))
                task.status = TaskStatus.CANCELLED
                self.running.remove(task_id)
                logger.info(f"Running task cancelled: {task_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to cancel task {task_id}: {e}")
                return False

        logger.warning(f"Cannot cancel task in status: {task.status}")
        return False

    async def _wait_for_process_termination(self, process: asyncio.subprocess.Process):
        """等待进程终止"""
        try:
            await asyncio.wait_for(process.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()

    def get_queue_status(self) -> List[Dict[str, Any]]:
        """
        获取队列状态

        Returns:
            任务列表（按创建时间排序）
        """
        return [
            task.to_dict()
            for task in sorted(
                self.tasks.values(),
                key=lambda t: t.created_at,
                reverse=True
            )
        ]

    def get_task(self, task_id: str) -> Optional[TranscriptionTask]:
        """获取指定任务"""
        return self.tasks.get(task_id)

    def set_max_concurrent(self, count: int):
        """
        设置最大并发数

        Args:
            count: 最大并发数（>= 1）
        """
        if count < 1:
            raise ValueError("max_concurrent must be >= 1")
        self.max_concurrent = count
        logger.info(f"Max concurrent tasks set to: {count}")

    async def _start_worker(self):
        """启动 worker 处理队列中的任务"""
        if self._is_running:
            return

        self._is_running = True
        logger.info("Task queue worker started")

        while self._is_running:
            # 检查是否有待执行任务
            if not self.queue and not self.running:
                await asyncio.sleep(0.5)
                continue

            # 检查并发限制
            if len(self.running) >= self.max_concurrent:
                await asyncio.sleep(0.5)
                continue

            # 从队列取任务
            if self.queue:
                task_id = self.queue.pop(0)
                task = self.tasks[task_id]

                # 启动任务
                asyncio.create_task(self._execute_task(task))

        logger.info("Task queue worker stopped")

    async def _execute_task(self, task: TranscriptionTask):
        """
        执行单个任务

        Args:
            task: 转写任务
        """
        task_id = task.task_id
        self.running.append(task_id)
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()

        logger.info(f"Executing task: {task_id}")

        try:
            # 这里需要调用 WhisperService 进行转写
            # 为了解耦，我们使用事件系统或回调
            # 暂时先模拟执行
            await self._simulate_transcription(task)

            # 执行完成
            if task.status != TaskStatus.CANCELLED:
                task.status = TaskStatus.COMPLETED
                task.completed_at = datetime.now()
                task.progress = 100
                task.message = "转写完成"

                # 调用完成回调
                for callback in self._completion_callbacks:
                    try:
                        callback(task)
                    except Exception as e:
                        logger.error(f"Completion callback error: {e}")

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.now()
            logger.error(f"Task execution failed: {task_id} - {e}")

        finally:
            # 从运行列表移除
            if task_id in self.running:
                self.running.remove(task_id)

    async def _simulate_transcription(self, task: TranscriptionTask):
        """
        模拟转写过程（临时实现）

        实际使用时，这个方法会被替换为真正的 WhisperService 调用
        """
        # 这里是模拟实现，实际需要集成 WhisperService
        total_steps = 100
        for i in range(total_steps + 1):
            if task.status == TaskStatus.CANCELLED:
                break

            task.progress = i
            task.message = f"转写中 {i}%"

            # 模拟处理时间
            await asyncio.sleep(0.05)

    async def stop(self):
        """停止队列 worker"""
        self._is_running = False

        # 取消所有运行中的任务
        for task_id in self.running.copy():
            self.cancel_task(task_id)

        # 清空队列
        self.queue.clear()

        logger.info("Task queue stopped")

    def get_statistics(self) -> Dict[str, int]:
        """获取队列统计信息"""
        return {
            "pending": len(self.queue),
            "running": len(self.running),
            "total": len(self.tasks),
            "max_concurrent": self.max_concurrent,
        }


# 单例实例
_task_queue: Optional[TranscriptionTaskQueue] = None


def get_task_queue() -> TranscriptionTaskQueue:
    """获取任务队列单例"""
    global _task_queue
    if _task_queue is None:
        _task_queue = TranscriptionTaskQueue()
    return _task_queue
