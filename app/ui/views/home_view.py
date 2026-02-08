import os
import flet as ft
from datetime import datetime

from ..base_page import PageBase
from ..design import (
    Win11Colors, Win11DarkColors, Spacing, BorderRadius,
    AnimationDuration, AnimationCurve
)


class HomePage(PageBase):
    def __init__(self, app):
        super().__init__(app)
        self.page_name = "home"
        self.app.language_manager.add_observer(self)
        self.load_language()
        self.init()

    def load_language(self):
        language = self.app.language_manager.language
        for key in ("home_page", "base"):
            self._.update(language.get(key, {}))

    def init(self):
        pass

    async def load(self):
        """加载主页内容 - 现代 Win11 风格"""
        self.content_area.controls.clear()

        # 获取主题颜色
        is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK

        main_content = ft.Column(
            controls=[
                self._create_hero_section(),
                ft.Container(height=Spacing.XL),
                self._create_quick_actions(),
                ft.Container(height=Spacing.XL),
                self._create_stats_dashboard(),
                ft.Container(height=Spacing.XL),
                self._create_recent_activity(),
                ft.Container(height=Spacing.XXL),  # 底部留白
            ],
            spacing=0,
        )

        scroll_container = ft.Column(
            controls=[
                ft.Container(
                    content=main_content,
                    padding=ft.padding.symmetric(horizontal=Spacing.XL, vertical=Spacing.LG),
                    expand=True,
                )
            ],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

        self.content_area.controls.append(scroll_container)
        # 使用 page.update() 而不是 content_area.update() 来确保页面正确渲染
        self.page.update()

    def _create_hero_section(self):
        """现代化 Hero 欢迎卡片 - 增强版"""
        is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK

        # 动态问候语
        current_hour = datetime.now().hour
        greeting = "下午好"
        icon = ft.Icons.WB_SUNNY_ROUNDED
        icon_color = "#FFA000"
        if 5 <= current_hour < 12:
            greeting = "上午好"
            icon = ft.Icons.WB_TWILIGHT_ROUNDED
            icon_color = "#FFC107"
        elif current_hour >= 18 or current_hour < 5:
            greeting = "晚上好"
            icon = ft.Icons.NIGHTLIGHT_ROUNDED
            icon_color = "#607D8B"

        # 渐变背景 - 更丰富的色彩
        gradient = ft.LinearGradient(
            begin=ft.alignment.top_left,
            end=ft.alignment.bottom_right,
            colors=[
                "#005FB8",  # Win11 Blue
                "#00A4EF",  # Lighter Blue
                "#60CDFF",  # Cyan
            ] if is_dark else [
                "#E8F4FD",  # Very light blue
                "#D1E9FF",  # Light blue
                "#F0F9FF",  # Pale blue
            ],
        )

        text_color = ft.colors.WHITE if is_dark else Win11Colors.TEXT_PRIMARY
        subtext_color = ft.colors.WHITE80 if is_dark else Win11Colors.TEXT_SECONDARY

        return ft.Container(
            content=ft.Row(
                controls=[
                    # 左侧内容
                    ft.Column(
                        controls=[
                            # 问候语行 - 带图标动画
                            ft.Row([
                                ft.Container(
                                    content=ft.Icon(icon, size=32, color=icon_color),
                                    width=48,
                                    height=48,
                                    border_radius=24,
                                    bgcolor=ft.colors.with_opacity(0.15, icon_color),
                                    alignment=ft.alignment.center,
                                ),
                                ft.Container(width=Spacing.SM),
                                ft.Text(
                                    f"{greeting}",
                                    size=32,
                                    weight=ft.FontWeight.BOLD,
                                    color=text_color
                                ),
                            ], spacing=0),
                            ft.Container(height=Spacing.SM),
                            ft.Text(
                                "欢迎使用直播监控取证系统",
                                size=18,
                                color=text_color,
                                weight=ft.FontWeight.W_600
                            ),
                            ft.Container(height=Spacing.XS),
                            ft.Text(
                                "专业级音视频流采集与证据固化工具",
                                size=14,
                                color=subtext_color,
                            ),
                            ft.Container(height=Spacing.MD),
                            # 快捷按钮组
                            ft.Row([
                                ft.ElevatedButton(
                                    content=ft.Row([
                                        ft.Icon(ft.Icons.FIBER_MANUAL_RECORD, size=18),
                                        ft.Text("开始录制", size=13),
                                    ], spacing=6),
                                    style=ft.ButtonStyle(
                                        bgcolor=ft.colors.WHITE if is_dark else Win11Colors.PRIMARY,
                                        color=Win11Colors.PRIMARY if is_dark else ft.colors.WHITE,
                                        padding=ft.padding.symmetric(horizontal=20, vertical=12),
                                        shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM),
                                        overlay_color=ft.colors.with_opacity(0.1, ft.colors.BLACK),
                                    ),
                                    on_click=lambda e: self._on_quick_action("record"),
                                ),
                                ft.Container(width=Spacing.SM),
                                ft.OutlinedButton(
                                    content=ft.Row([
                                        ft.Icon(ft.Icons.HELP_OUTLINE, size=18),
                                        ft.Text("帮助", size=13),
                                    ], spacing=6),
                                    style=ft.ButtonStyle(
                                        side=ft.border.BorderSide(1, text_color),
                                        color=text_color,
                                        padding=ft.padding.symmetric(horizontal=20, vertical=12),
                                        shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM),
                                    ),
                                    on_click=lambda e: self._on_quick_action("help"),
                                ),
                            ], spacing=0),
                        ],
                        alignment=ft.MainAxisAlignment.START,
                        expand=True,
                        spacing=0,
                    ),
                    # 右侧装饰 - 动态图标组
                    ft.Container(
                        content=ft.Stack([
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.VIDEO_CAMERA_FRONT_ROUNDED,
                                    size=60,
                                    color=ft.colors.with_opacity(0.15, text_color)
                                ),
                                right=20,
                                top=20,
                            ),
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.LIVE_TV_ROUNDED,
                                    size=40,
                                    color=ft.colors.with_opacity(0.1, text_color)
                                ),
                                right=60,
                                bottom=30,
                            ),
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.SECURITY_ROUNDED,
                                    size=80,
                                    color=ft.colors.with_opacity(0.08, text_color)
                                ),
                                right=0,
                                bottom=0,
                            ),
                        ], width=150, height=120),
                        padding=ft.padding.only(right=Spacing.LG),
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.padding.all(40),
            border_radius=BorderRadius.LARGE,
            gradient=gradient,
            shadow=ft.BoxShadow(
                blur_radius=30,
                spread_radius=0,
                color=ft.colors.with_opacity(0.12, ft.colors.BLACK),
                offset=ft.Offset(0, 8),
            ),
            animate=ft.Animation(
                duration=AnimationDuration.SLOW,
                curve=AnimationCurve.FAST_OUT_SLOW_IN
            )
        )

    def _create_quick_actions(self):
        """现代化快捷操作磁贴 - 增强版"""
        actions = [
            {
                "title": "开始录制",
                "subtitle": "新建监控任务",
                "icon": ft.Icons.FIBER_MANUAL_RECORD_ROUNDED,
                "bg": "#FFEBEE",
                "fg": "#D32F2F",
                "route": "/recordings",
                "action": "add",
                "gradient": ["#FF5252", "#D32F2F"]
            },
            {
                "title": "录制列表",
                "subtitle": "查看历史记录",
                "icon": ft.Icons.VIDEO_LIBRARY_ROUNDED,
                "bg": "#E8F5E9",
                "fg": "#388E3C",
                "route": "/recordings",
                "gradient": ["#66BB6A", "#388E3C"]
            },
            {
                "title": "文件管理",
                "subtitle": "浏览本地文件",
                "icon": ft.Icons.FOLDER_SPECIAL_ROUNDED,
                "bg": "#FFF3E0",
                "fg": "#F57C00",
                "route": "/storage",
                "gradient": ["#FFA726", "#F57C00"]
            },
        ]

        tiles = []
        for action in actions:
            # 图标容器 - 带渐变背景
            icon_container = ft.Container(
                content=ft.Icon(action["icon"], size=28, color=ft.colors.WHITE),
                width=56,
                height=56,
                border_radius=16,
                gradient=ft.LinearGradient(
                    begin=ft.alignment.top_left,
                    end=ft.alignment.bottom_right,
                    colors=action.get("gradient", [action["fg"], action["fg"]])
                ),
                alignment=ft.alignment.center,
                shadow=ft.BoxShadow(
                    blur_radius=8,
                    color=ft.colors.with_opacity(0.2, action["fg"]),
                    offset=ft.Offset(0, 2)
                ),
            )

            tile = ft.Container(
                content=ft.Column([
                    icon_container,
                    ft.Container(expand=True),
                    ft.Text(
                        action["title"],
                        size=15,
                        weight=ft.FontWeight.W_600,
                        color=Win11Colors.TEXT_PRIMARY
                    ),
                    ft.Text(
                        action["subtitle"],
                        size=12,
                        color=Win11Colors.TEXT_SECONDARY
                    ),
                ], spacing=10),
                padding=20,
                bgcolor=Win11Colors.SURFACE,
                border_radius=BorderRadius.LARGE,
                width=210,
                height=170,
                border=ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)),
                shadow=ft.BoxShadow(
                    blur_radius=12,
                    spread_radius=0,
                    color=ft.colors.with_opacity(0.04, ft.colors.BLACK),
                    offset=ft.Offset(0, 4)
                ),
                on_click=self._on_tile_click,
                data=action,
                animate=ft.Animation(
                    duration=AnimationDuration.FAST,
                    curve=AnimationCurve.SHARP
                ),
                on_hover=self._on_tile_hover
            )
            tiles.append(tile)

        return ft.Column([
            ft.Text("常用功能", size=20, weight=ft.FontWeight.BOLD, color=Win11Colors.TEXT_PRIMARY),
            ft.Container(height=Spacing.SM),
            ft.Row(tiles, wrap=True, spacing=16, run_spacing=16),
        ])

    def _on_tile_hover(self, e):
        """磁贴悬停效果 - 增强版"""
        scale = 1.03 if e.data == "true" else 1.0
        elevation = 8 if e.data == "true" else 0
        e.control.scale = scale
        e.control.shadow = ft.BoxShadow(
            blur_radius=16 + elevation,
            spread_radius=0,
            color=ft.colors.with_opacity(0.08 if e.data == "true" else 0.04, ft.colors.BLACK),
            offset=ft.Offset(0, 4 + elevation // 2)
        ) if e.data == "true" else ft.BoxShadow(
            blur_radius=12,
            spread_radius=0,
            color=ft.colors.with_opacity(0.04, ft.colors.BLACK),
            offset=ft.Offset(0, 4)
        )
        e.control.update()

    async def _on_tile_click(self, e):
        tile_data = e.control.data
        self.app.page.go(tile_data["route"])
        if tile_data.get("action") == "add":
            await self.app.recordings.add_recording_on_click(None)

    def _on_quick_action(self, action):
        """快捷操作处理"""
        if action == "record":
            self.app.page.go("/recordings")
        elif action == "help":
            # 显示帮助对话框
            pass

    def _create_stats_dashboard(self):
        """数据仪表盘 - 增强版"""
        # 模拟数据
        total_recs = len(self.app.record_manager.recordings)
        active_recs = len([r for r in self.app.record_manager.recordings if r.is_recording])

        stats = [
            {
                "label": "正在录制",
                "value": str(active_recs),
                "unit": "个任务",
                "color": Win11Colors.SUCCESS,
                "icon": ft.Icons.FIBER_MANUAL_RECORD,
                "bg_color": Win11Colors.SUCCESS_CONTAINER,
            },
            {
                "label": "累计录制",
                "value": str(total_recs),
                "unit": "个视频",
                "color": Win11Colors.PRIMARY,
                "icon": ft.Icons.VIDEO_LIBRARY,
                "bg_color": Win11Colors.PRIMARY_CONTAINER,
            },
            {
                "label": "系统状态",
                "value": "正常",
                "unit": "运行中",
                "color": Win11Colors.INFO,
                "icon": ft.Icons.CHECK_CIRCLE,
                "bg_color": Win11Colors.INFO_CONTAINER,
            },
        ]

        cards = []
        for stat in stats:
            card = ft.Container(
                content=ft.Row([
                    # 左侧图标
                    ft.Container(
                        content=ft.Icon(
                            stat["icon"],
                            size=24,
                            color=stat["color"]
                        ),
                        width=48,
                        height=48,
                        border_radius=12,
                        bgcolor=stat["bg_color"],
                        alignment=ft.alignment.center,
                    ),
                    ft.Container(width=Spacing.MD),
                    # 数据区域
                    ft.Column([
                        ft.Text(
                            stat["label"],
                            size=12,
                            color=Win11Colors.TEXT_SECONDARY
                        ),
                        ft.Text(
                            stat["value"],
                            size=28,
                            weight=ft.FontWeight.BOLD,
                            color=Win11Colors.TEXT_PRIMARY
                        ),
                        ft.Text(
                            stat["unit"],
                            size=11,
                            color=Win11Colors.TEXT_TERTIARY
                        ),
                    ], spacing=2, expand=True),
                ], alignment=ft.MainAxisAlignment.START),
                padding=20,
                bgcolor=Win11Colors.SURFACE,
                border_radius=BorderRadius.MEDIUM,
                border=ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)),
                expand=True,
                shadow=ft.BoxShadow(
                    blur_radius=8,
                    color=ft.colors.with_opacity(0.04, ft.colors.BLACK),
                    offset=ft.Offset(0, 2)
                ),
                animate=ft.Animation(
                    duration=AnimationDuration.FAST,
                    curve=AnimationCurve.SHARP
                ),
                on_hover=lambda e, c=ft.Container: self._on_stat_card_hover(e, c)
            )
            cards.append(card)

        return ft.Column([
            ft.Text("系统概览", size=20, weight=ft.FontWeight.BOLD, color=Win11Colors.TEXT_PRIMARY),
            ft.Container(height=Spacing.SM),
            ft.Row(cards, spacing=16),
        ])

    def _on_stat_card_hover(self, e, container):
        """统计卡片悬停效果"""
        if e.data == "true":
            e.control.border = ft.border.all(1, Win11Colors.PRIMARY)
            e.control.shadow = ft.BoxShadow(
                blur_radius=12,
                color=ft.colors.with_opacity(0.08, Win11Colors.PRIMARY),
                offset=ft.Offset(0, 4)
            )
        else:
            e.control.border = ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK))
            e.control.shadow = ft.BoxShadow(
                blur_radius=8,
                color=ft.colors.with_opacity(0.04, ft.colors.BLACK),
                offset=ft.Offset(0, 2)
            )
        e.control.update()

    def _create_recent_activity(self):
        """最近活动列表 - 增强版"""
        recordings = self.app.record_manager.recordings[:3] if self.app.record_manager.recordings else []

        content = None
        if not recordings:
            # 空状态 - 精美化
            content = ft.Container(
                content=ft.Column([
                    ft.Container(
                        content=ft.Column([
                            ft.Icon(
                                ft.Icons.INBOX_ROUNDED,
                                size=48,
                                color=Win11Colors.TEXT_DISABLED
                            ),
                            ft.Container(height=Spacing.MD),
                            ft.Text(
                                "暂无最近活动",
                                size=16,
                                weight=ft.FontWeight.W_500,
                                color=Win11Colors.TEXT_SECONDARY
                            ),
                            ft.Container(height=Spacing.SM),
                            ft.Text(
                                "创建第一个录制任务开始使用",
                                size=13,
                                color=Win11Colors.TEXT_TERTIARY
                            ),
                        ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                        padding=40,
                        bgcolor=ft.colors.with_opacity(0.02, ft.colors.BLACK),
                        border_radius=BorderRadius.LARGE,
                    ),
                    ft.Container(height=Spacing.MD),
                    ft.ElevatedButton(
                        "创建第一个任务",
                        icon=ft.Icons.ADD,
                        style=ft.ButtonStyle(
                            bgcolor=Win11Colors.PRIMARY,
                            color=ft.colors.WHITE,
                            padding=ft.padding.symmetric(horizontal=24, vertical=14),
                            shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM),
                        ),
                        on_click=self.on_start_recording,
                    ),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                alignment=ft.alignment.center,
                padding=40,
                bgcolor=Win11Colors.SURFACE,
                border_radius=BorderRadius.LARGE,
                border=ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)),
            )
        else:
            items = []
            for rec in recordings:
                is_recording = rec.is_recording
                status_color = Win11Colors.SUCCESS if is_recording else Win11Colors.TEXT_DISABLED
                status_text = "录制中" if is_recording else "已停止"
                status_icon = ft.Icons.FIBER_MANUAL_RECORD if is_recording else ft.Icons.STOP

                items.append(
                    ft.Container(
                        content=ft.Row([
                            # 图标
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.VIDEO_FILE_ROUNDED,
                                    size=22,
                                    color=Win11Colors.PRIMARY
                                ),
                                width=44,
                                height=44,
                                border_radius=BorderRadius.SMALL,
                                bgcolor=ft.colors.with_opacity(0.1, Win11Colors.PRIMARY),
                                alignment=ft.alignment.center,
                            ),
                            ft.Container(width=Spacing.SM),
                            # 内容
                            ft.Column([
                                ft.Text(
                                    rec.streamer_name or "未命名录制",
                                    size=14,
                                    weight=ft.FontWeight.W_500,
                                    color=Win11Colors.TEXT_PRIMARY
                                ),
                                ft.Text(
                                    (rec.url[:35] + "...") if len(rec.url) > 35 else rec.url,
                                    size=11,
                                    color=Win11Colors.TEXT_SECONDARY,
                                ),
                            ], spacing=2, expand=True),
                            # 状态
                            ft.Container(
                                content=ft.Row([
                                    ft.Icon(
                                        status_icon,
                                        size=12,
                                        color=status_color,
                                    ),
                                    ft.Text(
                                        status_text,
                                        size=11,
                                        color=status_color,
                                        weight=ft.FontWeight.W_500
                                    ),
                                ], spacing=4),
                                padding=ft.padding.symmetric(horizontal=10, vertical=6),
                                border=ft.border.all(1, ft.colors.with_opacity(0.3, status_color)),
                                border_radius=BorderRadius.SMALL,
                                bgcolor=ft.colors.with_opacity(0.05, status_color),
                            )
                        ], alignment=ft.MainAxisAlignment.START),
                        padding=16,
                        bgcolor=Win11Colors.SURFACE,
                        border_radius=BorderRadius.MEDIUM,
                        border=ft.border.all(1, ft.colors.with_opacity(0.06, ft.colors.BLACK)),
                        on_hover=self._on_activity_item_hover,
                    )
                )
            content = ft.Column(items, spacing=10)

        return ft.Column([
            ft.Row([
                ft.Text("最近活动", size=20, weight=ft.FontWeight.BOLD, color=Win11Colors.TEXT_PRIMARY),
                ft.Container(expand=True),
                ft.TextButton(
                    "查看全部",
                    icon=ft.Icons.ARROW_FORWARD,
                    on_click=self.on_browse_recordings,
                    style=ft.ButtonStyle(
                        color=Win11Colors.PRIMARY
                    )
                ),
            ]),
            ft.Container(height=Spacing.SM),
            content,
        ])

    def _on_activity_item_hover(self, e):
        """活动项悬停效果"""
        if e.data == "true":
            e.control.bgcolor = Win11Colors.CARD_HOVER
            e.control.border = ft.border.all(1, ft.colors.with_opacity(0.1, Win11Colors.PRIMARY))
        else:
            e.control.bgcolor = Win11Colors.SURFACE
            e.control.border = ft.border.all(1, ft.colors.with_opacity(0.06, ft.colors.BLACK))
        e.control.update()

    async def on_start_recording(self, _):
        self.app.page.go("/recordings")
        await self.app.recordings.add_recording_on_click(None)

    async def on_browse_recordings(self, _):
        self.app.page.go("/recordings")

    async def on_settings_click(self, _):
        self.app.page.go("/settings")
