"""
Win11 风格按钮组件
支持涟漪效果、悬停动画、渐变背景
"""

import flet as ft
from typing import Optional, Callable


# ==================== 颜色系统 ====================
class Win11Colors:
    PRIMARY = "#0067C0"
    SURFACE_VARIANT = "#F3F3F3"
    SURFACE = "#F9F9F9"
    TEXT_PRIMARY = "#202124"
    TEXT_ON_PRIMARY = "#FFFFFF"
    TEXT_SECONDARY = "#5F5F5F"
    BORDER = "#E0E0E0"


class Win11DarkColors:
    PRIMARY = "#60CDFF"
    TEXT_PRIMARY = "#FFFFFF"
    SURFACE = "#2C2C2C"
    TEXT_SECONDARY = "#CCCCCC"


# ==================== 间距系统 ====================
class Spacing:
    SM = 12
    MD = 16
    LG = 20
    XS = 8


# ==================== 圆角系统 ====================
class BorderRadius:
    SMALL = 4
    MEDIUM = 8


# ==================== 动画系统 ====================
class AnimationDuration:
    FAST = 100
    MEDIUM = 200


class AnimationCurve:
    SHARP = "cubic-bezier(0.4, 0.0, 0.6, 1)"


class Win11Button(ft.ElevatedButton):
    """
    Win11 风格按钮

    特性：
    - 悬停缩放动画
    - 点击涟漪效果（通过 Flet 内置）
    - 圆角边框
    - 平滑过渡
    """

    def __init__(
        self,
        text: str,
        icon: Optional[str] = None,
        on_click: Optional[Callable] = None,
        style_type: str = "primary",  # primary, secondary, outline, text
        disabled: bool = False,
        width: Optional[int] = None,
        height: int = 40,
        **kwargs
    ):
        self.style_type = style_type
        self._get_theme_colors()

        # 根据类型设置样式
        button_style = self._get_button_style(style_type)

        # 构建内容
        content = None
        if icon:
            content = ft.Row(
                controls=[
                    ft.Icon(icon, size=18),
                    ft.Text(text),
                ],
                spacing=Spacing.SM,
            )

        super().__init__(
            text=text if not icon else None,
            content=content,
            style=button_style,
            on_click=on_click,
            disabled=disabled,
            width=width,
            height=height,
            **kwargs
        )

    def _get_theme_colors(self):
        """获取主题颜色"""
        # 默认浅色主题
        self._primary_color = Win11Colors.PRIMARY
        self._on_primary_color = Win11Colors.TEXT_ON_PRIMARY
        self._text_color = Win11Colors.TEXT_PRIMARY

    def _get_button_style(self, style_type: str) -> ft.ButtonStyle:
        """获取按钮样式"""
        if style_type == "primary":
            return ft.ButtonStyle(
                bgcolor=self._primary_color,
                color=self._on_primary_color,
                padding=ft.padding.symmetric(horizontal=Spacing.LG, vertical=Spacing.SM),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.SMALL),
                overlay_color=ft.colors.with_opacity(0.08, ft.colors.BLACK),
            )
        elif style_type == "secondary":
            return ft.ButtonStyle(
                bgcolor=Win11Colors.SURFACE_VARIANT,
                color=self._text_color,
                padding=ft.padding.symmetric(horizontal=Spacing.LG, vertical=Spacing.SM),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.SMALL),
                overlay_color=ft.colors.with_opacity(0.08, ft.colors.BLACK),
            )
        elif style_type == "outline":
            return ft.ButtonStyle(
                bgcolor=ft.colors.TRANSPARENT,
                color=self._primary_color,
                padding=ft.padding.symmetric(horizontal=Spacing.LG, vertical=Spacing.SM),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.SMALL),
                side=ft.border.BorderSide(1, self._primary_color),
                overlay_color=ft.colors.with_opacity(0.08, self._primary_color),
            )
        elif style_type == "text":
            return ft.ButtonStyle(
                bgcolor=ft.colors.TRANSPARENT,
                color=self._primary_color,
                padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.XS),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.SMALL),
                overlay_color=ft.colors.with_opacity(0.08, self._primary_color),
            )

    def update_theme(self, theme_mode: ft.ThemeMode):
        """更新主题"""
        if theme_mode == ft.ThemeMode.DARK:
            self._primary_color = Win11DarkColors.PRIMARY
            self._on_primary_color = Win11DarkColors.TEXT_PRIMARY
            self._text_color = Win11DarkColors.TEXT_PRIMARY
        else:
            self._primary_color = Win11Colors.PRIMARY
            self._on_primary_color = Win11Colors.TEXT_ON_PRIMARY
            self._text_color = Win11Colors.TEXT_PRIMARY

        self.style = self._get_button_style(self.style_type)
        self.update()


