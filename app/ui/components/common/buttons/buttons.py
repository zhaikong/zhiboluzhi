"""
统一按钮组件

提供样式统一的按钮组件
"""
import flet as ft
from typing import Optional, Callable
from ....design import Win11Colors, Spacing, BorderRadius
from ....utils.logger import logger


class PrimaryButton:
    """主要按钮组件"""

    @staticmethod
    def create(
        text: str,
        on_click: Callable,
        icon: Optional[ft.Icon] = None,
        disabled: bool = False,
        width: Optional[int] = None,
    ) -> ft.ElevatedButton:
        """
        创建主要按钮

        Args:
            text: 按钮文本
            on_click: 点击事件
            icon: 图标（可选）
            disabled: 是否禁用
            width: 按钮宽度

        Returns:
            ft.ElevatedButton: 主要按钮
        """
        return ft.ElevatedButton(
            text=text,
            icon=icon,
            on_click=on_click,
            disabled=disabled,
            width=width,
            bgcolor=Win11Colors.PRIMARY,
            color=ft.Colors.WHITE,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorderRadius(BorderRadius.MEDIUM),
                padding=ft.padding.symmetric(
                    horizontal=Spacing.MEDIUM,
                    vertical=Spacing.SMALL
                ),
            ),
        )


class SecondaryButton:
    """次要按钮组件"""

    @staticmethod
    def create(
        text: str,
        on_click: Callable,
        icon: Optional[ft.Icon] = None,
        disabled: bool = False,
        width: Optional[int] = None,
    ) -> ft.OutlinedButton:
        """
        创建次要按钮

        Args:
            text: 按钮文本
            on_click: 点击事件
            icon: 图标（可选）
            disabled: 是否禁用
            width: 按钮宽度

        Returns:
            ft.OutlinedButton: 次要按钮
        """
        return ft.OutlinedButton(
            text=text,
            icon=icon,
            on_click=on_click,
            disabled=disabled,
            width=width,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorderRadius(BorderRadius.MEDIUM),
                padding=ft.padding.symmetric(
                    horizontal=Spacing.MEDIUM,
                    vertical=Spacing.SMALL
                ),
            ),
        )


class IconButton:
    """图标按钮组件"""

    @staticmethod
    def create(
        icon: ft.Icon,
        tooltip: str,
        on_click: Callable,
        icon_size: int = 18,
        icon_color: Optional[str] = None,
        bgcolor: Optional[str] = None,
    ) -> ft.IconButton:
        """
        创建图标按钮

        Args:
            icon: 图标
            tooltip: 工具提示
            on_click: 点击事件
            icon_size: 图标大小
            icon_color: 图标颜色
            bgcolor: 背景颜色

        Returns:
            ft.IconButton: 图标按钮
        """
        return ft.IconButton(
            icon=icon,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=icon_size,
            icon_color=icon_color,
            bgcolor=bgcolor,
            padding=0,
        )


class ButtonGroup:
    """按钮组组件"""

    @staticmethod
    def create(
        buttons: List[ft.Button],
        spacing: float = 8.0,
        alignment: ft.MainAxisAlignment = ft.MainAxisAlignment.START,
    ) -> ft.Row:
        """
        创建按钮组

        Args:
            buttons: 按钮列表
            spacing: 按钮间距
            alignment: 对齐方式

        Returns:
            ft.Row: 按钮组
        """
        return ft.Row(
            buttons,
            spacing=spacing,
            alignment=alignment,
        )
