"""
进程状态机管理器

提供统一的进程生命周期管理，简化复杂的进程终止逻辑
"""
import asyncio
import os
from enum import Enum
from typing import Optional, Callable
from ...utils.logger import logger


class ProcessState(Enum):
    """进程状态枚举"""
    CREATED = "created"           # 进程已创建但未启动
    STARTING = "starting"         # 进程正在启动
    RUNNING = "running"           # 进程正在运行
    STOPPING = "stopping"         # 进程正在停止
    STOPPED = "stopped"           # 进程已停止
    FAILED = "failed"             # 进程失败
    ZOMBIE = "zombie"           # 僵尸进程


class ProcessStateMachine:
    """
    进程状态机管理器

    管理进程的完整生命周期，确保状态转换的正确性
    """

    def __init__(self, process: asyncio.subprocess.Process, name: str = "Process"):
        """
        初始化状态机

        Args:
            process: 要管理的子进程对象
            name: 进程名称（用于日志）
        """
        self.process = process
        self.name = name
        self._state = ProcessState.CREATED
        self._state_change_callbacks = []
        self._stop_timeout = 15.0  # 默认停止超时时间（秒）

    @property
    def state(self) -> ProcessState:
        """获取当前状态"""
        return self._state

    def add_state_change_callback(self, callback: Callable[[ProcessState, ProcessState], None]):
        """
        添加状态变化回调

        Args:
            callback: 回调函数，接收 (old_state, new_state)
        """
        self._state_change_callbacks.append(callback)

    def _transition_to(self, new_state: ProcessState) -> bool:
        """
        转换到新状态

        Args:
            new_state: 目标状态

        Returns:
            bool: 转换是否成功
        """
        # 定义允许的状态转换
        valid_transitions = {
            ProcessState.CREATED: [ProcessState.STARTING, ProcessState.FAILED],
            ProcessState.STARTING: [ProcessState.RUNNING, ProcessState.FAILED],
            ProcessState.RUNNING: [ProcessState.STOPPING, ProcessState.ZOMBIE, ProcessState.FAILED],
            ProcessState.STOPPING: [ProcessState.STOPPED, ProcessState.ZOMBIE],
            ProcessState.STOPPED: [],
            ProcessState.FAILED: [],
            ProcessState.ZOMBIE: [ProcessState.STOPPING],
        }

        if new_state not in valid_transitions.get(self._state, []):
            logger.warning(
                f"Invalid state transition for {self.name}: "
                f"{self._state.value} -> {new_state.value}"
            )
            return False

        old_state = self._state
        self._state = new_state

        logger.debug(f"{self.name} state transition: {old_state.value} -> {new_state.value}")

        # 触发回调
        for callback in self._state_change_callbacks:
            try:
                callback(old_state, new_state)
            except Exception as e:
                logger.error(f"State change callback error: {e}")

        return True

    async def start(self) -> bool:
        """
        启动进程

        Returns:
            bool: 启动是否成功
        """
        if self._state != ProcessState.CREATED:
            logger.warning(f"Cannot start {self.name}: not in CREATED state")
            return False

        self._transition_to(ProcessState.STARTING)

        if self.process.returncode is not None:
            # 进程已立即退出
            self._transition_to(ProcessState.FAILED)
            return False

        self._transition_to(ProcessState.RUNNING)
        return True

    async def stop(self, timeout: Optional[float] = None) -> bool:
        """
        停止进程

        Args:
            timeout: 停止超时时间（秒），None 表示使用默认值

        Returns:
            bool: 停止是否成功
        """
        if self._state not in [ProcessState.RUNNING, ProcessState.ZOMBIE]:
            logger.warning(f"Cannot stop {self.name}: not in RUNNING or ZOMBIE state")
            return False

        self._transition_to(ProcessState.STOPPING)

        if timeout is None:
            timeout = self._stop_timeout

        # 尝试优雅停止
        success = await self._graceful_stop(timeout)

        if success:
            self._transition_to(ProcessState.STOPPED)
            return True

        # 优雅停止失败，强制终止
        logger.warning(f"Graceful stop failed for {self.name}, forcing termination")
        success = await self._force_stop()

        if success:
            self._transition_to(ProcessState.STOPPED)
        else:
            self._transition_to(ProcessState.ZOMBIE)

        return success

    async def _graceful_stop(self, timeout: float) -> bool:
        """
        优雅停止进程

        Args:
            timeout: 超时时间

        Returns:
            bool: 是否成功停止
        """
        try:
            if os.name == "nt":
                # Windows: 发送 'q' 到 FFmpeg stdin
                if self.process.stdin and not self.process.stdin.is_closing():
                    try:
                        self.process.stdin.write(b"q")
                        await self.process.stdin.drain()
                        # 关闭 stdin
                        self.process.stdin.close()
                    except (BrokenPipeError, ConnectionError, OSError):
                        logger.debug(f"{self.name}: stdin already closed")
            else:
                # Unix: 发送 SIGINT
                try:
                    self.process.send_signal(2)  # SIGINT
                except (ProcessLookupError, OSError):
                    logger.debug(f"{self.name}: process already terminated")

            # 等待进程退出
            try:
                await asyncio.wait_for(self.process.wait(), timeout=timeout)
                return True
            except asyncio.TimeoutError:
                return False

        except Exception as e:
            logger.error(f"Error during graceful stop of {self.name}: {e}")
            return False

    async def _force_stop(self) -> bool:
        """
        强制停止进程

        Returns:
            bool: 是否成功终止
        """
        try:
            if self.process.returncode is None:
                logger.debug(f"Force killing {self.name}")
                self.process.kill()
                await self.process.wait()
            return True
        except Exception as e:
            logger.error(f"Error forcing stop of {self.name}: {e}")
            return False

    async def wait(self, timeout: Optional[float] = None) -> bool:
        """
        等待进程结束

        Args:
            timeout: 超时时间

        Returns:
            bool: 进程是否已结束
        """
        try:
            if timeout:
                await asyncio.wait_for(self.process.wait(), timeout=timeout)
            else:
                await self.process.wait()

            if self._state == ProcessState.RUNNING:
                self._transition_to(ProcessState.STOPPED)

            return True
        except asyncio.TimeoutError:
            logger.warning(f"Timeout waiting for {self.name} to exit")
            return False
        except Exception as e:
            logger.error(f"Error waiting for {self.name}: {e}")
            return False

    def is_running(self) -> bool:
        """检查进程是否正在运行"""
        return self._state == ProcessState.RUNNING and self.process.returncode is None

    def is_stopped(self) -> bool:
        """检查进程是否已停止"""
        return self._state in [ProcessState.STOPPED, ProcessState.FAILED]

    def is_zombie(self) -> bool:
        """检查是否为僵尸进程"""
        return self._state == ProcessState.ZOMBIE


class FFmpegProcessManager:
    """
    FFmpeg 进程专用管理器

    提供针对 FFmpeg 的特殊处理逻辑
    """

    @staticmethod
    async def launch_ffmpeg(
        ffmpeg_command: list,
        startup_info: dict,
        name: str = "FFmpeg"
    ) -> Optional[ProcessStateMachine]:
        """
        启动 FFmpeg 进程并创建状态机

        Args:
            ffmpeg_command: FFmpeg 命令列表
            startup_info: 启动信息
            name: 进程名称

        Returns:
            ProcessStateMachine: 进程状态机实例，失败返回 None
        """
        try:
            process = await asyncio.create_subprocess_exec(
                *ffmpeg_command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=startup_info
            )

            state_machine = ProcessStateMachine(process, name)
            await state_machine.start()

            return state_machine

        except Exception as e:
            logger.error(f"Failed to launch FFmpeg: {e}")
            return None
