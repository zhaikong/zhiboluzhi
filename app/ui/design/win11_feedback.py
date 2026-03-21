"""
Win11 风格反馈组件
包含 Toast、Badge、Skeleton 等反馈组件
"""

import flet as ft
from typing import Optional, List, Callable
from .design_tokens import Win11Colors, Win11DarkColors, Spacing, BorderRadius, AnimationDuration, AnimationCurve


# ==================== Toast/Snackbar 组件 ====================
class Win11Toast(ft.Container):
    """
    Win11 风格 Toast 通知

    特性：
    - 自动消失
    - 多种类型 (success, error, warning, info)
    - 图标+文本
    - 滑入动画
    """

    def __init__(
        self,
        message: str,
        toast_type: str = "info",  # success, error, warning, info
        duration: int = 3000,
        on_dismiss: Optional[Callable] = None,
        action_text: Optional[str] = None,
        on_action: Optional[Callable] = None,
        **kwargs
    ):
        self.toast_type = toast_type
        self.on_dismiss = on_dismiss
        self.duration = duration
        self.is_dismissed = False

        # 类型配置
        type_configs = {
            "success": {
                "icon": ft.Icons.CHECK_CIRCLE,
                "bg_color": Win11Colors.SUCCESS_CONTAINER,
                "icon_color": Win11Colors.SUCCESS,
                "border_color": Win11Colors.SUCCESS,
            },
            "error": {
                "icon": ft.Icons.ERROR,
                "bg_color": Win11Colors.ERROR_CONTAINER,
                "icon_color": Win11Colors.ERROR,
                "border_color": Win11Colors.ERROR,
            },
            "warning": {
                "icon": ft.Icons.WARNING,
                "bg_color": Win11Colors.WARNING_CONTAINER,
                "icon_color": Win11Colors.WARNING,
                "border_color": Win11Colors.WARNING,
            },
            "info": {
                "icon": ft.Icons.INFO,
                "bg_color": Win11Colors.INFO_CONTAINER,
                "icon_color": Win11Colors.INFO,
                "border_color": Win11Colors.INFO,
            },
        }

        config = type_configs.get(toast_type, type_configs["info"])

        # 内容构建
        controls = [
            ft.Icon(
                config["icon"],
                size=20,
                color=config["icon_color"]
            ),
            ft.Container(
                content=ft.Text(
                    message,
                    size=13,
                    color=Win11Colors.TEXT_PRIMARY,
                    weight=ft.FontWeight.W_500
                ),
                expand=True,
            ),
        ]

        # 操作按钮
        if action_text and on_action:
            controls.append(
                ft.TextButton(
                    text=action_text,
                    style=ft.ButtonStyle(
                        color=config["icon_color"],
                        padding=ft.padding.symmetric(horizontal=8, vertical=4)
                    ),
                    on_click=lambda e: self._handle_action(e, on_action)
                )
            )

        # 关闭按钮
        controls.append(
            ft.IconButton(
                icon=ft.Icons.CLOSE,
                icon_size=16,
                on_click=self._dismiss,
                style=ft.ButtonStyle(
                    padding=4
                )
            )
        )

        content = ft.Row(
            controls=controls,
            spacing=Spacing.SM,
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        )

        super().__init__(
            content=content,
            bgcolor=config["bg_color"],
            border=ft.border.all(1, config["border_color"]),
            border_radius=BorderRadius.MEDIUM,
            padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
            shadow=ft.BoxShadow(
                blur_radius=16,
                spread_radius=0,
                color=f"rgba(0, 0, 0, 0.12)",
                offset=ft.Offset(0, 4)
            ),
            animate=ft.Animation(
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            ),
            opacity=0,
            offset=ft.Offset(0, -20),
            **kwargs
        )

    def _handle_action(self, e, action_callback):
        """处理操作按钮点击"""
        self._dismiss(e)
        if action_callback:
            action_callback(e)

    def _dismiss(self, e):
        """关闭 Toast"""
        if self.is_dismissed:
            return

        self.is_dismissed = True
        self.opacity = 0
        self.offset = ft.Offset(0, -20)
        self.update()

        if self.on_dismiss:
            self.on_dismiss()

    def show(self):
        """显示 Toast（滑入动画）"""
        self.opacity = 1
        self.offset = ft.Offset(0, 0)
        self.update()

    def auto_dismiss(self):
        """自动关闭（带延迟）"""
        import asyncio
        async def delayed_dismiss():
            await asyncio.sleep(self.duration / 1000)
            if not self.is_dismissed:
                self._dismiss(None)
        return delayed_dismiss()


