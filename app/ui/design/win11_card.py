"""
Win11 风格卡片组件
支持 Mica 效果、悬停动画、折叠展开
"""

import flet as ft
from typing import Optional, List, Callable


# ==================== 颜色系统 ====================
class Win11Colors:
    PRIMARY = "#0067C0"
    PRIMARY_LIGHT = "#60CDFF"
    ACCENT = "#0078D4"
    SURFACE = "#F9F9F9"
    TEXT_PRIMARY = "#202124"
    TEXT_SECONDARY = "#5F5F5F"
    TEXT_DISABLED = "#A0A0A0"
    SUCCESS = "#107C10"
    WARNING = "#FFA000"
    ERROR = "#D13438"
    INFO = "#0067C0"
    TEXT_ON_PRIMARY = "#FFFFFF"
    BORDER = "#E0E0E0"


class Win11DarkColors:
    PRIMARY = "#60CDFF"
    PRIMARY_LIGHT = "#9BE7FF"
    SURFACE = "#2C2C2C"
    TEXT_PRIMARY = "#FFFFFF"
    TEXT_SECONDARY = "#CCCCCC"
    TEXT_DISABLED = "#6A6A6A"
    SUCCESS = "#6CCB5F"
    WARNING = "#FFC947"
    ERROR = "#F48771"
    INFO = "#60CDFF"
    TEXT_ON_PRIMARY = "#FFFFFF"
    BORDER = "#404040"


# ==================== 间距系统 ====================
class Spacing:
    SM = 12
    MD = 16
    LG = 20
    XS = 8
    XXS = 4
    Xs = 8  # alias


# ==================== 圆角系统 ====================
class BorderRadius:
    MEDIUM = 8
    SMALL = 4


# ==================== 动画系统 ====================
class AnimationDuration:
    FAST = 100
    MEDIUM = 200


class AnimationCurve:
    FAST_OUT_SLOW_IN = "cubic-bezier(0.4, 0.0, 0.2, 1)"


class Win11Card(ft.Container):
    """
    Win11 风格卡片容器

    特性：
    - Mica 背景效果
    - 悬停阴影动画
    - 圆角边框
    - 可配置内边距
    """

    def __init__(
        self,
        content: ft.Control,
        title: Optional[str] = None,
        icon: Optional[str] = None,
        padding=Spacing.MD,
        border_radius=BorderRadius.MEDIUM,
        elevation: int = 0,
        on_click: Optional[Callable] = None,
        hoverable: bool = True,
        **kwargs
    ):
        # 获取主题
        self._get_theme_colors()

        # 标题区域
        header = None
        if title or icon:
            header_controls = []
            if icon:
                header_controls.append(ft.Icon(icon, size=20, color=self._accent_color))
            if title:
                header_controls.append(ft.Text(
                    title,
                    size=14,
                    weight=ft.FontWeight.W_600,
                    color=self._text_color
                ))
            header = ft.Row(header_controls, spacing=8)

        # 构建内容
        card_content = ft.Column(
            controls=[header, content] if header else [content],
            spacing=Spacing.SM,
        )

        super().__init__(
            content=card_content,
            padding=padding,
            border_radius=border_radius,
            bgcolor=self._surface_color,
            on_click=on_click,
            animate=ft.Animation(
                duration=AnimationDuration.FAST,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            ) if hoverable else None,
            **kwargs
        )

        self.hoverable = hoverable
        self.elevation = elevation
        self._setup_hover_effects()

    def _get_theme_colors(self):
        """从应用获取主题颜色"""
        # 默认颜色，会在构建时更新
        self._surface_color = Win11Colors.SURFACE
        self._text_color = Win11Colors.TEXT_PRIMARY
        self._accent_color = Win11Colors.ACCENT

    def _setup_hover_effects(self):
        """设置悬停效果"""
        if self.hoverable:
            self.on_hover = self._on_hover
            self.on_leave = self._on_leave

        self._original_elevation = self.elevation
        self._is_hovered = False

    def _on_hover(self, e):
        """悬停进入"""
        if not self._is_hovered:
            self._is_hovered = True
            self.elevation = self._original_elevation + 1
            self.update()

    def _on_leave(self, e):
        """悬停离开"""
        if self._is_hovered:
            self._is_hovered = False
            self.elevation = self._original_elevation
            self.update()

    def update_theme(self, theme_mode: ft.ThemeMode):
        """更新主题"""
        if theme_mode == ft.ThemeMode.DARK:
            self.bgcolor = Win11DarkColors.SURFACE
        else:
            self.bgcolor = Win11Colors.SURFACE
        self.update()


