"""
Win11 风格导航组件
可折叠侧边栏，支持平滑动画过渡
"""

import flet as ft
import asyncio
from typing import Optional, Callable, List
from datetime import datetime


# ==================== 颜色系统 ====================
class Win11Colors:
    PRIMARY = "#0067C0"
    PRIMARY_LIGHT = "#60CDFF"
    SURFACE = "#F9F9F9"
    SURFACE_VARIANT = "#F3F3F3"
    TEXT_PRIMARY = "#202124"
    TEXT_SECONDARY = "#5F5F5F"
    TEXT_DISABLED = "#A0A0A0"
    DIVIDER = "#E8E8E8"
    BORDER = "#E0E0E0"


class Win11DarkColors:
    PRIMARY = "#60CDFF"
    PRIMARY_LIGHT = "#9BE7FF"
    SURFACE = "#2C2C2C"
    SURFACE_VARIANT = "#383838"
    TEXT_PRIMARY = "#FFFFFF"
    TEXT_SECONDARY = "#CCCCCC"
    DIVIDER = "#3A3A3A"


# ==================== 间距系统 ====================
class Spacing:
    SM = 12
    MD = 16


# ==================== 圆角系统 ====================
class BorderRadius:
    MEDIUM = 8


# ==================== 动画系统 ====================
class AnimationDuration:
    MEDIUM = 200
    FAST = 100


class AnimationCurve:
    FAST_OUT_SLOW_IN = "cubic-bezier(0.4, 0.0, 0.2, 1)"
    SHARP = "cubic-bezier(0.4, 0.0, 0.6, 1)"


