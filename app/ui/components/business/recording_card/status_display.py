"""
录制卡片状态显示组件

包含时长、速度和状态标签
"""
import flet as ft
from typing import Optional
from .....utils.logger import logger


class StatusDisplay:
    """状态显示组件"""

    @staticmethod
    def create_duration_label(duration_text: str) -> ft.Text:
        """
        创建时长标签

        Args:
            duration_text: 时长文本

        Returns:
            ft.Text: 时长标签组件
        """
        return ft.Text(duration_text, size=12)

    @staticmethod
    def create_speed_label(speed_text: str) -> ft.Text:
        """
        创建速度标签

        Args:
            speed_text: 速度文本

        Returns:
            ft.Text: 速度标签组件
        """
        return ft.Text(speed_text, size=12)

    @staticmethod
    def create_status_badge(
        text: str,
        bgcolor: str,
        text_color: str
    ) -> ft.Container:
        """
        创建状态徽章

        Args:
            text: 状态文本
            bgcolor: 背景颜色
            text_color: 文本颜色

        Returns:
            ft.Container: 状态徽章组件
        """
        badge = ft.Container(
            content=ft.Text(
                text,
                size=11,
                color=text_color,
            ),
            bgcolor=bgcolor,
            padding=ft.padding.symmetric(horizontal=8, vertical=4),
            border_radius=12,
        )

        return badge
