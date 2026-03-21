"""
录制卡片操作按钮组组件

包含所有操作按钮（录制、编辑、预览、监控、删除等）
"""
import flet as ft
from typing import Callable, Optional
from .....utils.logger import logger


class ActionButtons:
    """操作按钮组组件"""

    @staticmethod
    def create_record_button(
        icon: ft.Icon,
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建录制按钮"""
        return ft.IconButton(
            icon=icon,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_edit_button(
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建编辑按钮"""
        return ft.IconButton(
            icon=ft.Icons.EDIT,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_preview_button(
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建预览按钮"""
        return ft.IconButton(
            icon=ft.Icons.VIDEO_LIBRARY,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_monitor_button(
        icon: ft.Icon,
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建监控按钮"""
        return ft.IconButton(
            icon=icon,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_delete_button(
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建删除按钮"""
        return ft.IconButton(
            icon=ft.Icons.DELETE,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_info_button(
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建信息按钮"""
        return ft.IconButton(
            icon=ft.Icons.INFO,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_folder_button(
        tooltip: str,
        on_click: Callable
    ) -> ft.IconButton:
        """创建文件夹按钮"""
        return ft.IconButton(
            icon=ft.Icons.FOLDER,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=18,
            padding=0,
        )

    @staticmethod
    def create_button_group(
        record_button: ft.IconButton,
        folder_button: ft.IconButton,
        info_button: ft.IconButton,
        preview_button: ft.IconButton,
        edit_button: ft.IconButton,
        monitor_button: ft.IconButton,
        delete_button: ft.IconButton,
    ) -> ft.Row:
        """
        创建按钮组

        Args:
            record_button: 录制按钮
            folder_button: 文件夹按钮
            info_button: 信息按钮
            preview_button: 预览按钮
            edit_button: 编辑按钮
            monitor_button: 监控按钮
            delete_button: 删除按钮

        Returns:
            ft.Row: 按钮行组件
        """
        button_row = ft.Row(
            [
                record_button,
                folder_button,
                info_button,
                preview_button,
                edit_button,
                monitor_button,
                delete_button,
            ],
            spacing=0,
            alignment=ft.MainAxisAlignment.START,
            wrap=True,
            run_spacing=4,
        )

        return button_row
