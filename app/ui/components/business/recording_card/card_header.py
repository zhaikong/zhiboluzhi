"""
录制卡片头部组件

包含标题、状态徽章和显示名称
"""
import flet as ft
from .....utils.logger import logger


class CardHeader:
    """卡片头部组件"""

    @staticmethod
    def create(
        display_title: str,
        status_config: dict,
        status_label: ft.Control = None
    ) -> ft.Row:
        """
        创建卡片头部

        Args:
            display_title: 显示标题
            status_config: 状态配置（包含 text、bgcolor、text_color）
            status_label: 状态标签控件（可选）

        Returns:
            ft.Row: 头部行组件
        """
        title_text = ft.Text(
            display_title,
            size=14,
            selectable=True,
            max_lines=1,
            no_wrap=True,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
        )

        if status_label:
            row_controls = [title_text, status_label]
        else:
            # 如果没有状态标签，只显示标题
            row_controls = [title_text]

        header_row = ft.Row(
            row_controls,
            alignment=ft.MainAxisAlignment.START,
            spacing=5,
            tight=True,
        )

        return header_row
