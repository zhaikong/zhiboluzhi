"""
全局加载状态管理

提供统一的加载状态显示和隐藏功能，改善用户体验
"""
import flet as ft
from typing import Optional
from ...utils.logger import logger


class LoadingOverlay:
    """
    加载叠加层管理器

    提供全局的加载状态显示和管理
    """

    def __init__(self, page: ft.Page):
        """
        初始化加载管理器

        Args:
            page: Flet 页面对象
        """
        self.page = page
        self._overlay = ft.Stack(visible=False)
        self._loading_text = ft.Text(value="加载中...", size=16)
        self._spinner = ft.ProgressRing(width=50, height=50, stroke_width=4)
        self._background = ft.Container(
            bgcolor=ft.colors.with_opacity(0.8),
            expand=True,
        )
        self._is_loading = False
        self._loading_count = 0  # 支持嵌套加载

        self._build_overlay()

    def _build_overlay(self):
        """构建加载叠加层组件"""
        self._overlay = ft.Stack(
            controls=[
                self._background,
                ft.Column(
                    controls=[
                        ft.Container(height=100),
                        ft.Row(
                            controls=[self._spinner],
                            alignment=ft.MainAxisAlignment.CENTER,
                        ),
                        ft.Container(height=20),
                        self._loading_text,
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            visible=False,
            expand=True,
        )

    def show(
        self,
        message: str = "加载中...",
        auto_hide: bool = False,
        timeout_ms: int = 30000
    ):
        """
        显示加载叠加层

        Args:
            message: 加载提示消息
            auto_hide: 是否自动隐藏
            timeout_ms: 自动隐藏超时时间（毫秒）
        """
        try:
            self._loading_count += 1
            self._loading_text.value = message
            self._overlay.visible = True
            self._is_loading = True
            self.page.update()

            logger.debug(f"Loading overlay shown (count={self._loading_count}): {message}")

            # 自动隐藏
            if auto_hide:
                self.page.run_task(
                    self._auto_hide,
                    timeout_ms
                )

        except Exception as e:
            logger.error(f"Error showing loading overlay: {e}", exc_info=True)

    def hide(self):
        """隐藏加载叠加层"""
        try:
            self._loading_count = max(0, self._loading_count - 1)

            # 只有当所有加载都完成时才隐藏
            if self._loading_count == 0:
                self._overlay.visible = False
                self._is_loading = False
                self.page.update()
                logger.debug("Loading overlay hidden")

        except Exception as e:
            logger.error(f"Error hiding loading overlay: {e}", exc_info=True)

    async def _auto_hide(self, timeout_ms: int):
        """
        自动隐藏加载层

        Args:
            timeout_ms: 超时时间
        """
        import asyncio
        await asyncio.sleep(timeout_ms / 1000.0)
        if self._is_loading:
            logger.warning(f"Loading overlay auto-hidden after {timeout_ms}ms timeout")
            self.hide()

    def is_loading(self) -> bool:
        """检查是否正在加载"""
        return self._is_loading

    def set_message(self, message: str):
        """
        更新加载消息

        Args:
            message: 新的加载消息
        """
        if self._is_loading:
            self._loading_text.value = message
            self.page.update()
            logger.debug(f"Loading message updated: {message}")

    def get_component(self) -> ft.Control:
        """获取叠加层组件用于添加到页面"""
        return self._overlay


class LoadingManager:
    """
    全局加载管理器

    管理多个加载状态的显示和隐藏
    """

    def __init__(self, page: ft.Page):
        """
        初始化加载管理器

        Args:
            page: Flet 页面对象
        """
        self.page = page
        self.loading_overlay = LoadingOverlay(page)
        self.active_loadings = {}

    def initialize(self):
        """
        初始化加载管理器

        将加载叠加层添加到页面
        """
        try:
            # 检查页面是否已经有加载叠加层
            if not hasattr(self.page, '_loading_manager_initialized'):
                # 将叠加层添加到页面
                self.page.overlay.append(self.loading_overlay.get_component())
                self.page._loading_manager_initialized = True
                logger.info("Loading manager initialized")
        except Exception as e:
            logger.error(f"Error initializing loading manager: {e}", exc_info=True)

    def show_loading(
        self,
        key: str = "default",
        message: str = "加载中...",
        auto_hide: bool = False,
        timeout_ms: int = 30000
    ):
        """
        显示加载状态

        Args:
            key: 加载任务的唯一标识
            message: 加载消息
            auto_hide: 是否自动隐藏
            timeout_ms: 自动隐藏超时
        """
        if key not in self.active_loadings or not self.active_loadings[key]:
            self.active_loadings[key] = True
            self.loading_overlay.show(message, auto_hide, timeout_ms)
            logger.debug(f"Loading shown for key: {key}")

    def hide_loading(self, key: str = "default"):
        """
        隐藏加载状态

        Args:
            key: 加载任务的唯一标识
        """
        if key in self.active_loadings:
            self.active_loadings[key] = False
            self.loading_overlay.hide()
            logger.debug(f"Loading hidden for key: {key}")

    def is_loading(self, key: str = None) -> bool:
        """
        检查是否正在加载

        Args:
            key: 检查特定的加载任务，如果为 None 则检查所有

        Returns:
            bool: 是否正在加载
        """
        if key:
            return self.active_loadings.get(key, False)
        return any(self.active_loadings.values())

    def update_message(self, message: str, key: str = None):
        """
        更新加载消息

        Args:
            message: 新的消息
            key: 特定的加载任务
        """
        if key is None or self.is_loading(key):
            self.loading_overlay.set_message(message)


# 全局单例
_global_loading_manager = None


def get_loading_manager(page: ft.Page = None) -> LoadingManager:
    """
    获取全局加载管理器实例

    Args:
        page: Flet 页面对象，首次调用时必须提供

    Returns:
        LoadingManager: 加载管理器实例
    """
    global _global_loading_manager
    if _global_loading_manager is None:
        if page is None:
            raise ValueError("Page object is required for first initialization")
        _global_loading_manager = LoadingManager(page)
    return _global_loading_manager


class LoadingContext:
    """
    加载上下文管理器

    使用 with 语句自动管理加载状态

    Example:
        async with LoadingContext(page, "加载数据..."):
            await load_data()
        # 自动隐藏加载
    """

    def __init__(
        self,
        page: ft.Page,
        message: str = "加载中...",
        key: str = None,
        auto_hide: bool = True
    ):
        self.page = page
        self.message = message
        self.key = key or "context"
        self.auto_hide = auto_hide
        self.manager = None

    async def __aenter__(self):
        self.manager = get_loading_manager(self.page)
        self.manager.show_loading(self.key, self.message, self.auto_hide)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self.manager.hide_loading(self.key)
        return False


async def with_loading(
    page: ft.Page,
    message: str = "加载中...",
    key: str = None
):
    """
    加载装饰器工厂函数

    Example:
        @with_loading(page, "加载数据")
        async def load_data():
            # ...
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            manager = get_loading_manager(page)
            loading_key = key or func.__name__
            manager.show_loading(loading_key, message)
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                manager.hide_loading(loading_key)
        return wrapper
    return decorator
