"""
录制卡片容器组件

提供卡片的容器样式和点击事件处理
"""
import flet as ft
from typing import Optional, Callable
from .....utils.logger import logger


class CardContainer:
    """卡片容器组件"""

    @staticmethod
    def create(
        content: ft.Control,
        on_click: Optional[Callable] = None,
        bgcolor: Optional[str] = None,
        border_color: Optional[str] = None,
        is_selected: bool = False
    ) -> ft.Card:
        """
        创建卡片容器

        Args:
            content: 卡片内容
            on_click: 点击事件处理
            bgcolor: 背景颜色
            border_color: 边框颜色
            is_selected: 是否选中

        Returns:
            ft.Card: 卡片组件
        """
        container = ft.Container(
            content=content,
            padding=8,
            on_click=on_click,
            bgcolor=bgcolor,
            border_radius=5,
            border=ft.border.all(2, border_color) if border_color else None,
        )

        card = ft.Card(
            key=container.key,
            content=container,
        )

        return card
