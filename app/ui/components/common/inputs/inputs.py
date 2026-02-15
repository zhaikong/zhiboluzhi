"""
文本输入组件

提供统一的样式和验证功能
"""
import flet as ft
from typing import Optional, Callable
from ....design import Win11Colors, Spacing, BorderRadius
from ....utils.logger import logger


class InputField:
    """输入框组件"""

    @staticmethod
    def create(
        label: str,
        value: str = "",
        placeholder: str = "",
        on_change: Optional[Callable] = None,
        on_submit: Optional[Callable] = None,
        password: bool = False,
        max_length: Optional[int] = None,
        prefix_icon: Optional[ft.Icon] = None,
        width: int = 300,
    ) -> ft.TextField:
        """
        创建输入框

        Args:
            label: 标签
            value: 初始值
            placeholder: 占位符
            on_change: 值变化回调
            on_submit: 提交回调
            password: 是否密码框
            max_length: 最大长度
            prefix_icon: 前缀图标
            width: 宽度

        Returns:
            ft.TextField: 输入框
        """
        return ft.TextField(
            label=label,
            value=value,
            placeholder=placeholder,
            on_change=on_change,
            on_submit=on_submit,
            password=password,
            max_length=max_length,
            prefix_icon=prefix_icon,
            width=width,
            text_size=13,
            label_style=ft.TextStyle(color=Win11Colors.TEXT_PRIMARY),
            cursor_color=Win11Colors.PRIMARY,
            border_radius=BorderRadius.SMALL,
            focused_border_color=Win11Colors.PRIMARY,
        )


class SearchInput:
    """搜索输入框组件"""

    @staticmethod
    def create(
        placeholder: str = "搜索...",
        on_change: Optional[Callable] = None,
        on_clear: Optional[Callable] = None,
        width: int = 400,
        expand: bool = False,
    ) -> ft.Row:
        """
        创建搜索输入框

        Args:
            placeholder: 占位符
            on_change: 值变化回调
            on_clear: 清除回调
            width: 宽度
            expand: 是否扩展

        Returns:
            ft.Row: 搜索框
        """
        search_field = ft.TextField(
            placeholder=placeholder,
            on_change=on_change,
            prefix_icon=ft.Icons.SEARCH,
            suffix_icon=ft.Icons.CLEAR if on_clear else None,
            on_suffix_icon_click=on_clear,
            width=width,
            expand=expand,
            text_size=13,
            border_radius=BorderRadius.MEDIUM,
            focused_border_color=Win11Colors.PRIMARY,
        )

        return ft.Row([search_field])


class NumberInput:
    """数字输入框组件"""

    @staticmethod
    def create(
        label: str,
        value: float = 0.0,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        on_change: Optional[Callable] = None,
        width: int = 200,
    ) -> ft.TextField:
        """
        创建数字输入框

        Args:
            label: 标签
            value: 初始值
            min_value: 最小值
            max_value: 最大值
            on_change: 值变化回调
            width: 宽度

        Returns:
            ft.TextField: 数字输入框
        """
        def validate_number(e):
            if e.data:
                try:
                    num_value = float(e.data)
                    if min_value is not None and num_value < min_value:
                        return
                    if max_value is not None and num_value > max_value:
                        return
                except ValueError:
                    return
            e.control.value = e.data
            e.control.update()

        return ft.TextField(
            label=label,
            value=str(value),
            on_change=validate_number,
            on_submit=on_change,
            width=width,
            text_size=13,
            text_align=ft.TextAlign.LEFT,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
