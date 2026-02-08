import flet as ft
from ..themes import PopupColorItem, ThemeManager
from ..design import (
    Win11Colors, Win11DarkColors, Spacing, BorderRadius, AnimationDuration
)

class ControlGroup:
    def __init__(self, icon, label, index, name, selected_icon):
        self.icon = icon
        self.label = label
        self.index = index
        self.name = name
        self.selected_icon = selected_icon


class ModernNavigationItem(ft.Container):
    """现代化的导航项组件"""
    def __init__(self, destination, item_clicked, is_selected=False, app=None):
        super().__init__()
        self.destination = destination
        self.item_clicked = item_clicked
        self.is_selected = is_selected
        self.app = app
        
        # 视觉属性
        self.padding = ft.padding.symmetric(horizontal=12, vertical=10)
        self.border_radius = BorderRadius.MEDIUM
        self.animate = ft.animation.Animation(200, ft.AnimationCurve.EASE_OUT)
        self.on_click = lambda e: item_clicked(e)
        self.on_hover = self._on_hover
        
        self.build()

    def build(self):
        is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK if self.app else False
        
        # 颜色逻辑
        icon_color = Win11Colors.PRIMARY if self.is_selected else (Win11DarkColors.TEXT_SECONDARY if is_dark else Win11Colors.TEXT_SECONDARY)
        text_color = Win11Colors.PRIMARY if self.is_selected else (Win11DarkColors.TEXT_PRIMARY if is_dark else Win11Colors.TEXT_PRIMARY)
        bg_color = ft.colors.with_opacity(0.1, Win11Colors.PRIMARY) if self.is_selected else ft.colors.TRANSPARENT
        
        # 字体加粗逻辑
        font_weight = ft.FontWeight.BOLD if self.is_selected else ft.FontWeight.NORMAL

        self.bgcolor = bg_color
        
        self.content = ft.Row(
            controls=[
                # 选中状态左侧指示条 (可选，这里用背景色区分已足够现代，暂不加指示条)
                ft.Icon(
                    self.destination.selected_icon if self.is_selected else self.destination.icon,
                    size=20,
                    color=icon_color,
                ),
                ft.Text(
                    self.destination.label,
                    size=14,
                    weight=font_weight,
                    color=text_color,
                )
            ],
            spacing=Spacing.MD,
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        )

    def _on_hover(self, e):
        if not self.is_selected:
            is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK
            hover_color = ft.colors.with_opacity(0.05, ft.colors.WHITE if is_dark else ft.colors.BLACK)
            self.bgcolor = hover_color if e.data == "true" else ft.colors.TRANSPARENT
            self.update()


class NavigationColumn(ft.Column):
    def __init__(self, sidebar, page, app):
        super().__init__()
        self.expand = True
        self.spacing = 2 # 更紧凑但也保留间隙
        self.scroll = ft.ScrollMode.HIDDEN # 隐藏滚动条但允许滚动
        self.sidebar = sidebar
        self.selected_index = 0
        self.page = page
        self.app = app
        self.controls = self.get_navigation_items()

    def get_navigation_items(self):
        return [
            ModernNavigationItem(
                destination=destination,
                item_clicked=self.item_clicked,
                is_selected=(destination.index == self.selected_index),
                app=self.app
            ) for destination in self.sidebar.control_groups
        ]

    def item_clicked(self, e):
        # 找到点击的 destination
        clicked_item = e.control
        if isinstance(clicked_item, ModernNavigationItem):
             self.selected_index = clicked_item.destination.index
             self.update_selected_item()
             self.page.go(f"/{clicked_item.destination.name}")

    def update_selected_item(self):
        self.controls = self.get_navigation_items()
        self.update()


