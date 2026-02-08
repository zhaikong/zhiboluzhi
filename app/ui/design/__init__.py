"""
Win11 设计系统
包含颜色、间距、圆角、阴影、动画等设计令牌
"""

import asyncio
import flet as ft

# 导出设计令牌 - 从单独文件导入避免循环导入
from .design_tokens import (
    Win11Colors, Win11DarkColors, Spacing, BorderRadius,
    Elevation, AnimationDuration, AnimationCurve
)

# 导出组件
from .win11_navigation import Win11NavigationPane
from .win11_card import Win11Card, Win11CollapsibleCard, Win11StepCard, Win11ActionCard
from .win11_button import Win11Button, Win11IconActionButton, Win11CommandBar, Win11FAB
from .win11_status import (
    Win11StatusIndicator,
    Win11ProgressCard,
    Win11InfoCard,
    Win11Tile,
    Win11ListTile
)
from .win11_feedback import (
    Win11Toast,
    Win11Badge,
    Win11Skeleton,
    Win11SkeletonCard,
    Win11Chip,
    Win11Divider
)
from .modern_settings import (
    ModernSettingsSection,
    ModernSettingsRow,
    create_modern_dropdown,
    create_modern_textfield,
    create_modern_switch
)

__all__ = [
    # 设计令牌
    "Win11Colors",
    "Win11DarkColors",
    "Spacing",
    "BorderRadius",
    "Elevation",
    "AnimationDuration",
    "AnimationCurve",
    "Win11Transitions",
    "create_win11_light_theme",
    "create_win11_dark_theme",
    "switch_theme_with_animation",
    # 导航组件
    "Win11NavigationPane",
    # 卡片组件
    "Win11Card",
    "Win11CollapsibleCard",
    "Win11StepCard",
    "Win11ActionCard",
    # 按钮组件
    "Win11Button",
    "Win11IconActionButton",
    "Win11CommandBar",
    "Win11FAB",
    # 状态组件
    "Win11StatusIndicator",
    "Win11ProgressCard",
    "Win11InfoCard",
    "Win11Tile",
    "Win11ListTile",
    # 反馈组件
    "Win11Toast",
    "Win11Badge",
    "Win11Skeleton",
    "Win11SkeletonCard",
    "Win11Chip",
    "Win11Divider",
    # 设置组件
    "ModernSettingsSection",
    "ModernSettingsRow",
    "create_modern_dropdown",
    "create_modern_textfield",
    "create_modern_switch",
]


# ==================== 过渡动画配置 ====================
class Win11Transitions:
    """页面切换动画配置"""

    @staticmethod
    def slide_in_from_left(page: ft.Page) -> None:
        """从左滑入"""
        page.snack_bar.ft.SnackBar.bgcolor = ft.colors.TRANSPARENT
        page.overlay.opacity = 0
        page.content_area.opacity = 0
        page.content_area.translate_x = -50
        page.update()

        def animate():
            page.overlay.opacity = 0.5
            page.content_area.opacity = 1
            page.content_area.translate_x = 0
            page.content_area.animate(
                opacity=200,
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            )
            page.overlay.animate(
                opacity=150,
                duration=AnimationDuration.FADE_IN
            )

        page.run_task(animate)

    @staticmethod
    def slide_in_from_right(page: ft.Page) -> None:
        """从右滑入"""
        page.overlay.opacity = 0
        page.content_area.opacity = 0
        page.content_area.translate_x = 50
        page.update()

        def animate():
            page.overlay.opacity = 0.5
            page.content_area.opacity = 1
            page.content_area.translate_x = 0
            page.content_area.animate(
                opacity=200,
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            )
            page.overlay.animate(
                opacity=150,
                duration=AnimationDuration.FADE_IN
            )

        page.run_task(animate)

    @staticmethod
    def fade_in(page: ft.Page) -> None:
        """淡入效果"""
        page.overlay.opacity = 0
        page.content_area.opacity = 0
        page.update()

        def animate():
            page.overlay.opacity = 0.5
            page.content_area.opacity = 1
            page.content_area.animate(
                opacity=200,
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            )
            page.overlay.animate(
                opacity=150,
                duration=AnimationDuration.FADE_IN
            )

        page.run_task(animate)

    @staticmethod
    def scale_in(page: ft.Page) -> None:
        """缩放淡入效果"""
        page.overlay.opacity = 0
        page.content_area.opacity = 0
        page.content_area.scale = 0.95
        page.update()

        def animate():
            page.overlay.opacity = 0.5
            page.content_area.opacity = 1
            page.content_area.scale = 1
            page.content_area.animate(
                scale=200,
                opacity=200,
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            )
            page.overlay.animate(
                opacity=150,
                duration=AnimationDuration.FADE_IN
            )

        page.run_task(animate)


