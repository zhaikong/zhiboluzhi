"""
UI 性能工具类

提供防抖（debounce）和节流（throttle）功能，减少频繁的 UI 更新
"""
import asyncio
from typing import Callable, Any, Dict
from functools import wraps
from ...utils.logger import logger


class DebounceManager:
    """
    防抖管理器

    延迟执行函数，减少频繁调用，提高性能
    """

    def __init__(self):
        self.pending_tasks: Dict[str, asyncio.Task] = {}
        self.lock = asyncio.Lock()

    async def debounce(
        self,
        key: str,
        func: Callable,
        delay_ms: int = 300,
        *args: Any,
        **kwargs: Any
    ) -> Any:
        """
        防抖执行函数

        Args:
            key: 唯一标识符，用于取消之前的任务
            func: 要执行的函数
            delay_ms: 延迟时间（毫秒）
            *args, **kwargs: 函数参数

        Returns:
            函数执行结果
        """
        async def execute():
            try:
                logger.debug(f"Executing debounced task: {key}")
                result = await func(*args, **kwargs)
                logger.debug(f"Debounced task completed: {key}")
                return result
            except Exception as e:
                logger.error(f"Error in debounced task {key}: {e}", exc_info=True)
                raise
            finally:
                async with self.lock:
                    if key in self.pending_tasks:
                        del self.pending_tasks[key]

        # 取消之前的任务
        async with self.lock:
            if key in self.pending_tasks:
                old_task = self.pending_tasks[key]
                if not old_task.done():
                    old_task.cancel()
                    logger.debug(f"Cancelled previous task: {key}")

            # 创建新的延迟任务
            task = asyncio.create_task(asyncio.sleep(delay_ms / 1000.0))
            task.add_done_callback(lambda _: asyncio.create_task(execute()))
            self.pending_tasks[key] = task

        # 等待执行完成
        return await task


class ThrottleManager:
    """
    节流管理器

    限制函数执行频率，确保在指定时间内只执行一次
    """

    def __init__(self):
        self.last_executed: Dict[str, float] = {}
        self.pending_executions: Dict[str, asyncio.Event] = {}
        self.lock = asyncio.Lock()

    async def throttle(
        self,
        key: str,
        func: Callable,
        interval_ms: int = 1000,
        *args: Any,
        **kwargs: Any
    ) -> Any:
        """
        节流执行函数

        Args:
            key: 唯一标识符
            func: 要执行的函数
            interval_ms: 最小执行间隔（毫秒）
            *args, **kwargs: 函数参数

        Returns:
            函数执行结果
        """
        loop = asyncio.get_event_loop()
        current_time = loop.time()

        async with self.lock:
            last_time = self.last_executed.get(key, 0)
            time_since_last = (current_time - last_time) * 1000

            if time_since_last < interval_ms:
                # 需要等待
                wait_time = (interval_ms - time_since_last) / 1000.0
                logger.debug(f"Throttling {key}: waiting {wait_time:.2f}s")

                # 创建事件用于等待
                if key not in self.pending_executions:
                    self.pending_executions[key] = asyncio.Event()

                event = self.pending_executions[key]

            self.last_executed[key] = current_time

        # 如果需要等待
        if key in self.pending_executions:
            await self.pending_executions[key].wait()
            async with self.lock:
                if key in self.pending_executions:
                    del self.pending_executions[key]

        try:
            logger.debug(f"Executing throttled task: {key}")
            result = await func(*args, **kwargs)
            logger.debug(f"Throttled task completed: {key}")
            return result
        except Exception as e:
            logger.error(f"Error in throttled task {key}: {e}", exc_info=True)
            raise


def debounce(delay_ms: int = 300, key_arg: str = None):
    """
    防抖装饰器

    Args:
        delay_ms: 延迟时间（毫秒）
        key_arg: 用作 key 的参数名，如果为 None 则使用函数名

    Example:
        @debounce(delay_ms=300)
        async def update_card(recording):
            # 这个函数会延迟 300ms 执行
            # 如果在 300ms 内再次调用，会取消之前的调用
            pass
    """

    def decorator(func: Callable) -> Callable:
        manager = DebounceManager()

        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 确定 key
            if key_arg and key_arg in kwargs:
                key = f"{func.__name__}_{kwargs[key_arg]}"
            else:
                key = func.__name__

            return await manager.debounce(key, func, delay_ms, *args, **kwargs)

        return wrapper

    return decorator


def throttle(interval_ms: int = 1000, key_arg: str = None):
    """
    节流装饰器

    Args:
        interval_ms: 最小执行间隔（毫秒）
        key_arg: 用作 key 的参数名，如果为 None 则使用函数名

    Example:
        @throttle(interval_ms=1000)
        async def check_status(recording):
            # 这个函数最多每秒执行一次
            pass
    """

    def decorator(func: Callable) -> Callable:
        manager = ThrottleManager()

        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 确定 key
            if key_arg and key_arg in kwargs:
                key = f"{func.__name__}_{kwargs[key_arg]}"
            else:
                key = func.__name__

            return await manager.throttle(key, func, interval_ms, *args, **kwargs)

        return wrapper

    return decorator


class UpdateScheduler:
    """
    UI 更新调度器

    管理多个组件的更新，批量处理以提高性能
    """

    def __init__(self):
        self.debounce_manager = DebounceManager()
        self.updates: Dict[str, list] = {}
        self.lock = asyncio.Lock()

    async def schedule_update(
        self,
        component_id: str,
        update_func: Callable,
        delay_ms: int = 100
    ):
        """
        调度组件更新

        Args:
            component_id: 组件 ID
            update_func: 更新函数
            delay_ms: 延迟时间（毫秒）
        """
        async def batch_update():
            async with self.lock:
                if component_id in self.updates:
                    # 批量执行所有待执行的更新
                    for func in self.updates[component_id]:
                        try:
                            await func()
                        except Exception as e:
                            logger.error(f"Error in batch update for {component_id}: {e}")
                    self.updates[component_id].clear()

        async with self.lock:
            if component_id not in self.updates:
                self.updates[component_id] = []
            self.updates[component_id].append(update_func)

        # 使用防抖执行批量更新
        await self.debounce_manager.debounce(
            f"batch_{component_id}",
            batch_update,
            delay_ms
        )

    def cancel_updates(self, component_id: str):
        """
        取消组件的所有待执行更新

        Args:
            component_id: 组件 ID
        """
        asyncio.create_task(self._cancel_updates(component_id))

    async def _cancel_updates(self, component_id: str):
        async with self.lock:
            if component_id in self.updates:
                self.updates[component_id].clear()

        # 取消防抖任务
        key = f"batch_{component_id}"
        async with self.debounce_manager.lock:
            if key in self.debounce_manager.pending_tasks:
                task = self.debounce_manager.pending_tasks[key]
                if not task.done():
                    task.cancel()
                del self.debounce_manager.pending_tasks[key]
                logger.debug(f"Cancelled all updates for: {component_id}")


# 全局单例
_global_update_scheduler = None


def get_update_scheduler() -> UpdateScheduler:
    """获取全局更新调度器实例"""
    global _global_update_scheduler
    if _global_update_scheduler is None:
        _global_update_scheduler = UpdateScheduler()
    return _global_update_scheduler
