"""
VoxCap 授权码生成器

Win11 Fluent Design 风格的独立授权码生成工具。
支持预设时长、加密私钥存储、一键复制功能。
"""

import os
import sys

import flet as ft

# 添加项目根目录到路径以导入设计系统
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入核心模块
from tools.key_storage import KeyStorage
from tools.license_core import (
    APP_ID,
    DURATION_PRESETS,
    DURATION_LABELS,
    generate_keypair,
    issue_license,
    to_activation_code,
    validate_device_code,
    validate_private_key_path,
    format_expiration_date,
    get_license_info,
    get_duration_preset_days,
)

# 导入设计系统
from app.ui.design import (
    Win11Colors,
    Spacing,
    BorderRadius,
)

# 设计常量
WINDOW_WIDTH = 640
WINDOW_HEIGHT = 720
WINDOW_TITLE = "VoxCap 授权码生成器"


class LicenseGeneratorApp:
    """授权码生成器应用"""

    def __init__(self, page: ft.Page):
        self.page = page
        self.key_storage = KeyStorage()

        # 状态
        self.private_key_path = None
        self.private_key_content = None
        self.is_key_loaded = False
        self.current_duration = "one_year"
        self.generated_license = None
        self.generated_activation_code = None

        # UI 组件引用
        self.status_text = None
        self.key_status_text = None
        self.device_code_field = None
        self.activation_code_field = None
        self.duration_chips = {}
        self.license_info_text = None

        # 文件选择器
        self.key_file_picker = ft.FilePicker(on_result=self._on_key_file_picked)
        self.folder_picker = ft.FilePicker(on_result=self._on_folder_picked)
        self.save_picker = ft.FilePicker(on_result=self._on_save_license)
        self.page.overlay.extend([self.key_file_picker, self.folder_picker, self.save_picker])

    def build_ui(self):
        """构建用户界面"""
        # 初始化状态文本（在引用前）
        self.status_text = ft.Text("就绪", size=13, color=Win11Colors.TEXT_SECONDARY)

        self.page.title = WINDOW_TITLE
        self.page.window_width = WINDOW_WIDTH
        self.page.window_height = WINDOW_HEIGHT
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.bgcolor = Win11Colors.SURFACE
        self.page.padding = 20
        self.page.spacing = 16

        # 使用 page.add() 添加内容
        self.page.add(
            ft.Column(
                controls=[
                    # 标题
                    ft.Text(WINDOW_TITLE, size=24, weight=ft.FontWeight.BOLD, color=Win11Colors.TEXT_PRIMARY),
                    ft.Text("安全生成和管理授权激活码", size=14, color=Win11Colors.TEXT_SECONDARY),
                    ft.Container(height=20),
                    # 密钥管理区块
                    self._build_key_management_section(),
                    ft.Container(height=15),
                    # 生成授权区块
                    self._build_license_generation_section(),
                    ft.Container(height=15),
                    # 激活码区块
                    self._build_activation_code_section(),
                    ft.Container(height=20),
                    # 状态栏
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.Icons.INFO_OUTLINE, size=16, color=Win11Colors.TEXT_TERTIARY),
                            self.status_text
                        ], spacing=8),
                        padding=ft.padding.symmetric(horizontal=16, vertical=8),
                        bgcolor=Win11Colors.SURFACE_VARIANT,
                        border_radius=BorderRadius.SMALL,
                    ),
                ],
                spacing=0,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            )
        )

        # 初始化时检查私钥状态
        self._check_key_status()

    def _build_key_management_section(self) -> ft.Control:
        """密钥管理区块"""
        # 私钥状态显示
        self.key_status_text = ft.Text(
            "未设置",
            size=13,
            color=Win11Colors.TEXT_DISABLED,
        )

        # 选择私钥按钮
        btn_select_key = ft.ElevatedButton(
            "选择私钥",
            icon=ft.Icons.FILE_OPEN,
            on_click=self._select_private_key,
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.SURFACE_VARIANT,
                color=Win11Colors.TEXT_PRIMARY,
                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=8),
            ),
        )

        # 生成新密钥对按钮
        btn_generate_keys = ft.ElevatedButton(
            "生成新密钥对",
            icon=ft.Icons.ADD,
            on_click=self._generate_new_keypair,
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.PRIMARY,
                color=ft.Colors.WHITE,
                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=8),
            ),
        )

        # 更改密码按钮
        btn_change_password = ft.ElevatedButton(
            "更改密码",
            icon=ft.Icons.LOCK,
            on_click=self._change_password,
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.SURFACE_VARIANT,
                color=Win11Colors.TEXT_PRIMARY,
                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=8),
            ),
        )

        return ft.Container(
            content=ft.Column(
                controls=[
                    # 标题
                    ft.Text("密钥管理", size=16, weight=ft.FontWeight.BOLD),
                    ft.Container(height=8),
                    # 状态行
                    ft.Row(
                        controls=[ft.Text("私钥状态:", size=14), self.key_status_text],
                        spacing=8,
                    ),
                    ft.Container(height=12),
                    # 按钮行
                    ft.Row(
                        controls=[btn_select_key, btn_generate_keys, btn_change_password],
                        spacing=8,
                    ),
                    ft.Container(height=4),
                    ft.Text("首次使用请生成新密钥对，或选择已有私钥文件", size=12, color=Win11Colors.TEXT_SECONDARY),
                ],
                spacing=0,
            ),
            padding=20,
            bgcolor=ft.Colors.WHITE,
            border_radius=12,
            border=ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)),
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.colors.with_opacity(0.02, ft.colors.BLACK),
                offset=ft.Offset(0, 4)
            ),
        )

    def _build_license_generation_section(self) -> ft.Control:
        """生成授权区块"""
        # 设备码输入框
        self.device_code_field = ft.TextField(
            value="",
            hint_text="粘贴设备码（从 VoxCap 设置页面复制）",
            width=400,
            border_color=ft.colors.TRANSPARENT,
            bgcolor=ft.colors.with_opacity(0.05, ft.colors.BLACK),
            border_radius=8,
            text_size=13,
            content_padding=12,
        )

        # 时长选项芯片
        duration_options = ft.Column(
            controls=[
                ft.Text("有效期:", size=14, color=Win11Colors.TEXT_PRIMARY),
                ft.Container(height=8),
                self._create_duration_chips(),
            ],
            spacing=0,
        )

        # 生成按钮
        btn_generate = ft.ElevatedButton(
            content=ft.Row(
                controls=[ft.Icon(ft.Icons.CHECK), ft.Text("生成授权码", size=14)],
                spacing=8,
            ),
            on_click=self._generate_license,
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.PRIMARY,
                color=ft.Colors.WHITE,
                padding=ft.padding.symmetric(horizontal=24, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=8),
            ),
        )

        return ft.Container(
            content=ft.Column(
                controls=[
                    # 标题
                    ft.Text("生成授权", size=16, weight=ft.FontWeight.BOLD),
                    ft.Container(height=8),
                    # 设备码行
                    ft.Row(
                        controls=[ft.Text("设备码:", size=14, width=60), self.device_code_field],
                        spacing=8,
                    ),
                    ft.Container(height=12),
                    # 有效期选项
                    duration_options,
                    ft.Container(height=12),
                    # 生成按钮
                    ft.Row(
                        controls=[btn_generate],
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    ft.Container(height=4),
                    ft.Text("输入设备码并选择有效期，生成专属激活码", size=12, color=Win11Colors.TEXT_SECONDARY),
                ],
                spacing=0,
            ),
            padding=20,
            bgcolor=ft.Colors.WHITE,
            border_radius=12,
            border=ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)),
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.colors.with_opacity(0.02, ft.colors.BLACK),
                offset=ft.Offset(0, 4)
            ),
        )

    def _create_duration_chips(self) -> ft.Control:
        """创建时长选项芯片"""
        chips = ft.Row(
            controls=[],
            spacing=Spacing.SM,
            wrap=False,
        )

        for key in DURATION_PRESETS.keys():
            chip = ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.CHECK, size=14, visible=key == self.current_duration),
                        ft.Text(DURATION_LABELS[key], size=13),
                    ],
                    spacing=4,
                ),
                padding=ft.padding.symmetric(horizontal=16, vertical=10),
                bgcolor=Win11Colors.PRIMARY if key == self.current_duration else Win11Colors.SECONDARY_CONTAINER,
                border_radius=BorderRadius.LARGE,
                on_click=lambda _, k=key: self._on_duration_click(k),
            )
            self.duration_chips[key] = chip
            chips.controls.append(chip)

        return chips

    def _build_activation_code_section(self) -> ft.Control:
        """激活码结果区块"""
        # 激活码显示框
        self.activation_code_field = ft.TextField(
            value="",
            multiline=True,
            min_lines=4,
            max_lines=6,
            read_only=True,
            width=500,
            text_size=11,
            bgcolor=Win11Colors.SURFACE_VARIANT,
            border_color=Win11Colors.BORDER,
            border_radius=8,
        )

        # 授权信息显示
        self.license_info_text = ft.Text(
            "",
            size=12,
            color=Win11Colors.TEXT_SECONDARY,
        )

        # 按钮行
        btn_copy = ft.IconButton(
            icon=ft.Icons.COPY,
            tooltip="复制到剪贴板",
            on_click=self._copy_activation_code,
        )

        btn_save = ft.IconButton(
            icon=ft.Icons.SAVE,
            tooltip="保存到文件",
            on_click=self._save_license_file,
        )

        return ft.Container(
            content=ft.Column(
                controls=[
                    # 标题
                    ft.Text("激活码", size=16, weight=ft.FontWeight.BOLD),
                    ft.Container(height=8),
                    # 激活码显示框
                    ft.Container(
                        content=self.activation_code_field,
                        bgcolor=Win11Colors.SURFACE_VARIANT,
                        padding=8,
                        border_radius=8,
                    ),
                    ft.Container(height=8),
                    # 授权信息
                    self.license_info_text,
                    ft.Container(height=8),
                    # 操作按钮
                    ft.Row(
                        controls=[btn_copy, btn_save],
                        spacing=8,
                    ),
                    ft.Container(height=4),
                    ft.Text("生成的激活码可直接粘贴到 VoxCap 中使用", size=12, color=Win11Colors.TEXT_SECONDARY),
                ],
                spacing=0,
            ),
            padding=20,
            bgcolor=ft.Colors.WHITE,
            border_radius=12,
            border=ft.border.all(1, ft.colors.with_opacity(0.08, ft.colors.BLACK)),
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.colors.with_opacity(0.02, ft.colors.BLACK),
                offset=ft.Offset(0, 4)
            ),
        )

    # ==================== 事件处理 ====================

    def _check_key_status(self):
        """检查私钥状态"""
        if self.key_storage.is_initialized():
            self.key_status_text.value = "已加密存储（需要密码）"
            self.key_status_text.color = Win11Colors.SUCCESS
        else:
            self.key_status_text.value = "未设置"
            self.key_status_text.color = Win11Colors.TEXT_DISABLED
        # 不要在页面构建前调用 update()
        # self.key_status_text.update()

    def _select_private_key(self, e):
        """选择私钥文件"""
        self.key_file_picker.pick_files(allowed_extensions=["pem"])

    def _on_key_file_picked(self, e: ft.FilePickerResultEvent):
        """私钥文件选择回调"""
        if not e.files:
            return

        path = e.files[0].path
        if not path:
            return

        # 验证私钥文件
        self._show_info("正在验证私钥文件...")
        valid, error = validate_private_key_path(path)

        if not valid:
            self._show_error(f"私钥验证失败: {error}")
            return

        # 直接加载私钥（简化版，不要求密码）
        self._load_key_directly(path)

    def _generate_new_keypair(self, e):
        """生成新密钥对"""
        self.folder_picker.get_directory_path()

    def _on_folder_picked(self, e: ft.FilePickerResultEvent):
        """目录选择回调"""
        if not e.path:
            return

        output_dir = e.path

        try:
            # 生成密钥对
            private_path, public_path = generate_keypair(output_dir)
            self._show_success(f"密钥对已生成: {output_dir}")

            # 提示设置密码
            self._prompt_set_password(private_path, None)

        except Exception as ex:
            self._show_error(f"生成密钥对失败: {ex}")

    def _prompt_set_password(self, private_key_path: str, private_key_content: str | None):
        """提示设置密码"""
        # 创建密码输入对话框
        password_field = ft.TextField(
            password=True,
            can_reveal_password=True,
            hint_text="输入保护密码",
            width=300,
        )

        confirm_field = ft.TextField(
            password=True,
            can_reveal_password=True,
            hint_text="确认密码",
            width=300,
        )

        def on_confirm(_):
            password = password_field.value
            confirm = confirm_field.value

            if not password:
                self._show_error("请输入密码")
                return

            if password != confirm:
                self._show_error("两次密码不一致")
                return

            if len(password) < 6:
                self._show_error("密码长度至少 6 位")
                return

            # 存储私钥
            try:
                if private_key_content:
                    # 从内容存储（临时处理）
                    with open(private_key_path, "w") as f:
                        f.write(private_key_content)

                self.key_storage.store_private_key(private_key_path, password)
                self._load_key_from_storage(password)
                dialog.open = False
                self.page.update()

                self._show_success("私钥已安全存储")

            except Exception as ex:
                self._show_error(f"存储私钥失败: {ex}")

        dialog = ft.AlertDialog(
            title=ft.Text("设置保护密码"),
            content=ft.Column(
                controls=[
                    ft.Text("为保护私钥安全，请设置密码:"),
                    ft.Container(height=Spacing.SM),
                    password_field,
                    ft.Container(height=Spacing.XS),
                    confirm_field,
                ],
                tight=True,
                spacing=Spacing.SM,
            ),
            actions=[
                ft.TextButton("取消", on_click=lambda _: self._close_dialog(dialog)),
                ft.ElevatedButton("确认", on_click=on_confirm, bgcolor=Win11Colors.PRIMARY),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        self.page.dialog = dialog
        dialog.open = True
        self.page.update()

    def _change_password(self, e):
        """更改密码"""
        if not self.key_storage.is_initialized():
            self._show_error("未设置私钥，无需更改密码")
            return

        # 旧密码输入
        old_password_field = ft.TextField(
            password=True,
            can_reveal_password=True,
            hint_text="当前密码",
            width=300,
        )

        # 新密码输入
        new_password_field = ft.TextField(
            password=True,
            can_reveal_password=True,
            hint_text="新密码",
            width=300,
        )

        confirm_field = ft.TextField(
            password=True,
            can_reveal_password=True,
            hint_text="确认新密码",
            width=300,
        )

        def on_confirm(_):
            old_password = old_password_field.value
            new_password = new_password_field.value
            confirm = confirm_field.value

            if not old_password or not new_password:
                self._show_error("请输入所有密码")
                return

            if new_password != confirm:
                self._show_error("新密码不一致")
                return

            if len(new_password) < 6:
                self._show_error("密码长度至少 6 位")
                return

            if self.key_storage.change_password(old_password, new_password):
                self._load_key_from_storage(new_password)
                dialog.open = False
                self.page.update()
                self._show_success("密码已更改")
            else:
                self._show_error("当前密码错误")

        dialog = ft.AlertDialog(
            title=ft.Text("更改密码"),
            content=ft.Column(
                controls=[
                    old_password_field,
                    ft.Container(height=Spacing.SM),
                    new_password_field,
                    ft.Container(height=Spacing.XS),
                    confirm_field,
                ],
                tight=True,
                spacing=Spacing.SM,
            ),
            actions=[
                ft.TextButton("取消", on_click=lambda _: self._close_dialog(dialog)),
                ft.ElevatedButton("确认", on_click=on_confirm, bgcolor=Win11Colors.PRIMARY),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        self.page.dialog = dialog
        dialog.open = True
        self.page.update()

    def _on_duration_click(self, preset: str):
        """时长选项点击"""
        self.current_duration = preset

        # 更新芯片样式
        for key, chip in self.duration_chips.items():
            is_selected = key == preset
            chip.bgcolor = Win11Colors.PRIMARY if is_selected else Win11Colors.SECONDARY_CONTAINER
            # 更新选中状态图标
            icon = chip.content.controls[0]
            icon.visible = is_selected
            chip.update()

    def _generate_license(self, e):
        """生成授权"""
        device_code = self.device_code_field.value.strip()

        if not device_code:
            self._show_error("请输入设备码")
            return

        # 验证设备码
        valid, error = validate_device_code(device_code)
        if not valid:
            self._show_error(f"设备码错误: {error}")
            return

        # 检查私钥
        if not self.is_key_loaded:
            # 尝试从存储加载
            if self.key_storage.is_initialized():
                self._show_info("需要输入密码解锁私钥...")
                self._prompt_password_to_unlock()
                return
            else:
                self._show_error("请先生成或选择私钥")
                return

        # 获取天数
        days = get_duration_preset_days(self.current_duration)

        try:
            # 签发授权
            license_data = issue_license(
                private_key_path=None,
                private_key_content=self.private_key_content,
                device_code=device_code,
                days=days,
                app_id=APP_ID,
            )

            # 生成激活码
            activation_code = to_activation_code(license_data)

            self.generated_license = license_data
            self.generated_activation_code = activation_code

            # 更新显示
            self.activation_code_field.value = activation_code
            self.activation_code_field.update()

            # 显示授权信息
            info = get_license_info(license_data)
            info_text = f"授权编号: {info['license_id'][:8]}... | 有效期至: {info['expires_date']}"
            self.license_info_text.value = info_text
            self.license_info_text.update()

            self._show_success("授权码已生成")

        except Exception as ex:
            import traceback
            traceback.print_exc()
            self._show_error(f"生成授权失败: {ex}")

    def _prompt_password_to_unlock(self):
        """提示输入密码解锁私钥"""
        password_field = ft.TextField(
            password=True,
            can_reveal_password=True,
            hint_text="输入保护密码以解锁私钥",
            width=300,
        )

        def on_confirm(_):
            password = password_field.value
            if not password:
                self._show_error("请输入密码")
                return

            result = self._load_key_from_storage(password)
            if result:
                dialog.open = False
                self.page.update()
                self._show_success("私钥已解锁")
                # 重新尝试生成授权
                self._generate_license(None)
            else:
                self._show_error("密码错误")

        dialog = ft.AlertDialog(
            title=ft.Text("解锁私钥"),
            content=ft.Column(
                controls=[
                    ft.Text("请输入密码以解锁私钥:"),
                    ft.Container(height=Spacing.SM),
                    password_field,
                ],
                tight=True,
                spacing=Spacing.SM,
            ),
            actions=[
                ft.TextButton("取消", on_click=lambda _: self._close_dialog(dialog)),
                ft.ElevatedButton("解锁", on_click=on_confirm, bgcolor=Win11Colors.PRIMARY),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        self.page.dialog = dialog
        dialog.open = True
        self.page.update()

    def _copy_activation_code(self, e):
        """复制激活码到剪贴板"""
        if not self.generated_activation_code:
            self._show_error("没有可复制的激活码")
            return

        self.page.set_clipboard(self.generated_activation_code)
        self._show_success("已复制到剪贴板")

    def _save_license_file(self, e):
        """保存激活码到文件"""
        if not self.generated_activation_code:
            self._show_error("没有可保存的激活码")
            return

        self.save_picker.save_file(
            file_name=f"license_{self.generated_license['payload']['license_id'][:8]}.lbc",
            dialog_title="保存激活码",
        )

    def _on_save_license(self, e: ft.FilePickerResultEvent):
        """保存文件回调"""
        if not e.path:
            return

        try:
            with open(e.path, "w", encoding="utf-8") as f:
                f.write(self.generated_activation_code)
            self._show_success(f"已保存: {e.path}")
        except Exception as ex:
            self._show_error(f"保存失败: {ex}")

    def _load_key_from_storage(self, password: str) -> bool:
        """从存储加载私钥"""
        result = self.key_storage.load_private_key(password)
        if result is None:
            return False

        self.private_key_path, self.private_key_content = result
        self.is_key_loaded = True
        self._check_key_status()
        return True

    def _load_key_directly(self, private_key_path: str) -> bool:
        """直接加载私钥（不使用密码保护）"""
        try:
            # 读取私钥文件
            with open(private_key_path, "r") as f:
                self.private_key_content = f.read()

            # 验证私钥格式
            from tools.license_core import load_private_key
            load_private_key(private_key_path)

            self.private_key_path = private_key_path
            self.is_key_loaded = True

            # 更新UI显示
            self.key_status_text.value = f"已加载: {os.path.basename(private_key_path)}"
            self.key_status_text.color = Win11Colors.SUCCESS
            self.key_status_text.update()

            self._show_success(f"私钥已加载: {os.path.basename(private_key_path)}")
            return True

        except Exception as ex:
            import traceback
            traceback.print_exc()
            self._show_error(f"加载私钥失败: {ex}")
            return False

    def _close_dialog(self, dialog: ft.AlertDialog):
        """关闭对话框"""
        dialog.open = False
        self.page.update()

    def _show_error(self, message: str):
        """显示错误消息"""
        self.status_text.value = f"错误: {message}"
        self.status_text.color = Win11Colors.ERROR
        self.status_text.update()

    def _show_success(self, message: str):
        """显示成功消息"""
        self.status_text.value = message
        self.status_text.color = Win11Colors.SUCCESS
        self.status_text.update()

    def _show_info(self, message: str):
        """显示信息消息"""
        self.status_text.value = message
        self.status_text.color = Win11Colors.TEXT_PRIMARY
        self.status_text.update()


def main(page: ft.Page):
    """应用入口"""
    app = LicenseGeneratorApp(page)
    app.build_ui()


if __name__ == "__main__":
    ft.app(target=main, assets_dir="assets")
