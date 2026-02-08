"""
Win11 风格状态指示器组件
支持多种状态显示、动画效果
"""

import flet as ft
from typing import Optional, List


# ==================== 颜色系统 ====================
class Win11Colors:
    PRIMARY = "#0067C0"
    SURFACE = "#F9F9F9"
    TEXT_PRIMARY = "#202124"
    TEXT_SECONDARY = "#5F5F5F"
    TEXT_DISABLED = "#A0A0A0"
    SUCCESS = "#107C10"
    WARNING = "#FFA000"
    ERROR = "#D13438"
    INFO = "#0067C0"
    TEXT_ON_PRIMARY = "#FFFFFF"


class Win11DarkColors:
    PRIMARY = "#60CDFF"
    TEXT_PRIMARY = "#FFFFFF"
    SUCCESS = "#6CCB5F"
    WARNING = "#FFC947"
    ERROR = "#F48771"
    INFO = "#60CDFF"
    TEXT_ON_PRIMARY = "#FFFFFF"


# ==================== 间距系统 ====================
class Spacing:
    SM = 12
    XS = 8
    MD = 16
    XXS = 4


# ==================== 圆角系统 ====================
class BorderRadius:
    MEDIUM = 8
    SMALL = 4


# ==================== 动画系统 ====================
class AnimationDuration:
    MEDIUM = 200
    FAST = 100


class AnimationCurve:
    FAST_OUT_SLOW_IN = "cubic-bezier(0.4, 0.0, 0.2, 1)"


class Win11StatusIndicator(ft.Container):
    """
    Win11 风格状态指示器

    特性：
    - 多种状态显示
    - 圆形或方形
    - 颜色动画过渡
    """

    def __init__(
        self,
        status: str = "pending",  # pending, success, warning, error, info, loading
        size: float = 12,
        shape: str = "circle",  # circle, square
        label: Optional[str] = None,
        show_label: bool = False,
        **kwargs
    ):
        self.status = status
        self.size = size
        self.shape = shape

        # 状态配置
        self._status_config = self._get_status_config()

        # 指示器
        if status == "loading":
            indicator = ft.ProgressRing(
                width=size,
                height=size,
                stroke_width=2,
                color=self._status_config["color"]
            )
        else:
            indicator = ft.Container(
                width=size,
                height=size,
                border_radius=size / 2 if shape == "circle" else BorderRadius.SMALL,
                bgcolor=self._status_config["color"],
                animate=ft.Animation(
                    duration=AnimationDuration.MEDIUM,
                    curve=AnimationCurve.FAST_OUT_SLOW_IN
                )
            )

        # 内容
        if label and show_label:
            content = ft.Row(
                controls=[
                    indicator,
                    ft.Text(label, size=12, color=self._status_config["text_color"]),
                ],
                spacing=Spacing.SM,
            )
            super().__init__(content=content, **kwargs)
        else:
            super().__init__(content=indicator, **kwargs)

    def _get_status_config(self) -> dict:
        """获取状态配置"""
        configs = {
            "pending": {
                "color": Win11Colors.TEXT_DISABLED,
                "text_color": Win11Colors.TEXT_SECONDARY,
            },
            "success": {
                "color": Win11Colors.SUCCESS,
                "text_color": Win11Colors.SUCCESS,
            },
            "warning": {
                "color": Win11Colors.WARNING,
                "text_color": Win11Colors.WARNING,
            },
            "error": {
                "color": Win11Colors.ERROR,
                "text_color": Win11Colors.ERROR,
            },
            "info": {
                "color": Win11Colors.INFO,
                "text_color": Win11Colors.INFO,
            },
            "loading": {
                "color": Win11Colors.PRIMARY,
                "text_color": Win11Colors.PRIMARY,
            },
        }
        return configs.get(self.status, configs["pending"])

    def set_status(self, status: str):
        """更新状态"""
        self.status = status
        self._status_config = self._get_status_config()
        self.update()


