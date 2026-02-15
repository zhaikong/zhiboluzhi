"""
状态徽章和标签组件

提供统一的样式和功能
"""
import flet as ft
from typing import Optional
from ....design import Win11Colors, Spacing, BorderRadius
from ....utils.logger import logger


class StatusBadge:
    """状态徽章组件"""

    @staticmethod
    def create(
        text: str,
        status: str = "info",  # success, warning, error, info
        size: int = 11,
    ) -> ft.Container:
        """
        创建状态徽章

        Args:
            text: 徽章文本
            status: 状态类型
            size: 文本大小

        Returns:
            ft.Container: 状态徽章
        """
        color_map = {
            "success": (Win11Colors.SUCCESS, ft.Colors.WHITE),
            "warning": (Win11Colors.WARNING, ft.Colors.BLACK),
            "error": (Win11Colors.ERROR, ft.Colors.WHITE),
            "info": (Win11Colors.INFO, ft.Colors.WHITE),
        }

        bgcolor, text_color = color_map.get(status, color_map["info"])

        return ft.Container(
            content=ft.Text(
                text,
                size=size,
                color=text_color,
                weight=ft.FontWeight.BOLD,
            ),
            bgcolor=bgcolor,
            padding=ft.padding.symmetric(horizontal=Spacing.SMALL, vertical=2),
            border_radius=BorderRadius.LARGE,
        )

    @staticmethod
    def create_online(text: str = "直播中") -> ft.Container:
        """创建直播中徽章"""
        return StatusBadge.create(text, "info")

    @staticmethod
    def create_recording(text: str = "录制中") -> ft.Container:
        """创建录制中徽章"""
        return StatusBadge.create(text, "success")

    @staticmethod
    def create_offline(text: str = "离线") -> ft.Container:
        """创建离线徽章"""
        return StatusBadge.create(text, "warning")

    @staticmethod
    def create_error(text: str = "错误") -> ft.Container:
        """创建错误徽章"""
        return StatusBadge.create(text, "error")


class InfoChip:
    """信息标签组件"""

    @staticmethod
    def create(
        text: str,
        icon: Optional[ft.Icon] = None,
        on_click: Optional[Callable] = None,
        selected: bool = False,
    ) -> ft.Container:
        """
        创建信息标签

        Args:
            text: 标签文本
            icon: 图标（可选）
            on_click: 点击事件（可选）
            selected: 是否选中

        Returns:
            ft.Container: 信息标签
        """
        content = []
        if icon:
            content.append(ft.Icon(icon, size=14))
            content.append(ft.Container(width=4))

        content.append(ft.Text(text, size=12))

        chip = ft.Container(
            content=ft.Row(content, spacing=0),
            bgcolor=Win11Colors.PRIMARY_CONTAINER if selected else Win11Colors.SECONDARY_CONTAINER,
            padding=ft.padding.symmetric(horizontal=Spacing.SMALL, vertical=4),
            border_radius=BorderRadius.MEDIUM,
            on_click=on_click,
        )

        return chip


class ProgressIndicator:
    """进度指示器组件"""

    @staticmethod
    def create_circular(
        size: int = 40,
        stroke_width: int = 4,
        color: str = Win11Colors.PRIMARY,
    ) -> ft.ProgressRing:
        """
        创建圆形进度指示器

        Args:
            size: 大小
            stroke_width: 描边宽度
            color: 颜色

        Returns:
            ft.ProgressRing: 进度环
        """
        return ft.ProgressRing(
            width=size,
            height=size,
            stroke_width=stroke_width,
            color=color,
        )

    @staticmethod
    def create_linear(
        value: float = 0.0,
        width: int = 200,
        height: int = 6,
        color: str = Win11Colors.PRIMARY,
    ) -> ft.ProgressBar:
        """
        创建线性进度指示器

        Args:
            value: 进度值（0-1）
            width: 宽度
            height: 高度
            color: 颜色

        Returns:
            ft.ProgressBar: 进度条
        """
        return ft.ProgressBar(
            width=width,
            height=height,
            value=value,
            color=color,
            bgcolor=Win11Colors.SURFACE_VARIANT,
        )