class Win11IconActionButton(ft.Container):
    """
    Win11 风格图标操作按钮

    特性：
    - 圆形/方形
    - 悬停背景变化
    - 点击缩放动画
    """

    def __init__(
        self,
        icon: str,
        on_click: Optional[Callable] = None,
        tooltip: Optional[str] = None,
        size: int = 40,
        icon_size: int = 20,
        icon_color: Optional[str] = None,
        shape: str = "circle",  # circle, square
        **kwargs
    ):
        self._get_theme_colors()
        self.icon_color = icon_color or self._text_color

        self.icon_widget = ft.Icon(
            icon,
            size=icon_size,
            color=self.icon_color,
        )

        border_radius = size / 2 if shape == "circle" else BorderRadius.SMALL

        super().__init__(
            content=self.icon_widget,
            width=size,
            height=size,
            border_radius=border_radius,
            alignment=ft.alignment.center,
            on_click=on_click,
            tooltip=tooltip,
            bgcolor=ft.colors.TRANSPARENT,
            animate=ft.Animation(
                duration=AnimationDuration.FAST,
                curve=AnimationCurve.SHARP
            ),
            **kwargs
        )

        self._setup_hover()

    def _get_theme_colors(self):
        """获取主题颜色"""
        self._surface_color = Win11Colors.SURFACE_VARIANT
        self._text_color = Win11Colors.TEXT_PRIMARY

    def _setup_hover(self):
        """设置悬停效果"""
        self.on_hover = self._on_hover
        self.on_leave = self._on_leave

    def _on_hover(self, e):
        """悬停进入"""
        self.bgcolor = self._surface_color
        self.scale = 1.05
        self.update()

    def _on_leave(self, e):
        """悬停离开"""
        self.bgcolor = ft.colors.TRANSPARENT
        self.scale = 1.0
        self.update()


class Win11CommandBar(ft.Row):
    """
    Win11 风格命令栏

    特性：
    - 主要操作按钮
    - 次要操作（图标按钮）
    - 分隔符
    - 自适应布局
    """

    def __init__(
        self,
        primary_actions: list,  # [(text, icon, callback), ...]
        secondary_actions: list = None,  # [(icon, tooltip, callback), ...]
        **kwargs
    ):
        controls = []

        # 主要操作按钮
        for action in primary_actions:
            text, icon, callback = action[:3]
            style_type = action[3] if len(action) > 3 else "primary"
            button = Win11Button(
                text=text,
                icon=icon,
                on_click=callback,
                style_type=style_type,
            )
            controls.append(button)

        # 分隔符
        if secondary_actions:
            controls.append(ft.VerticalDivider(width=1))
            ft.Container(width=Spacing.MD)

        # 次要操作（图标按钮）
        if secondary_actions:
            for action in secondary_actions:
                icon, tooltip, callback = action[:3]
                button = Win11IconActionButton(
                    icon=icon,
                    on_click=callback,
                    tooltip=tooltip,
                )
                controls.append(button)

        super().__init__(
            controls=controls,
            spacing=Spacing.SM,
            alignment=ft.MainAxisAlignment.START,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            **kwargs
        )


class Win11FAB(ft.Container):
    """
    Win11 风格浮动操作按钮 (FAB)

    特性：
    - 圆形大按钮
    - 悬停上升动画
    - 阴影效果
    """

    def __init__(
        self,
        icon: str,
        on_click: Optional[Callable] = None,
        tooltip: Optional[str] = None,
        size: int = 56,
        icon_size: int = 24,
        extended: bool = False,
        text: Optional[str] = None,
        **kwargs
    ):
        self.is_extended = extended
        self.fab_text = text

        # 图标
        icon_widget = ft.Icon(icon, size=icon_size, color=Win11Colors.TEXT_ON_PRIMARY)

        # 内容
        if extended and text:
            content = ft.Row(
                controls=[
                    icon_widget,
                    ft.Text(text, color=Win11Colors.TEXT_ON_PRIMARY),
                ],
                spacing=Spacing.SM,
            )
            width = None  # 自适应宽度
        else:
            content = icon_widget
            width = size

        super().__init__(
            content=content,
            width=width,
            height=size,
            border_radius=size / 2,
            bgcolor=Win11Colors.PRIMARY,
            alignment=ft.alignment.center,
            on_click=on_click,
            tooltip=tooltip if not extended else None,
            animate=ft.Animation(
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            ),
            **kwargs
        )

        self._setup_hover()
        self.base_width = width

    def _setup_hover(self):
        """设置悬停效果"""
        self.on_hover = self._on_hover_enter
        self.on_leave = self._on_hover_leave

    def _on_hover_enter(self, e):
        """悬停进入"""
        self.scale = 1.05
        self.shadow = ft.BoxShadow(
            blur_radius=8,
            spread_radius=2,
            color=f"rgba(0, 0, 0, 0.2)"
        )
        self.update()

    def _on_hover_leave(self, e):
        """悬停离开"""
        self.scale = 1.0
        self.shadow = None
        self.update()

    def set_loading(self, loading: bool):
        """设置加载状态"""
        if loading:
            self.content = ft.ProgressRing(stroke_width=3, width=24, height=24)
        else:
            if self.is_extended and self.fab_text:
                # 恢复扩展状态
                pass
            else:
                self.content = ft.Icon(
                    self.content.icon if hasattr(self.content, 'icon') else ft.Icons.ADD,
                    size=24,
                    color=Win11Colors.TEXT_ON_PRIMARY
                )
        self.update()