class Win11ProgressCard(ft.Card):
    """
    Win11 风格进度卡片

    特性：
    - 线性进度条
    - 百分比显示
    - 状态文本
    """

    def __init__(
        self,
        title: str,
        value: float = 0.0,  # 0.0 - 1.0
        show_percentage: bool = True,
        status_text: Optional[str] = None,
        **kwargs
    ):
        self.progress_bar = ft.ProgressBar(
            value=value,
            width=400,
            bar_height=6,
            color=Win11Colors.PRIMARY,
            bgcolor=Win11Colors.SURFACE_VARIANT,
        )

        self.progress_text = ft.Text(
            f"{value * 100:.0f}%" if show_percentage else "",
            size=12,
            color=Win11Colors.TEXT_SECONDARY,
        )

        self.status_label = ft.Text(
            status_text or "",
            size=11,
            color=Win11Colors.TEXT_SECONDARY,
        )

        content = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(title, size=14, weight=ft.FontWeight.W_600, expand=True),
                    self.progress_text,
                ]),
                ft.Container(height=Spacing.SM),
                self.progress_bar,
                ft.Container(height=Spacing.XS),
                self.status_label,
            ], spacing=0),
            padding=Spacing.MD,
        )

        super().__init__(
            content=content,
            **kwargs
        )

    def set_progress(self, value: float, status_text: Optional[str] = None):
        """更新进度"""
        self.progress_bar.value = value
        self.progress_text.value = f"{value * 100:.0f}%"
        if status_text is not None:
            self.status_label.value = status_text
        self.update()


class Win11InfoCard(ft.Container):
    """
    Win11 风格信息卡片（用于提示、警告、错误等）

    特性：
    - 不同类型的颜色主题
    - 图标
    - 可关闭
    """

    def __init__(
        self,
        message: str,
        info_type: str = "info",  # info, success, warning, error
        title: Optional[str] = None,
        on_close: Optional[callable] = None,
        **kwargs
    ):
        # 类型配置
        type_configs = {
            "info": {
                "icon": ft.Icons.INFO_OUTLINED,
                "bg_color": Win11Colors.INFO + "15",  # 15 = 8% opacity
                "border_color": Win11Colors.INFO,
                "icon_color": Win11Colors.INFO,
            },
            "success": {
                "icon": ft.Icons.CHECK_CIRCLE_OUTLINED,
                "bg_color": Win11Colors.SUCCESS + "15",
                "border_color": Win11Colors.SUCCESS,
                "icon_color": Win11Colors.SUCCESS,
            },
            "warning": {
                "icon": ft.Icons.WARNING_OUTLINED,
                "bg_color": Win11Colors.WARNING + "15",
                "border_color": Win11Colors.WARNING,
                "icon_color": Win11Colors.WARNING,
            },
            "error": {
                "icon": ft.Icons.ERROR_OUTLINED,
                "bg_color": Win11Colors.ERROR + "15",
                "border_color": Win11Colors.ERROR,
                "icon_color": Win11Colors.ERROR,
            },
        }

        config = type_configs.get(info_type, type_configs["info"])

        # 内容
        controls = [
            ft.Icon(config["icon"], size=20, color=config["icon_color"]),
        ]

        # 文本区域
        text_area = ft.Column([
            ft.Text(message, size=12) if not title else None,
            ft.Text(title, size=13, weight=ft.FontWeight.W_500) if title else None,
            ft.Text(message, size=12) if title else None,
        ], spacing=2)

        controls.append(text_area.expand())

        # 关闭按钮
        if on_close:
            controls.append(
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=16,
                    on_click=on_close,
                )
            )

        content = ft.Row(controls, spacing=Spacing.SM)

        super().__init__(
            content=content,
            bgcolor=config["bg_color"],
            border=ft.border.all(1, config["border_color"]),
            border_radius=BorderRadius.MEDIUM,
            padding=ft.padding.all(Spacing.SM),
            **kwargs
        )