class Win11Badge(ft.Container):
    """
    Win11 风格徽章组件

    特性：
    - 数字/圆点显示
    - 多种颜色变体
    - 可自定义位置
    """

    def __init__(
        self,
        count: Optional[int] = None,
        badge_type: str = "primary",  # primary, success, warning, error
        size: str = "medium",  # small, medium, large
        show_zero: bool = False,
        **kwargs
    ):
        self.count = count
        self.badge_type = badge_type
        self.size = size

        # 类型颜色
        type_colors = {
            "primary": Win11Colors.PRIMARY,
            "success": Win11Colors.SUCCESS,
            "warning": Win11Colors.WARNING,
            "error": Win11Colors.ERROR,
        }

        badge_color = type_colors.get(badge_type, Win11Colors.PRIMARY)

        # 尺寸配置
        size_configs = {
            "small": {"padding": (2, 6), "font_size": 10, "height": 16},
            "medium": {"padding": (4, 8), "font_size": 11, "height": 20},
            "large": {"padding": (6, 10), "font_size": 12, "height": 24},
        }

        config = size_configs.get(size, size_configs["medium"])

        # 计算显示内容
        display_count = count
        if count is None:
            # 圆点模式
            content = None
            width = config["height"]
        elif count > 99:
            display_count = "99+"
            content = ft.Text(
                display_count,
                size=config["font_size"],
                color=ft.colors.WHITE,
                weight=ft.FontWeight.BOLD
            )
            width = None
        elif count == 0 and not show_zero:
            content = None
            width = 0
        else:
            content = ft.Text(
                str(count),
                size=config["font_size"],
                color=ft.colors.WHITE,
                weight=ft.FontWeight.W_600
            )
            width = None

        super().__init__(
            content=content,
            width=width,
            height=config["height"] if count is not None else config["height"],
            bgcolor=badge_color,
            border_radius=BorderRadius.LARGE,
            padding=ft.padding.symmetric(
                horizontal=config["padding"][1],
                vertical=config["padding"][0]
            ) if content else None,
            alignment=ft.alignment.center,
            visible=count is not None and (count > 0 or show_zero),
            **kwargs
        )


class Win11Skeleton(ft.Container):
    """
    Win11 风格骨架屏组件

    特性：
    - 渐变动画
    - 多种形状
    - 可配置尺寸
    """

    def __init__(
        self,
        width: float = 100,
        height: float = 20,
        shape: str = "rectangle",  # rectangle, circle
        border_radius: float = None,
        **kwargs
    ):
        self.shape = shape

        # 渐变动画
        gradient = ft.LinearGradient(
            begin=ft.alignment.center_left,
            end=ft.alignment.center_right,
            colors=[
                "#F0F0F0",  # 浅灰
                "#E0E0E0",  # 深灰
                "#F0F0F0",  # 浅灰
            ],
            stops=[0.0, 0.5, 1.0]
        )

        super().__init__(
            width=width,
            height=height,
            bgcolor="#F5F5F5",
            gradient=gradient,
            border_radius=border_radius or (height / 2 if shape == "circle" else BorderRadius.SMALL),
            **kwargs
        )


class Win11SkeletonCard(ft.Container):
    """
    Win11 风格卡片骨架屏

    特性：
    - 完整卡片布局
    - 多个骨架元素
    - 统一动画
    """

    def __init__(
        self,
        width: float = 300,
        height: float = 160,
        show_avatar: bool = True,
        lines: int = 3,
        **kwargs
    ):
        skeleton_items = []

        # 头像/图标
        if show_avatar:
            skeleton_items.append(
                ft.Row(
                    controls=[
                        Win11Skeleton(width=40, height=40, shape="circle"),
                        ft.Container(width=Spacing.SM),
                        ft.Column(
                            controls=[
                                Win11Skeleton(width=120, height=14),
                                ft.Container(height=Spacing.XS),
                                Win11Skeleton(width=80, height=12),
                            ],
                            spacing=0
                        )
                    ],
                    spacing=Spacing.SM
                )
            )
            skeleton_items.append(ft.Container(height=Spacing.MD))

        # 文本行
        for i in range(lines):
            width_percent = 1.0 if i < lines - 1 else 0.7
            skeleton_items.append(
                Win11Skeleton(width=width * width_percent, height=12)
            )
            if i < lines - 1:
                skeleton_items.append(ft.Container(height=Spacing.XS))

        content = ft.Column(
            controls=skeleton_items,
            spacing=0
        )

        super().__init__(
            content=content,
            width=width,
            height=height,
            padding=Spacing.MD,
            bgcolor=Win11Colors.CARD_BG,
            border_radius=BorderRadius.MEDIUM,
            border=ft.border.all(1, ft.colors.with_opacity(0.05, ft.colors.BLACK)),
            **kwargs
        )


