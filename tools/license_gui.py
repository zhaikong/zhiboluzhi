import base64
import json
import time
import uuid

import flet as ft
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)


APP_ID_DEFAULT = "voxcap"


def _canonical_json(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _issue_license(private_key_path: str, device_code: str, days: int, app_id: str, license_id: str | None) -> dict:
    with open(private_key_path, "rb") as f:
        private_key = load_pem_private_key(f.read(), password=None)

    issued_at = int(time.time())
    expires_at = issued_at + days * 24 * 60 * 60
    license_id = license_id or str(uuid.uuid4())

    payload = {
        "app_id": app_id,
        "license_id": license_id,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "device": device_code,
        "features": ["recording"],
    }

    signature = private_key.sign(_canonical_json(payload))
    return {"payload": payload, "signature": _b64encode(signature)}


def main(page: ft.Page) -> None:
    page.title = "VoxCap 授权码生成器"
    page.window.width = 860
    page.window.height = 720

    license_data: dict | None = None

    key_dir_field = ft.TextField(label="密钥输出目录", read_only=True, expand=True)
    private_key_field = ft.TextField(label="私钥文件 (PEM)", read_only=True, expand=True)
    device_code_field = ft.TextField(label="设备码", expand=True)
    days_field = ft.TextField(label="授权天数", value="365", width=160)
    app_id_field = ft.TextField(label="应用标识", value=APP_ID_DEFAULT, width=200)
    license_id_field = ft.TextField(label="授权编号 (可选)", width=320)

    license_json_field = ft.TextField(label="授权文件内容 (JSON)", multiline=True, min_lines=6, max_lines=8)
    activation_code_field = ft.TextField(label="激活码", multiline=True, min_lines=3, max_lines=4)

    status_text = ft.Text("", color=ft.Colors.RED_600)

    file_picker = ft.FilePicker()
    save_picker = ft.FilePicker()
    folder_picker = ft.FilePicker()
    page.overlay.extend([file_picker, save_picker, folder_picker])

    def show_error(message: str) -> None:
        status_text.value = message
        page.update()

    def show_ok(message: str) -> None:
        status_text.color = ft.Colors.GREEN_600
        status_text.value = message
        page.update()

    def reset_status() -> None:
        status_text.color = ft.Colors.RED_600
        status_text.value = ""

    def pick_private_key(_):
        reset_status()
        file_picker.pick_files(allowed_extensions=["pem"])

    def on_pick_private_key(e: ft.FilePickerResultEvent):
        if not e.files:
            return
        private_key_field.value = e.files[0].path or ""
        page.update()

    file_picker.on_result = on_pick_private_key

    def pick_key_folder(_):
        reset_status()
        folder_picker.get_directory_path()

    def on_pick_key_folder(e: ft.FilePickerResultEvent):
        if not e.path:
            return
        key_dir_field.value = e.path
        page.update()

    folder_picker.on_result = on_pick_key_folder

    def generate_keys(_):
        reset_status()
        output_dir = key_dir_field.value.strip()
        if not output_dir:
            show_error("请选择密钥输出目录")
            return

        try:
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key()

            private_path = f"{output_dir}/license_private.pem"
            public_path = f"{output_dir}/license_public.pem"

            with open(private_path, "wb") as f:
                f.write(
                    private_key.private_bytes(
                        encoding=Encoding.PEM,
                        format=PrivateFormat.PKCS8,
                        encryption_algorithm=NoEncryption(),
                    )
                )

            with open(public_path, "wb") as f:
                f.write(
                    public_key.public_bytes(
                        encoding=Encoding.PEM,
                        format=PublicFormat.SubjectPublicKeyInfo,
                    )
                )

            private_key_field.value = private_path
            show_ok(f"已生成密钥：{private_path}")
            page.update()
        except Exception as exc:
            show_error(f"生成密钥失败：{exc}")

    def generate_license(_):
        nonlocal license_data
        reset_status()

        private_key_path = private_key_field.value.strip()
        device_code = device_code_field.value.strip()
        app_id = app_id_field.value.strip() or APP_ID_DEFAULT
        license_id = license_id_field.value.strip() or None

        if not private_key_path:
            show_error("请选择私钥文件")
            return
        if not device_code:
            show_error("请输入设备码")
            return

        try:
            days = int(days_field.value.strip())
        except ValueError:
            show_error("授权天数必须是数字")
            return

        if days <= 0:
            show_error("授权天数必须大于 0")
            return

        try:
            license_data = _issue_license(private_key_path, device_code, days, app_id, license_id)
        except Exception as exc:
            show_error(f"生成授权失败：{exc}")
            return

        license_json = json.dumps(license_data, ensure_ascii=False, indent=2)
        activation_code = _b64encode(license_json.encode("utf-8"))

        license_json_field.value = license_json
        activation_code_field.value = activation_code
        show_ok("授权生成成功")

    def copy_activation_code(_):
        if not activation_code_field.value:
            show_error("没有可复制的激活码")
            return
        page.set_clipboard(activation_code_field.value)
        show_ok("激活码已复制")

    def save_license_file(_):
        if not license_json_field.value:
            show_error("没有可保存的授权内容")
            return
        save_picker.save_file(file_name="license.lbc")

    def on_save_file(e: ft.FilePickerResultEvent):
        if not e.path:
            return
        try:
            with open(e.path, "w", encoding="utf-8") as f:
                f.write(license_json_field.value)
            show_ok(f"已保存：{e.path}")
        except Exception as exc:
            show_error(f"保存失败：{exc}")

    save_picker.on_result = on_save_file

    page.add(
        ft.Column(
            [
                ft.Text("授权码生成器", size=24, weight=ft.FontWeight.BOLD),
                ft.Row([key_dir_field, ft.ElevatedButton("选择目录", on_click=pick_key_folder)]),
                ft.Row([ft.ElevatedButton("生成密钥对", on_click=generate_keys)]),
                ft.Row([private_key_field, ft.ElevatedButton("选择私钥", on_click=pick_private_key)]),
                ft.Row([device_code_field]),
                ft.Row([days_field, app_id_field, license_id_field]),
                ft.Row(
                    [
                        ft.ElevatedButton("生成", on_click=generate_license),
                        ft.ElevatedButton("复制激活码", on_click=copy_activation_code),
                        ft.ElevatedButton("保存授权文件", on_click=save_license_file),
                    ],
                    spacing=10,
                ),
                status_text,
                license_json_field,
                activation_code_field,
            ],
            spacing=12,
            expand=True,
        )
    )


if __name__ == "__main__":
    ft.app(target=main)