# ==================== Win11 主题定义 ====================
def create_win11_light_theme() -> ft.Theme:
    """创建 Win11 浅色主题"""
    return ft.Theme(
        color_scheme_seed=Win11Colors.PRIMARY,
        color_scheme=ft.ColorScheme(
            primary=Win11Colors.PRIMARY,
            primary_container=Win11Colors.PRIMARY_LIGHT,
            on_primary_container=Win11Colors.PRIMARY,
            on_primary=Win11Colors.TEXT_ON_PRIMARY,
            secondary=Win11Colors.ACCENT,
            secondary_container=Win11Colors.ACCENT_LIGHT,
            on_secondary_container=Win11Colors.TEXT_ON_PRIMARY,
            error=Win11Colors.ERROR,
            error_container=ft.colors.RED_50,
            background=Win11Colors.BACKGROUND,
            on_background=Win11Colors.TEXT_PRIMARY,
            surface=Win11Colors.SURFACE,
            on_surface=Win11Colors.TEXT_PRIMARY,
            surface_variant=Win11Colors.SURFACE_VARIANT,
            on_surface_variant=Win11Colors.TEXT_PRIMARY,
            outline=Win11Colors.PRIMARY,
            outline_variant=Win11Colors.BORDER,
        ),
        text_theme=ft.TextTheme(
            body_large=ft.TextStyle(
                color=Win11Colors.TEXT_PRIMARY,
                font_size=14,
            ),
            body_medium=ft.TextStyle(
                color=Win11Colors.TEXT_PRIMARY,
                font_size=14,
            ),
            label_large=ft.TextStyle(
                color=Win11Colors.TEXT_PRIMARY,
                font_size=14,
                font_weight=ft.FontWeight.W_500,
            ),
            title_large=ft.TextStyle(
                color=Win11Colors.TEXT_PRIMARY,
                font_size=22,
                font_weight=ft.FontWeight.BOLD,
            ),
            headline_large=ft.TextStyle(
                color=Win11Colors.TEXT_PRIMARY,
                font_size=32,
                font_weight=ft.FontWeight.BOLD,
            ),
        ),
    )


def create_win11_dark_theme() -> ft.Theme:
    """创建 Win11 深色主题"""
    return ft.Theme(
        color_scheme_seed=Win11DarkColors.PRIMARY,
        color_scheme=ft.ColorScheme(
            primary=Win11DarkColors.PRIMARY,
            primary_container=Win11DarkColors.PRIMARY_DARK,
            on_primary_container=Win11DarkColors.TEXT_ON_PRIMARY,
            secondary=Win11DarkColors.ACCENT,
            secondary_container=Win11DarkColors.SURFACE,
            on_secondary_container=Win11DarkColors.TEXT_PRIMARY,
            error=Win11DarkColors.ERROR,
            error_container=ft.colors.RED_900,
            background=Win11DarkColors.BACKGROUND,
            on_background=Win11DarkColors.TEXT_PRIMARY,
            surface=Win11DarkColors.SURFACE,
            on_surface=Win11DarkColors.TEXT_PRIMARY,
            surface_variant=Win11DarkColors.SURFACE_VARIANT,
            on_surface_variant=Win11DarkColors.TEXT_PRIMARY,
            outline=Win11DarkColors.PRIMARY,
            outline_variant=Win11DarkColors.BORDER,
        ),
        text_theme=ft.TextTheme(
            body_large=ft.TextStyle(
                color=Win11DarkColors.TEXT_PRIMARY,
                font_size=14,
            ),
            body_medium=ft.TextStyle(
                color=Win11DarkColors.TEXT_PRIMARY,
                font_size=14,
            ),
            label_large=ft.TextStyle(
                color=Win11DarkColors.TEXT_PRIMARY,
                font_size=14,
                font_weight=ft.FontWeight.W_500,
            ),
            title_large=ft.TextStyle(
                color=Win11DarkColors.TEXT_PRIMARY,
                font_size=22,
                font_weight=ft.FontWeight.BOLD,
            ),
            headline_large=ft.TextStyle(
                color=Win11DarkColors.TEXT_PRIMARY,
                font_size=32,
                font_weight=ft.FontWeight.BOLD,
            ),
        ),
    )


# ==================== 主题切换动画 ====================
async def switch_theme_with_animation(page: ft.Page, to_dark: bool) -> None:
    """带动画的主题切换"""
    overlay = ft.Container(
        bgcolor=ft.colors.BLACK if to_dark else ft.colors.WHITE,
        opacity=0,
        animate=ft.Animation(
            opacity=0.3,
            duration=150,
            curve=AnimationCurve.FAST_OUT_SLOW_IN
        ),
        expand=True,
    )

    page.overlay.append(overlay)
    page.update()

    await asyncio.sleep(150)

    # 切换主题
    if to_dark:
        page.theme = create_win11_dark_theme()
        page.theme_mode = ft.ThemeMode.DARK
    else:
        page.theme = create_win11_light_theme()
        page.theme_mode = ft.ThemeMode.LIGHT

    await asyncio.sleep(150)

    # 淡出遮罩
    overlay.opacity = 0
    overlay.update()

    await asyncio.sleep(300)
    page.overlay.remove(overlay)
    page.update()
