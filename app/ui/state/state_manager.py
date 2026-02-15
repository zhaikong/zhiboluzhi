"""
全局状态管理系统

实现类似 Redux 的单向数据流状态管理
"""
from dataclasses import dataclass, field
from typing import Dict, List, Callable, Any, Optional
from copy import deepcopy
import flet as ft
from ...utils.logger import logger


@dataclass
class AppState:
    """全局应用状态"""

    # 路由状态
    current_route: str = "/home"

    # 录制任务状态
    recordings: List[Any] = field(default_factory=list)
    recordings_loading: bool = False
    recordings_filter: str = "all"
    recordings_platform_filter: str = "all"

    # 主题状态
    theme_mode: str = "light"

    # 用户设置
    user_settings: Dict[str, Any] = field(default_factory=dict)

    # UI 状态
    is_grid_view: bool = True
    sidebar_visible: bool = True

    # 通知状态
    notification_enabled: bool = True

    # 转写任务状态
    transcriptions: List[Any] = field(default_factory=list)
    transcriptions_loading: bool = False

    # 错误状态
    errors: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'current_route': self.current_route,
            'recordings': self.recordings,
            'recordings_loading': self.recordings_loading,
            'recordings_filter': self.recordings_filter,
            'recordings_platform_filter': self.recordings_platform_filter,
            'theme_mode': self.theme_mode,
            'user_settings': self.user_settings,
            'is_grid_view': self.is_grid_view,
            'sidebar_visible': self.sidebar_visible,
            'notification_enabled': self.notification_enabled,
            'transcriptions': self.transcriptions,
            'transcriptions_loading': self.transcriptions_loading,
            'errors': self.errors,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AppState':
        """从字典创建"""
        return cls(**{
            k: v for k, v in data.items()
            if k in cls.__dataclass_fields__
        })


class StateManager:
    """
    状态管理器（类似 Redux）

    提供单向数据流的状态管理
    """

    def __init__(self, page: ft.Page):
        """
        初始化状态管理器

        Args:
            page: Flet 页面对象
        """
        self.page = page
        self.state = AppState()
        self.listeners: List[Callable[[AppState], None]] = []
        self.history: List[AppState] = []  # 状态历史，用于时间旅行调试

    def subscribe(self, listener: Callable[[AppState], None]):
        """
        订阅状态变化

        Args:
            listener: 监听器函数，接收新状态
        """
        if listener not in self.listeners:
            self.listeners.append(listener)
            logger.debug(f"Subscribed to state changes: {listener.__name__}")

    def unsubscribe(self, listener: Callable[[AppState], None]):
        """
        取消订阅

        Args:
            listener: 监听器函数
        """
        if listener in self.listeners:
            self.listeners.remove(listener)
            logger.debug(f"Unsubscribed from state changes: {listener.__name__}")

    async def dispatch(self, **updates):
        """
        更新状态（Redux 风格的 action）

        Args:
            **updates: 状态更新
        """
        # 保存历史（限制最近 10 个）
        if len(self.history) >= 10:
            self.history.pop(0)
        self.history.append(deepcopy(self.state))

        # 应用更新
        for key, value in updates.items():
            if hasattr(self.state, key):
                setattr(self.state, key, value)

        logger.debug(f"State updated: {list(updates.keys())}")

        # 通知所有监听器
        for listener in self.listeners:
            try:
                result = listener(self.state)
                if asyncio.iscoroutinefunction(result):
                    await result
            except Exception as e:
                logger.error(f"Error in state listener {listener.__name__}: {e}", exc_info=True)

    def get_selector(self, key: str) -> Callable[[AppState], Any]:
        """
        创建状态选择器（类似 Redux selector）

        Args:
            key: 状态键

        Returns:
            Callable: 选择器函数

        Example:
            recordings_selector = state_manager.get_selector('recordings')
            recordings = recordings_selector(state)  # 获取当前 recordings
        """
        def selector(state: AppState) -> Any:
            return getattr(state, key, None)
        return selector

    def get_snapshot(self) -> Dict[str, Any]:
        """
        获取状态快照

        Returns:
            dict: 当前状态的字典
        """
        return self.state.to_dict()

    def restore_snapshot(self, snapshot: Dict[str, Any]):
        """
        从快照恢复状态

        Args:
            snapshot: 状态快照字典
        """
        self.state = AppState.from_dict(snapshot)
        logger.info("State restored from snapshot")