class LeftNavigationMenu(ft.Container):
    """侧边栏容器"""
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.sidebar = app.sidebar
        self.page = app.page
        self.rail = None
        
        # 状态管理
        self.theme_manager = ThemeManager(self.app)
        self._ = {}
        self.app.language_manager.add_observer(self) # 观察语言变化
        
        # 样式
        self.width = 240 # 稍微加宽一点以适应现代风格
        is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK
        bg_color = Win11DarkColors.Surface if is_dark else "#F3F3F3" # 侧边栏使用浅灰背景区分
        self.bgcolor = bg_color
        self.padding = ft.padding.only(left=10, right=10, top=20, bottom=20)
        
        self.load()

    def load(self):
        self._ = self.app.language_manager.language.get("sidebar")
        self.rail = NavigationColumn(sidebar=self.sidebar, page=self.page, app=self.app)

        # 底部工具栏
        self.bottom_controls = self._create_bottom_controls()
        
        content_col = ft.Column(
            controls=[
                # 顶部 Logo 区域 (可选)
                ft.Container(
                    content=ft.Row([
                        # ft.Icon(ft.Icons.VIDEO_CAMERA_BACK, color=Win11Colors.PRIMARY),
                        # ft.Text("LangBoCat", weight=ft.FontWeight.BOLD, size=16)
                    ], spacing=10),
                    padding=ft.padding.only(left=12, bottom=20),
                    # visible=False # 根据需要开启
                ),
                self.rail,
                ft.Container(expand=True), # 占位符，推到底部
                ft.Divider(height=1, color=ft.colors.with_opacity(0.1, ft.colors.OUTLINE)),
                self.bottom_controls,
            ],
            spacing=0,
            expand=True
        )

        self.content = content_col

    def _create_bottom_controls(self):
        """底部主题切换与颜色设置"""
        is_dark = self.page.theme_mode == ft.ThemeMode.DARK
        
        theme_icon = ft.Icons.BRIGHTNESS_HIGH_OUTLINED if is_dark else ft.Icons.BRIGHTNESS_2_OUTLINED
        theme_tooltip = self._["toggle_day_theme"] if is_dark else self._["toggle_night_theme"]

        colors_list = [
            ("deeppurple", "Deep purple"), ("purple", "Purple"), ("indigo", "Indigo"),
            ("blue", "Blue"), ("teal", "Teal"), ("deeporange", "Deep orange"),
            ("orange", "Orange"), ("pink", "Pink"), ("brown", "Brown"),
            ("bluegrey", "Blue Grey"), ("green", "Green"), ("cyan", "Cyan"),
            ("lightblue", "Light Blue"), ("", "Default"),
        ]

        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.IconButton(
                        icon=theme_icon,
                        tooltip=theme_tooltip,
                        on_click=self.theme_changed,
                        icon_size=20,
                    ),
                    ft.PopupMenuButton(
                        icon=ft.Icons.COLOR_LENS_OUTLINED,
                        tooltip=self._["colors"],
                        items=[PopupColorItem(color=color, name=name) for color, name in colors_list],
                        icon_size=20,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            padding=ft.padding.only(top=10)
        )

    async def theme_changed(self, _):
        page = self.app.page
        self._ = self.app.language_manager.language.get("sidebar")
        if page.theme_mode == ft.ThemeMode.LIGHT:
            page.theme_mode = ft.ThemeMode.DARK
            self.app.settings.user_config["theme_mode"] = "dark"
        else:
            page.theme_mode = ft.ThemeMode.LIGHT
            self.app.settings.user_config["theme_mode"] = "light"
            
        self.page.run_task(self.app.config_manager.save_user_config, self.app.settings.user_config)
        await self.on_theme_change()
        page.update()
        
        # 刷新侧边栏背景
        is_dark = page.theme_mode == ft.ThemeMode.DARK
        self.bgcolor = Win11DarkColors.Surface if is_dark else "#F3F3F3"
        self.update()

    async def on_theme_change(self):
        """When the theme changes, recreate the content and update the page"""
        # 刷新当前页面
        if self.app.current_page:
             await self.app.current_page.load()
        
        # 刷新侧边栏自身（重新生成图标颜色等）
        self.rail.update_selected_item()
        self.bottom_controls = self._create_bottom_controls()
        self.content.controls[-1] = self.bottom_controls
        self.update()


class NavigationSidebar:
    def __init__(self, app):
        self.app = app
        self.control_groups = []
        self.selected_control_group = None
        self.app.language_manager.add_observer(self)
        self._ = {}
        self.load()

    def load(self):
        self._ = self.app.language_manager.language.get("sidebar")
        self.control_groups = [
            ControlGroup(ft.Icons.HOME_ROUNDED, self._["home"], 0, "home", ft.Icons.HOME_ROUNDED),
            ControlGroup(ft.Icons.DASHBOARD_ROUNDED, self._["recordings"], 1, "recordings", ft.Icons.DASHBOARD_ROUNDED),
            ControlGroup(ft.Icons.SUBTITLES_ROUNDED, self._.get("transcripts", "语音转文字"), 2, "transcripts", ft.Icons.SUBTITLES_ROUNDED),
            ControlGroup(ft.Icons.DOWNLOAD_ROUNDED, self._.get("downloads", "下载管理"), 3, "downloads", ft.Icons.DOWNLOAD_ROUNDED),
            ControlGroup(ft.Icons.SETTINGS_ROUNDED, self._["settings"], 4, "settings", ft.Icons.SETTINGS_ROUNDED),
        ]
        self.selected_control_group = self.control_groups[0]
