import flet as ft
from .design_tokens import Win11Colors, Spacing, BorderRadius

class ModernSettingsSection(ft.Container):
    """
    现代化设置区块组件
    包含标题和内容，使用卡片式设计，带圆角和阴影
    """
    def __init__(
        self,
        title: str,
        content: ft.Control,
        description: str = None,
        is_dark: bool = False
    ):
        super().__init__()
        
        bg_color = ft.colors.with_opacity(0.03, ft.colors.BLACK) if not is_dark else ft.colors.with_opacity(0.05, ft.colors.WHITE)
        card_bg = ft.colors.WHITE if not is_dark else "#2C2C2C" # Win11DarkColors.SURFACE
        
        self.content = ft.Column(
            controls=[
                # Header
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Text(title, size=16, weight=ft.FontWeight.W_600),
                            ft.Text(description, size=12, color=ft.colors.GREY_500, visible=bool(description)) if description else ft.Container(),
                        ],
                        spacing=2
                    ),
                    padding=ft.padding.only(bottom=10)
                ),
                # Content
                ft.Container(
                    content=content,
                    expand=True,
                )
            ],
            spacing=5
        )
        self.bgcolor = card_bg
        self.padding = 20
        self.border_radius = 12
        self.border = ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)) if not is_dark else ft.border.all(1, ft.colors.with_opacity(0.1, ft.colors.WHITE))
        self.shadow = ft.BoxShadow(
            blur_radius=10,
            color=ft.colors.with_opacity(0.02, ft.colors.BLACK),
            offset=ft.Offset(0, 4)
        )
        self.margin = ft.margin.only(bottom=15)

class ModernSettingsRow(ft.Container):
    """
    现代化设置行组件
    左侧标签，右侧控件，自动对齐
    """
    def __init__(self, label: str, control: ft.Control, description: str = None):
        super().__init__()
        self.padding = ft.padding.symmetric(vertical=8)
        self.content = ft.Row(
            controls=[
                ft.Column(
                    controls=[
                        ft.Text(label, size=14, weight=ft.FontWeight.W_500),
                        ft.Text(description, size=11, color=ft.colors.GREY_500, visible=bool(description)) if description else ft.Container()
                    ],
                    spacing=2,
                    expand=True
                ),
                control
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        )

# 统一控件样式工厂方法
def create_modern_dropdown(options, value, on_change, width=200, data=None):
    dropdown = ft.Dropdown(
        options=options,
        value=value,
        on_change=on_change,
        width=width,
        border_color=ft.colors.TRANSPARENT,
        bgcolor="#F5F7FA",
        border_radius=8,
        text_size=13,
        content_padding=12,
        focused_bgcolor="#EEF2F7"
    )
    if data is not None:
        dropdown.data = data
    return dropdown

def create_modern_textfield(value, on_change=None, width=None, read_only=False, suffix_text=None, password=False, can_reveal_password=False, multiline=False, min_lines=None, max_lines=None, hint_text=None, label=None, data=None):
    textfield = ft.TextField(
        value=value,
        on_change=on_change,
        width=width,
        read_only=read_only,
        border_color=ft.colors.TRANSPARENT,
        bgcolor=ft.colors.with_opacity(0.05, ft.colors.BLACK),
        border_radius=8,
        text_size=13,
        content_padding=12,
        cursor_color=Win11Colors.PRIMARY,
        focused_bgcolor=ft.colors.with_opacity(0.08, ft.colors.BLACK),
        suffix_text=suffix_text,
        password=password,
        can_reveal_password=can_reveal_password,
        selection_color=ft.colors.with_opacity(0.2, Win11Colors.PRIMARY),
        multiline=multiline,
        min_lines=min_lines,
        max_lines=max_lines,
        hint_text=hint_text,
        label=label,
    )
    if data is not None:
        textfield.data = data
    return textfield

def create_modern_switch(value, on_change, data=None):
    switch = ft.Switch(
        value=value,
        on_change=on_change,
        active_color=Win11Colors.PRIMARY,
    )
    if data is not None:
        switch.data = data
    return switch