class Win11NavigationPane(ft.Column):
    """
    Win11 风格可折叠导航面板

    特性：
    - 展开/收起动画
    - 悬停高亮
    - 选中指示器
    - 分隔线分组
    """

    def __init__(self, app, on_nav_change: Callable[[str], None] = None):
        super().__init__()
        self.app = app
        self.on_nav_change = on_nav_change or self._default_nav_handler
        self._ = {}
        self.load_language()

        # 状态
        self.is_expanded = True
        self.selected_index = 0
        self.width_expanded = 240
        self.width_collapsed = 64
        self.current_width = self.width_expanded
        self.animation_duration = 200

        # 导航项配置
        self.nav_items = [
            {
                "name": "home",
                "icon": ft.Icons.HOME_ROUNDED,
                "icon_filled": ft.Icons.HOME,
                "label": self._["home"],
                "index": 0
            },
            {
                "name": "recordings",
                "icon": ft.Icons.DASHBOARD_OUTLINED,
                "icon_filled": ft.Icons.DASHBOARD,
                "label": self._["recordings"],
                "index": 1
            },
            {
                "name": "storage",
                "icon": ft.Icons.DRIVE_DOCUMENT_OUTLINED,
                "icon_filled": ft.Icons.DRIVE_DOCUMENT,
                "label": self._["storage"],
                "index": 2
            },
            {
                "name": "settings",
                "icon": ft.Icons.SETTINGS_OUTLINED,
                "icon_filled": ft.Icons.SETTINGS,
                "label": self._["settings"],
                "index": 3
            },
        ]

        # 底部控制（主题切换等）
        self.show_theme_toggle = True
        self.theme_mode = self.app.page.theme_mode

        self._build()

    def load_language(self):
        self._ = self.app.language_manager.language.get("sidebar", {})

    def _default_nav_handler(self, route: str) -> None:
        self.app.page.go(f"/{route}")

    def _build(self):
        """构建导航组件"""
        self.controls = [
            self._build_header(),
            ft.Divider(height=1, color=self._get_divider_color()),
            self._build_nav_items(),
            ft.Container(expand=True),  # 弹簧
            self._build_footer(),
        ]

        # 初始宽度设置
        self.width = self.width_expanded
        self.expand = 4

    def _get_color(self, light_color: str, dark_color: str) -> str:
        """根据主题获取颜色"""
        return dark_color if self.theme_mode == ft.ThemeMode.DARK else light_color

    def _get_text_color(self) -> str:
        """获取文本颜色"""
        if self.theme_mode == ft.ThemeMode.DARK:
            return Win11DarkColors.TEXT_PRIMARY
        return Win11Colors.TEXT_PRIMARY

    def _get_bg_color(self) -> str:
        """获取背景色"""
        if self.theme_mode == ft.ThemeMode.DARK:
            return Win11DarkColors.SURFACE
        return Win11Colors.SURFACE

    def _get_divider_color(self) -> str:
        """获取分隔线颜色"""
        if self.theme_mode == ft.ThemeMode.DARK:
            return Win11DarkColors.DIVIDER
        return Win11Colors.DIVIDER

    def _get_hover_color(self) -> str:
        """获取悬停颜色"""
        if self.theme_mode == ft.ThemeMode.DARK:
            return Win11DarkColors.SURFACE_VARIANT
        return Win11Colors.SURFACE_VARIANT

    def _get_selected_color(self) -> str:
        """获取选中项颜色"""
        if self.theme_mode == ft.ThemeMode.DARK:
            return Win11DarkColors.PRIMARY_LIGHT
        return Win11Colors.PRIMARY_LIGHT

    def _build_header(self) -> ft.Container:
        """构建头部（Logo 和 折叠按钮）"""
        self.collapse_icon = ft.Icon(
            ft.Icons.CHEVRON_LEFT if self.is_expanded else ft.Icons.CHEVRON_RIGHT,
            size=20,
            color=self._get_text_color()
        )

        self.header = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(
                        ft.Icons.HOME,
                        size=24,
                        color=Win11Colors.PRIMARY
                    ),
                    ft.Container(
                        content=ft.Text(
                            "VoxCap",
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=self._get_text_color()
                        ),
                        padding=ft.padding.only(left=8),
                        expand=True,
                    ),
                    ft.IconButton(
                        content=self.collapse_icon,
                        width=40,
                        height=40,
                        style=ft.ButtonStyle(
                            shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM),
                            bgcolor=self._get_bg_color(),
                        ),
                        on_click=self._toggle_expand,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=0,
            ),
            padding=ft.padding.all(Spacing.MD),
            on_click=lambda e: self._toggle_expand(e),
        )
        return self.header

    def _build_nav_items(self) -> ft.Column:
        """构建导航项列表"""
        nav_items = []

        for item in self.nav_items:
            nav_item = self._create_nav_item(item)
            nav_items.append(nav_item)

        return ft.Column(
            controls=nav_items,
            spacing=2,
            scroll=ft.ScrollMode.ALWAYS,
        )

    def _create_nav_item(self, item: dict) -> ft.Container:
        """创建单个导航项"""
        # 图标容器
        icon_container = ft.Container(
            content=ft.Icon(
                item["icon"] if item["index"] != self.selected_index else item["icon_filled"],
                size=20,
                color=self._get_selected_color() if item["index"] == self.selected_index else self._get_text_color()
            ),
            width=24,
            height=24,
            alignment=ft.alignment.center,
        )

        # 文本容器
        text_container = ft.Container(
            content=ft.Text(
                item["label"],
                size=13,
                color=self._get_selected_color() if item["index"] == self.selected_index else self._get_text_color(),
                weight=ft.FontWeight.W_500 if item["index"] == self.selected_index else None,
            ),
            alignment=ft.alignment.center,
            opacity=1 if self.is_expanded else 0,
        )

        # 悬停背景
        hover_bg = ft.Container(
            content=ft.Container(
                padding=ft.padding.symmetric(horizontal=8, vertical=4),
                border_radius=BorderRadius.MEDIUM,
            ),
            bgcolor=ft.colors.TRANSPARENT,
        )

        # 主容器
        nav_item = ft.Container(
            content=ft.Row(
                controls=[
                    icon_container,
                    text_container,
                ],
                spacing=12,
                alignment=ft.MainAxisAlignment.START,
            ),
            padding=ft.padding.symmetric(horizontal=12, vertical=8),
            border_radius=BorderRadius.MEDIUM,
            bgcolor=self._get_selected_color() if item["index"] == self.selected_index else ft.colors.TRANSPARENT,
            on_click=lambda e: self._on_nav_click(e, item),
            on_hover=lambda e: self._on_hover(e, e.control, item, True),
            on_leave=lambda e: self._on_hover(e, e.control, item, False),
            animate=ft.Animation(
                scale=0.95,
                offset=ft.Offset(0, 0),
                duration=100,
                curve=AnimationCurve.SHARP,
            ) if self.is_expanded else None,
            width=self.current_width,
        )

        return nav_item

    def _build_footer(self) -> ft.Column:
        """构建底部控制（主题切换等）"""
        controls = []

        # 主题切换按钮
        if self.show_theme_toggle:
            self.theme_icon = ft.Icon(
                ft.Icons.MODE_NIGHT if self.theme_mode == ft.ThemeMode.LIGHT else ft.Icons.BRIGHTNESS_HIGH,
                size=20,
                color=self._get_text_color()
            )

            controls.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            self.theme_icon,
                            ft.Text(
                                self._["dark_theme"] if self.theme_mode == ft.ThemeMode.LIGHT else self._["light_theme"],
                                size=11,
                                color=self._get_text_color(),
                            ),
                        ],
                        spacing=8,
                    ),
                    padding=ft.padding.all(Spacing.SM),
                    on_click=self._toggle_theme,
                    on_hover=lambda e: self._on_hover(e, e.control, True),
                    on_leave=lambda e: self._on_hover(e, e.control, False),
                    border_radius=BorderRadius.MEDIUM,
                    width=self.current_width,
                    alignment=ft.alignment.center,
                )
            )

        # 折叠按钮（底部额外的折叠控制）
        controls.append(
            ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Icon(
                            ft.Icons.CHEVRON_LEFT if self.is_expanded else ft.Icons.CHEVRON_RIGHT,
                            size=16,
                            color=self._get_text_color()
                        ),
                        ft.Text(
                            self._["collapse"] if self.is_expanded else self._["expand"],
                            size=11,
                            color=self._get_text_color(),
                            opacity=1 if self.is_expanded else 0,
                        ),
                    ],
                    spacing=4,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                padding=ft.padding.all(Spacing.SM),
                on_click=lambda e: self._toggle_expand(e),
                on_hover=self._footer_hover,
                on_leave=self._footer_leave,
                border_radius=BorderRadius.MEDIUM,
                width=self.current_width,
                alignment=ft.alignment.center,
            )
        )

    def _footer_hover(self, e):
        """底部折叠按钮悬停"""
        e.control.bgcolor = self._get_hover_color()
        e.control.update()

    def _footer_leave(self, e):
        """底部折叠按钮离开"""
        e.control.bgcolor = ft.colors.TRANSPARENT
        e.control.update()

        return ft.Column(
            controls=controls,
            spacing=8,
            padding=ft.padding.all(Spacing.SM),
        )

    # ==================== 交互方法 ====================

    def _on_nav_click(self, e: ft.ControlEvent, item: dict) -> None:
        """导航项点击"""
        self.selected_index = item["index"]
        self._update_selected_state()
        self.on_nav_change(item["name"])

    def _on_hover(self, e: ft.ControlEvent, container: ft.Container, item: dict, is_hovering: bool) -> None:
        """悬停效果"""
        if is_hovering and item["index"] != self.selected_index:
            container.bgcolor = self._get_hover_color()
        else:
            container.bgcolor = self._get_selected_color() if item["index"] == self.selected_index else ft.colors.TRANSPARENT
        container.update()

    def _toggle_expand(self, e: ft.ControlEvent = None) -> None:
        """切换展开/收起状态"""
        self.is_expanded = not self.is_expanded
        target_width = self.width_expanded if self.is_expanded else self.width_collapsed
        self.current_width = target_width

        # 重建整个导航以更新状态
        self._rebuild()

        # 宽度动画
        self.animate(
            width=target_width,
            duration=AnimationDuration.MEDIUM,
            curve=AnimationCurve.FAST_OUT_SLOW_IN
        )

    def animate_width_change(self, target_width: int) -> None:
        """宽度变化动画"""
        if self.current_width == target_width:
            return

        self.width = target_width
        self.animate(
            width=AnimationDuration.SLIDE,
            duration=AnimationDuration.MEDIUM,
            curve=AnimationCurve.FAST_OUT_SLOW_IN
        )

    def _update_selected_state(self) -> None:
        """更新选中状态 - 重建导航项"""
        # 简化实现：直接重建导航项来更新状态
        self._rebuild()

    def _rebuild(self):
        """重建组件"""
        self.controls.clear()
        self._build()
        self.update()

    def _toggle_theme(self, e: ft.ControlEvent = None) -> None:
        """切换主题（同步版本）"""
        new_theme_dark = self.theme_mode == ft.ThemeMode.LIGHT

        # 切换主题
        if new_theme_dark:
            self.app.page.theme_mode = ft.ThemeMode.DARK
            self.theme_mode = ft.ThemeMode.DARK
            self.theme_icon.name = ft.Icons.BRIGHTNESS_HIGH
        else:
            self.app.page.theme_mode = ft.ThemeMode.LIGHT
            self.theme_mode = ft.ThemeMode.LIGHT
            self.theme_icon.name = ft.Icons.MODE_NIGHT

        # 重建导航以应用新主题颜色
        self._rebuild()

        # 通知其他组件主题已更改
        if hasattr(self.app, 'on_theme_changed'):
            self.app.on_theme_changed(self.app.page.theme_mode)

    @property
    def current_theme_mode(self) -> ft.ThemeMode:
        """获取当前主题模式"""
        return self.app.page.theme_mode

    def _rebuild(self):
        """重建组件"""
        self.controls.clear()
        self._build()
        self.update()
