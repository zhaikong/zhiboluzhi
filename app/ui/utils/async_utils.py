"""
非阻塞延迟工具

提供非阻塞的延迟操作，替代 asyncio.sleep() 避免阻塞 UI
"""
import asyncio
from typing import Callable, Any, Optional
from ...utils.logger import logger


class NonBlockingDelay:
    """
    非阻塞延迟管理器

    使用 ft.Timer 或异步任务实现延迟，不阻塞事件循环
    """

    def __init__(self):
        self.pending_timers = {}

    async def delay(self, duration_ms: int, callback: Callable = None):
        """
        非阻塞延迟

        Args:
            duration_ms: 延迟时间（毫秒）
            callback: 延迟后执行的回调函数

        Returns:
            如果没有回调，返回完成的任务
        """
        try:
            duration_sec = duration_ms / 1000.0
            logger.debug(f"Non-blocking delay: {duration_ms}ms")

            await asyncio.sleep(duration_sec)

            if callback:
                logger.debug(f"Executing callback after delay: {callback.__name__}")
                if asyncio.iscoroutinefunction(callback):
                    await callback()
                else:
                    callback()
        except Exception as e:
            logger.error(f"Error in non-blocking delay: {e}", exc_info=True)

    def schedule_delay(
        self,
        key: str,
        duration_ms: int,
        callback: Callable,
        cancel_previous: bool = True
    ) -> asyncio.Task:
        """
        调度延迟任务

        Args:
            key: 任务唯一标识
            duration_ms: 延迟时间（毫秒）
            callback: 回调函数
            cancel_previous: 是否取消之前的任务

        Returns:
            异步任务对象
        """
        async def delayed_callback():
            try:
                await asyncio.sleep(duration_ms / 1000.0)
                logger.debug(f"Executing scheduled callback: {key}")
                if asyncio.iscoroutinefunction(callback):
                    await callback()
                else:
                    callback()
            except Exception as e:
                logger.error(f"Error in scheduled callback {key}: {e}", exc_info=True)
            finally:
                if key in self.pending_timers:
                    del self.pending_timers[key]

        # 取消之前的任务
        if cancel_previous and key in self.pending_timers:
            old_task = self.pending_timers[key]
            if not old_task.done():
                old_task.cancel()
                logger.debug(f"Cancelled previous delayed task: {key}")

        # 创建新任务
        task = asyncio.create_task(delayed_callback())
        self.pending_timers[key] = task

        return task

    def cancel(self, key: str):
        """
        取消延迟任务

        Args:
            key: 任务唯一标识
        """
        if key in self.pending_timers:
            task = self.pending_timers[key]
            if not task.done():
                task.cancel()
                logger.debug(f"Cancelled delayed task: {key}")
            del self.pending_timers[key]


class RetryDelay:
    """
    重试延迟管理器

    实现指数退避的重试延迟
    """

    def __init__(
        self,
        max_retries: int = 3,
        base_delay_ms: int = 1000,
        max_delay_ms: int = 10000,
        backoff_factor: float = 2.0
    ):
        """
        初始化重试延迟管理器

        Args:
            max_retries: 最大重试次数
            base_delay_ms: 基础延迟时间
            max_delay_ms: 最大延迟时间
            backoff_factor: 退避因子
        """
        self.max_retries = max_retries
        self.base_delay_ms = base_delay_ms
        self.max_delay_ms = max_delay_ms
        self.backoff_factor = backoff_factor

    async def execute_with_retry(
        self,
        func: Callable,
        *args: Any,
        **kwargs: Any
    ) -> Any:
        """
        带重试执行函数

        Args:
            func: 要执行的函数
            *args, **kwargs: 函数参数

        Returns:
            函数执行结果

        Raises:
            Exception: 重试耗尽后仍然失败
        """
        last_exception = None

        for attempt in range(self.max_retries):
            try:
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
            except Exception as e:
                last_exception = e

                if attempt < self.max_retries - 1:
                    # 计算延迟时间（指数退避）
                    delay_ms = min(
                        self.base_delay_ms * (self.backoff_factor ** attempt),
                        self.max_delay_ms
                    )

                    logger.warning(
                        f"Attempt {attempt + 1} failed, retrying in {delay_ms}ms: {e}"
                    )

                    # 非阻塞延迟
                    await asyncio.sleep(delay_ms / 1000.0)
                else:
                    logger.error(
                        f"All {self.max_retries} attempts failed"
                    )

        # 重试耗尽，抛出最后的异常
        raise last_exception


class IntervalTimer:
    """
    间隔定时器

    定期执行任务，支持启停
    """

    def __init__(self, interval_ms: int, callback: Callable):
        """
        初始化定时器

        Args:
            interval_ms: 执行间隔（毫秒）
            callback: 回调函数
        """
        self.interval_ms = interval_ms
        self.callback = callback
        self.running = False
        self.task = None

    async def _run(self):
        """定时器运行循环"""
        self.running = True
        logger.debug(f"Interval timer started: {self.interval_ms}ms")

        while self.running:
            try:
                await asyncio.sleep(self.interval_ms / 1000.0)

                if self.running:
                    logger.debug(f"Executing interval callback: {self.callback.__name__}")
                    if asyncio.iscoroutinefunction(self.callback):
                        await self.callback()
                    else:
                        self.callback()

            except Exception as e:
                logger.error(f"Error in interval timer: {e}", exc_info=True)

        logger.debug("Interval timer stopped")

    def start(self):
        """启动定时器"""
        if not self.running:
            self.task = asyncio.create_task(self._run())
            logger.info("Interval timer started")

    async def stop(self):
        """停止定时器"""
        if self.running:
            self.running = False
            if self.task and not self.task.done():
                self.task.cancel()
                try:
                    await self.task
                except asyncio.CancelledError:
                    pass
            logger.info("Interval timer stopped")


# 全局单例
_global_delay_manager = None


def get_delay_manager() -> NonBlockingDelay:
    """获取全局延迟管理器实例"""
    global _global_delay_manager
    if _global_delay_manager is None:
        _global_delay_manager = NonBlockingDelay()
    return _global_delay_manager


async def delay(duration_ms: int, callback: Callable = None):
    """
    非阻塞延迟快捷函数

    Args:
        duration_ms: 延迟时间（毫秒）
        callback: 延迟后执行的回调

    Example:
        # 方式1：仅延迟
        await delay(1000)

        # 方式2：延迟后执行回调
        await delay(1000, lambda: print("Done"))
    """
    manager = get_delay_manager()
    await manager.delay(duration_ms, callback)


def schedule_delay(
    key: str,
    duration_ms: int,
    callback: Callable,
    cancel_previous: bool = True
) -> asyncio.Task:
    """
    调度延迟任务快捷函数

    Args:
        key: 任务唯一标识
        duration_ms: 延迟时间（毫秒）
        callback: 回调函数
        cancel_previous: 是否取消之前的任务

    Example:
        schedule_delay("update", 500, update_ui)
    """
    manager = get_delay_manager()
    return manager.schedule_delay(key, duration_ms, callback, cancel_previous)