class Win11Chip(ft.Container):
    """
    Win11 风格芯片/标签组件

    特性：
    - 可选/不可选
    - 图标+文本
    - 删除按钮
    - 悬停效果
    """

    def __init__(
        self,
        label: str,
        selected: bool = False,
        on_click: Optional[Callable] = None,
        on_delete: Optional[Callable] = None,
        chip_type: str = "default",  # default, primary, success, warning, error
        icon: Optional[str] = None,
        **kwargs
    ):
        self.selected = selected
        self.on_click_callback = on_click
        self.chip_type = chip_type

        # 类型配置
        type_configs = {
            "default": {
                "bg_color": Win11Colors.SECONDARY_CONTAINER,
                "text_color": Win11Colors.TEXT_PRIMARY,
                "selected_bg": Win11Colors.PRIMARY,
                "selected_text": ft.colors.WHITE,
            },
            "primary": {
                "bg_color": Win11Colors.PRIMARY_CONTAINER,
                "text_color": Win11Colors.PRIMARY,
                "selected_bg": Win11Colors.PRIMARY,
                "selected_text": ft.colors.WHITE,
            },
            "success": {
                "bg_color": Win11Colors.SUCCESS_CONTAINER,
                "text_color": Win11Colors.SUCCESS,
                "selected_bg": Win11Colors.SUCCESS,
                "selected_text": ft.colors.WHITE,
            },
            "warning": {
                "bg_color": Win11Colors.WARNING_CONTAINER,
                "text_color": Win11Colors.WARNING,
                "selected_bg": Win11Colors.WARNING,
                "selected_text": ft.colors.WHITE,
            },
            "error": {
                "bg_color": Win11Colors.ERROR_CONTAINER,
                "text_color": Win11Colors.ERROR,
                "selected_bg": Win11Colors.ERROR,
                "selected_text": ft.colors.WHITE,
            },
        }

        config = type_configs.get(chip_type, type_configs["default"])

        # 内容构建
        controls = []

        if icon and not selected:
            controls.append(
                ft.Icon(icon, size=16, color=config["text_color"])
            )
            controls.append(ft.Container(width=4))

        controls.append(
            ft.Text(
                label,
                size=13,
                color=config["selected_text"] if selected else config["text_color"],
                weight=ft.FontWeight.W_500 if selected else ft.FontWeight.NORMAL
            )
        )

        if on_delete and not selected:
            controls.append(ft.Container(width=4))
            controls.append(
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=14,
                    on_click=lambda e: self._handle_delete(e, on_delete),
                    style=ft.ButtonStyle(padding=4)
                )
            )

        content = ft.Row(
            controls=controls,
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        )

        super().__init__(
            content=content,
            bgcolor=config["selected_bg"] if selected else config["bg_color"],
            border_radius=BorderRadius.SMALL if selected else BorderRadius.MEDIUM,
            padding=ft.padding.symmetric(horizontal=Spacing.SM, vertical=Spacing.XS),
            on_click=self._handle_click,
            border=ft.border.all(1, config["selected_bg"]) if selected else None,
            animate=ft.Animation(
                duration=AnimationDuration.FAST,
                curve=AnimationCurve.SHARP
            ),
            **kwargs
        )

        self.config = config

    def _handle_click(self, e):
        """处理点击事件"""
        if self.on_click_callback:
            self.on_click_callback(e)

    def _handle_delete(self, e, delete_callback):
        """处理删除事件"""
        e.control.data = self
        if delete_callback:
            delete_callback(e)

    def set_selected(self, selected: bool):
        """设置选中状态"""
        self.selected = selected
        self.bgcolor = self.config["selected_bg"] if selected else self.config["bg_color"]
        self.border = ft.border.all(1, self.config["selected_bg"]) if selected else None

        # 更新文本颜色
        for control in self.content.controls:
            if isinstance(control, ft.Text):
                control.color = self.config["selected_text"] if selected else self.config["text_color"]

        # 更新图标颜色
        for control in self.content.controls:
            if isinstance(control, ft.Icon):
                control.color = self.config["selected_text"] if selected else self.config["text_color"]

        self.update()


class Win11Divider(ft.Container):
    """
    Win11 风格分隔线

    特性：
    - 带可选文本标签
    - 垂直/水平方向
    """

    def __init__(
        self,
        label: Optional[str] = None,
        orientation: str = "horizontal",  # horizontal, vertical
        thickness: float = 1,
        color: str = None,
        **kwargs
    ):
        self.orientation = orientation
        self.label_text = label

        divider_color = color or Win11Colors.DIVIDER

        if label:
            label_widget = ft.Text(
                label,
                size=12,
                color=Win11Colors.TEXT_SECONDARY
            )
            content = ft.Row(
                controls=[
                    ft.Container(
                        width=20 if orientation == "horizontal" else thickness,
                        height=thickness if orientation == "horizontal" else 20,
                        bgcolor=divider_color
                    ),
                    label_widget,
                    ft.Container(
                        width=20 if orientation == "horizontal" else thickness,
                        height=thickness if orientation == "horizontal" else 20,
                        bgcolor=divider_color,
                        expand=True if orientation == "horizontal" else None
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER if orientation == "horizontal" else None,
            ) if orientation == "horizontal" else ft.Column(
                controls=[
                    ft.Container(
                        width=thickness,
                        height=20,
                        bgcolor=divider_color
                    ),
                    label_widget,
                    ft.Container(
                        width=thickness,
                        height=20,
                        bgcolor=divider_color,
                        expand=True
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        else:
            content = ft.Container(
                width=None if orientation == "horizontal" else thickness,
                height=thickness if orientation == "horizontal" else None,
                bgcolor=divider_color,
                expand=True
            )

        super().__init__(
            content=content,
            **kwargs
        )