class Win11CollapsibleCard(Win11Card):
    """
    Win11 风格可折叠卡片

    特性：
    - 展开/收起动画
    - 箭头图标旋转
    - 内容淡入淡出
    """

    def __init__(
        self,
        content: ft.Control,
        title: str,
        icon: Optional[str] = None,
        initially_expanded: bool = True,
        padding=Spacing.MD,
        **kwargs
    ):
        self.is_expanded = initially_expanded

        # 折叠图标
        self.collapse_icon = ft.Icon(
            ft.Icons.EXPAND_MORE,
            size=20,
            rotate=0 if initially_expanded else -0.5,
            animate_rotation=AnimationDuration.MEDIUM,
            curve=AnimationCurve.FAST_OUT_SLOW_IN
        )

        # 构建标题区域（带点击功能）
        header_controls = []
        if icon:
            header_controls.append(ft.Icon(icon, size=20))
        header_controls.append(
            ft.Text(title, size=14, weight=ft.FontWeight.W_600, expand=True)
        )
        header_controls.append(self.collapse_icon)

        self.header = ft.Container(
            content=ft.Row(header_controls, spacing=8),
            padding=ft.padding.symmetric(horizontal=Spacing.SM, vertical=Spacing.XS),
            on_click=self._toggle_expand,
        )

        # 内容容器（带淡入淡出）
        self.content_container = ft.Container(
            content=content,
            opacity=1 if initially_expanded else 0,
            animate=ft.Animation(
                duration=AnimationDuration.MEDIUM,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            ),
            visible=initially_expanded,
        )

        # 合并内容
        card_content = ft.Column(
            controls=[self.header, self.content_container],
            spacing=0,
        )

        super().__init__(
            content=card_content,
            padding=0,
            **kwargs
        )

        self.hoverable = False  # 禁用卡片悬停，使用头部点击

    def _toggle_expand(self, e):
        """切换展开/收起"""
        self.is_expanded = not self.is_expanded

        # 旋转图标
        self.collapse_icon.rotate = 0 if self.is_expanded else -0.5
        self.collapse_icon.update()

        # 淡入淡出内容
        if self.is_expanded:
            self.content_container.visible = True
            self.content_container.opacity = 1
        else:
            self.content_container.opacity = 0

        self.content_container.update()

        # 等待动画完成后隐藏
        if not self.is_expanded:
            import asyncio
            async def hide_after_animation():
                await asyncio.sleep(AnimationDuration.MEDIUM / 1000)
                if not self.is_expanded:
                    self.content_container.visible = False
                    self.content_container.update()
            # 在实际应用中需要使用合适的异步处理


class Win11StepCard(Win11Card):
    """
    Win11 风格步骤卡片（用于流程展示）

    特性：
    - 步骤编号指示器
    - 状态颜色变化
    - 悬停高亮
    """

    def __init__(
        self,
        step_number: int,
        title: str,
        content: ft.Control,
        status: str = "pending",  # pending, active, completed, error
        **kwargs
    ):
        self.step_number = step_number
        self.status = status

        # 状态配置
        status_config = {
            "pending": {
                "color": Win11Colors.TEXT_DISABLED,
                "icon": ft.Icons.RADIO_BUTTON_UNCHECKED,
                "bg_color": Win11Colors.SURFACE,
            },
            "active": {
                "color": Win11Colors.PRIMARY,
                "icon": ft.Icons.LOOKS_ONE,
                "bg_color": Win11Colors.PRIMARY_LIGHT,
            },
            "completed": {
                "color": Win11Colors.SUCCESS,
                "icon": ft.Icons.CHECK_CIRCLE,
                "bg_color": Win11Colors.SURFACE,
            },
            "error": {
                "color": Win11Colors.ERROR,
                "icon": ft.Icons.ERROR,
                "bg_color": Win11Colors.ERROR + "20",  # 20 = 12% opacity
            },
        }

        config = status_config.get(status, status_config["pending"])

        # 步骤指示器
        step_indicator = ft.Container(
            content=ft.Icon(
                ft.Icons.LOOKS_ONE if step_number == 1 else
                ft.Icons.LOOKS_TWO if step_number == 2 else
                ft.Icons.LOOKS_3 if step_number == 3 else
                ft.Icons.LOOKS_4 if step_number == 4 else
                ft.Icons.LOOKS_5,
                size=20,
                color=config["color"]
            ),
            width=32,
            height=32,
            border_radius=BorderRadius.SMALL,
            bgcolor=config["bg_color"] if status == "active" else None,
            alignment=ft.alignment.center,
        )

        # 标题区域
        header = ft.Row(
            controls=[
                step_indicator,
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, expand=True),
            ],
            spacing=Spacing.SM,
        )

        card_content = ft.Column(
            controls=[header, ft.Divider(height=1), content],
            spacing=Spacing.SM,
        )

        # 根据状态设置边框颜色
        border_color = config["color"] if status == "active" else Win11Colors.BORDER
        border_width = 2 if status == "active" else 1

        super().__init__(
            content=card_content,
            padding=Spacing.MD,
            border=ft.border.all(border_width, border_color),
            **kwargs
        )

    def set_status(self, status: str):
        """更新步骤状态"""
        # 重建卡片以应用新状态
        # 在实际应用中可以优化为只更新必要的部分


class Win11ActionCard(Win11Card):
    """
    Win11 风格操作卡片（带主按钮）

    特性：
    - 大型主按钮
    - 描述文本
    - 状态指示器
    """

    def __init__(
        self,
        title: str,
        description: str,
        button_text: str,
        on_button_click: Callable,
        icon: Optional[str] = None,
        button_icon: Optional[str] = None,
        button_disabled: bool = False,
        **kwargs
    ):
        # 主按钮
        self.action_button = ft.ElevatedButton(
            content=ft.Row(
                controls=[
                    ft.Icon(button_icon) if button_icon else None,
                    ft.Text(button_text),
                ],
                spacing=Spacing.SM,
            ),
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.PRIMARY,
                color=Win11Colors.TEXT_ON_PRIMARY,
                padding=ft.padding.symmetric(horizontal=Spacing.LG, vertical=Spacing.MD),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM),
            ),
            on_click=on_button_click,
            disabled=button_disabled,
        )

        # 内容区域
        card_content = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(icon, size=24, color=Win11Colors.PRIMARY) if icon else None,
                        ft.Text(title, size=16, weight=ft.FontWeight.BOLD, expand=True),
                    ],
                    spacing=Spacing.SM,
                ),
                ft.Container(height=Spacing.XS),
                ft.Text(
                    description,
                    size=12,
                    color=Win11Colors.TEXT_SECONDARY,
                ),
                ft.Container(height=Spacing.MD),
                self.action_button,
            ],
            spacing=0,
        )

        super().__init__(
            content=card_content,
            padding=Spacing.LG,
            **kwargs
        )
