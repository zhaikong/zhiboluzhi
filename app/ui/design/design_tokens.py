"""
Win11 设计令牌系统
包含颜色、间距、圆角、阴影、动画等设计令牌
"""

import flet as ft
from dataclasses import dataclass
from typing import Optional


# ==================== 颜色系统 ====================
@dataclass
class Win11Colors:
    """Win11 颜色系统"""

    # Light Mode
    PRIMARY = "#0067C0"
    PRIMARY_LIGHT = "#60CDFF"
    PRIMARY_DARK = "#004C8C"

    ACCENT = "#0078D4"
    ACCENT_LIGHT = "#00B7C3"

    # Background
    BACKGROUND = "#FFFFFF"
    SURFACE = "#F9F9F9"
    SURFACE_VARIANT = "#F3F3F3"

    # Text
    TEXT_PRIMARY = "#202124"
    TEXT_SECONDARY = "#5F5F5F"
    TEXT_TERTIARY = "#9E9E9E"
    TEXT_DISABLED = "#A0A0A0"
    TEXT_ON_PRIMARY = "#FFFFFF"

    # Container colors (for badges, chips, etc.)
    PRIMARY_CONTAINER = "#E1F0FF"
    SECONDARY_CONTAINER = "#F3F3F3"
    SUCCESS_CONTAINER = "#E6F4EA"
    WARNING_CONTAINER = "#FFF4E5"
    ERROR_CONTAINER = "#FCE8E6"
    INFO_CONTAINER = "#E1F0FF"

    # Status
    SUCCESS = "#107C10"
    WARNING = "#FFA000"
    ERROR = "#D13438"
    INFO = "#0067C0"

    # Border
    BORDER = "#E0E0E0"
    DIVIDER = "#E8E8E8"

    # Card/Surface
    CARD_BG = "#FFFFFF"
    CARD_HOVER = "#F5F5F5"

    @classmethod
    def get_surface_color(cls, elevation: int = 0) -> str:
        """根据海拔获取表面颜色"""
        colors = ["#FFFFFF", "#FCFCFC", "#F9F9F9", "#F3F3F3", "#EDEDED"]
        return colors[min(elevation, 4)]

    @classmethod
    def get_text_color(cls, on_surface: str = "#FFFFFF") -> str:
        """获取文本颜色"""
        bg_int = int(on_surface.lstrip("#"), 16)
        if bg_int > 0xFFFFFF // 2:
            return cls.TEXT_PRIMARY
        return cls.TEXT_ON_PRIMARY


@dataclass
class Win11DarkColors:
    """Win11 深色模式颜色系统"""

    PRIMARY = "#60CDFF"
    PRIMARY_LIGHT = "#9BE7FF"
    PRIMARY_DARK = "#4CB7FF"

    ACCENT = "#4CC9F0"

    # Background
    BACKGROUND = "#202020"
    SURFACE = "#2C2C2C"
    SURFACE_VARIANT = "#383838"

    # Text
    TEXT_PRIMARY = "#FFFFFF"
    TEXT_SECONDARY = "#CCCCCC"
    TEXT_DISABLED = "#6A6A6A"

    # Status
    SUCCESS = "#6CCB5F"
    WARNING = "#FFC947"
    ERROR = "#F48771"
    INFO = "#60CDFF"

    # Border
    BORDER = "#404040"
    DIVIDER = "#3A3A3A"

    @classmethod
    def get_surface_color(cls, elevation: int = 0) -> str:
        """根据海拔获取表面颜色"""
        colors = ["#2C2C2C", "#333333", "#383838", "#404040", "#4A4A4A"]
        return colors[min(elevation, 4)]


# ==================== 间距系统 ====================
class Spacing:
    """Win11 间距系统（4px 基础）"""
    XXS = 4
    XS = 8
    SM = 12
    MD = 16
    LG = 20
    XL = 24
    XXL = 32

    # 组件内边距
    BUTTON_PADDING = (12, 24)  # (top/bottom, left/right)
    CARD_PADDING = 16
    INPUT_PADDING = (10, 12)
    DIALOG_PADDING = 24


# ==================== 圆角系统 ====================
class BorderRadius:
    """Win11 圆角系统"""
    SMALL = 4      # 小按钮、标签
    MEDIUM = 8     # 卡片、输入框
    LARGE = 12     # 面板、对话框
    XLARGE = 16    # 全屏模态
    FULL = 0       # 特殊情况


# ==================== 阴影系统 ====================
class Elevation:
    """Win11 阴影海拔系统"""
    LEVEL_0 = 0
    LEVEL_1 = 4      # 卡片悬停
    LEVEL_2 = 8      # 下拉菜单
    LEVEL_3 = 16     # 对话框
    LEVEL_4 = 24     # 模态遮罩

    @classmethod
    def get_shadow(cls, level: int = 0, theme_mode: str = "light") -> list:
        """获取阴影配置"""
        if theme_mode == "dark":
            return [
                ft.BoxShadow(
                    spread_radius=level,
                    blur_radius=level * 2,
                    color=f"rgba(0, 0, 0, {0.2 + level * 0.05})"
                )
            ]
        else:
            return [
                ft.BoxShadow(
                    spread_radius=level,
                    blur_radius=level * 2,
                    offset=ft.Offset(0, level),
                    color=f"rgba(0, 0, 0, {0.08 + level * 0.02})"
                )
            ]


# ==================== 动画系统 ====================
class AnimationDuration:
    """动画持续时间"""
    FAST = 100      # 快速交互
    MEDIUM = 200    # 标准交互
    SLOW = 300      # 复杂交互
    SLIDE = 250     # 滑动
    FADE_IN = 150   # 淡入
    FADE_OUT = 150  # 淡出


class AnimationCurve:
    """动画缓动曲线"""
    # Flet 内置曲线
    EASE_IN = ft.AnimationCurve.EASE_IN
    EASE_OUT = ft.AnimationCurve.EASE_OUT
    EASE_IN_OUT = ft.AnimationCurve.EASE_IN_OUT

    # 自定义曲线
    FAST_OUT_SLOW_IN = "cubic-bezier(0.4, 0.0, 0.2, 1)"  # Win11 默认
    SHARP = "cubic-bezier(0.4, 0.0, 0.6, 1)"        # 快速