class Win11Tile(ft.Container):
    """
    Win11 风格磁贴（类似开始菜单）

    特性：
    - 悬停缩放
    - 点击动画
    - 图标+文本
    """

    def __init__(
        self,
        title: str,
        icon: Optional[str] = None,
        subtitle: Optional[str] = None,
        color: str = Win11Colors.PRIMARY,
        on_click: Optional[callable] = None,
        width: float = 120,
        height: float = 100,
        **kwargs
    ):
        self.tile_color = color

        # 图标
        icon_widget = ft.Icon(
            icon or ft.Icons.FOLDER_OUTLINED,
            size=32,
            color=color,
        ) if icon else None

        # 文本
        title_widget = ft.Text(
            title,
            size=13,
            weight=ft.FontWeight.W_500,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )

        subtitle_widget = ft.Text(
            subtitle or "",
            size=11,
            color=Win11Colors.TEXT_SECONDARY,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        ) if subtitle else None

        # 内容布局
        if icon:
            content = ft.Column([
                ft.Container(content=icon_widget, alignment=ft.alignment.center),
                ft.Container(height=Spacing.XS),
                title_widget,
                subtitle_widget,
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        else:
            content = ft.Column([
                title_widget,
                subtitle_widget,
            ], spacing=2)

        super().__init__(
            content=content,
            width=width,
            height=height,
            bgcolor=color + "15",  # 半透明背景
            border_radius=BorderRadius.MEDIUM,
            alignment=ft.alignment.center,
            padding=ft.padding.all(Spacing.SM),
            on_click=on_click,
            animate=ft.Animation(
                duration=AnimationDuration.FAST,
                curve=AnimationCurve.SHARP
            ),
            **kwargs
        )

        self._setup_hover()

    def _setup_hover(self):
        """设置悬停效果"""
        self.on_hover = self._on_hover
        self.on_leave = self._on_leave

    def _on_hover(self, e):
        """悬停进入"""
        self.bgcolor = self.tile_color + "25"  # 更深的颜色
        self.scale = 1.02
        self.update()

    def _on_hover(self, e):
        """悬停离开"""
        self.bgcolor = self.tile_color + "15"
        self.scale = 1.0
        self.update()


class Win11ListTile(ft.Container):
    """
    Win11 风格列表项（用于设置列表等）

    特性：
    - 标题+副标题
    - 前导图标
    - 尾随操作
    - 悬停效果
    """

    def __init__(
        self,
        title: str,
        subtitle: Optional[str] = None,
        leading: Optional[ft.Control] = None,
        trailing: Optional[ft.Control] = None,
        on_click: Optional[callable] = None,
        **kwargs
    ):
        # 前导控件
        leading_widget = leading or ft.Container(
            content=ft.Icon(ft.Icons.CHEVRON_RIGHT, size=20),
            width=40,
            alignment=ft.alignment.center,
        )

        # 文本区域
        title_widget = ft.Text(
            title,
            size=14,
            weight=ft.FontWeight.W_500,
        )

        subtitle_widget = ft.Text(
            subtitle,
            size=12,
            color=Win11Colors.TEXT_SECONDARY,
        ) if subtitle else None

        text_column = ft.Column([
            title_widget,
            subtitle_widget,
        ], spacing=2) if subtitle else title_widget

        # 尾随控件
        trailing_widget = trailing

        # 内容行
        content = ft.Row(
            controls=[
                leading_widget,
                text_column.expand(),
                trailing_widget,
            ] if trailing_widget else [
                leading_widget,
                text_column.expand(),
            ],
            spacing=Spacing.SM,
        )

        super().__init__(
            content=content,
            padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
            border_radius=BorderRadius.SMALL,
            on_click=on_click,
            **kwargs
        )

        self._setup_hover()

    def _setup_hover(self):
        """设置悬停效果"""
        self.on_hover = self._on_hover
        self.on_leave = self._on_leave

    def _on_hover(self, e):
        """悬停进入"""
        self.bgcolor = Win11Colors.SURFACE_VARIANT
        self.update()

    def _on_hover(self, e):
        """悬停离开"""
        self.bgcolor = ft.colors.TRANSPARENT
        self.update()