class ActionCreator:
    """
    Action 创建器

    提供标准化的状态更新方法
    """

    def __init__(self, state_manager: StateManager):
        """
        初始化 Action 创建器

        Args:
            state_manager: 状态管理器实例
        """
        self.state_manager = state_manager

    # 路由 Actions
    async def navigate_to(self, route: str):
        """导航到指定路由"""
        await self.state_manager.dispatch(current_route=route)
        logger.info(f"Navigation action: {route}")

    # 录制任务 Actions
    async def set_recordings(self, recordings: List[Any]):
        """设置录制任务列表"""
        await self.state_manager.dispatch(
            recordings=recordings,
            recordings_loading=False
        )

    async def set_recordings_loading(self, loading: bool):
        """设置录制任务加载状态"""
        await self.state_manager.dispatch(recordings_loading=loading)

    async def set_recordings_filter(self, filter_type: str, platform: str = "all"):
        """设置录制任务筛选"""
        await self.state_manager.dispatch(
            recordings_filter=filter_type,
            recordings_platform_filter=platform
        )

    async def update_recording(self, index: int, **updates):
        """更新单个录制任务"""
        recordings = self.state_manager.state.recordings
        if 0 <= index < len(recordings):
            recordings[index] = {**recordings[index], **updates}
            await self.state_manager.dispatch(recordings=recordings)

    # 主题 Actions
    async def set_theme_mode(self, mode: str):
        """设置主题模式"""
        await self.state_manager.dispatch(theme_mode=mode)
        logger.info(f"Theme mode action: {mode}")

    # UI Actions
    async def set_grid_view(self, is_grid: bool):
        """设置网格/列表视图"""
        await self.state_manager.dispatch(is_grid_view=is_grid)

    async def toggle_sidebar(self, visible: Optional[bool] = None):
        """切换侧边栏"""
        if visible is None:
            visible = not self.state_manager.state.sidebar_visible
        await self.state_manager.dispatch(sidebar_visible=visible)

    # 错误 Actions
    async def add_error(self, error: Dict[str, Any]):
        """添加错误"""
        errors = self.state_manager.state.errors[:]
        errors.append(error)
        await self.state_manager.dispatch(errors=errors)

    async def clear_errors(self):
        """清除所有错误"""
        await self.state_manager.dispatch(errors=[])

    # 转写 Actions
    async def set_transcriptions(self, transcriptions: List[Any]):
        """设置转写任务列表"""
        await self.state_manager.dispatch(
            transcriptions=transcriptions,
            transcriptions_loading=False
        )


# 全局单例
_global_state_manager = None


def get_state_manager(page: ft.Page = None) -> StateManager:
    """
    获取全局状态管理器实例

    Args:
        page: Flet 页面对象，首次调用时必须提供

    Returns:
        StateManager: 状态管理器实例
    """
    global _global_state_manager
    if _global_state_manager is None:
        if page is None:
            raise ValueError("Page object is required for first initialization")
        _global_state_manager = StateManager(page)
    return _global_state_manager


def get_action_creator(state_manager: StateManager = None) -> ActionCreator:
    """
    获取 Action 创建器实例

    Args:
        state_manager: 状态管理器实例（可选）

    Returns:
        ActionCreator: Action 创建器实例
    """
    if state_manager is None:
        state_manager = get_state_manager()
    return ActionCreator(state_manager)
