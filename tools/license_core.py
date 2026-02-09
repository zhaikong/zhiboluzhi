"""
授权核心模块

提供 Ed25519 密钥对生成、授权签发、激活码生成等功能。
复用 license_tool.py 的核心逻辑。
"""

import base64
import json
import os
import time
import uuid
from typing import Literal


# 应用标识
APP_ID = "voxcap"

# 时长预设（天数）
DURATION_PRESETS = {
    "one_month": 30,
    "three_months": 90,
    "one_year": 365,
    "permanent": 365 * 100,  # 100 年作为永久
}

# 时长显示名称
DURATION_LABELS = {
    "one_month": "一个月",
    "three_months": "三个月",
    "one_year": "一年",
    "permanent": "永久",
}


def canonical_json(payload: dict) -> bytes:
    """
    生成规范化的 JSON

    按键排序，无空格，确保签名一致性。

    Args:
        payload: 要序列化的字典

    Returns:
        UTF-8 编码的字节
    """
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def b64encode(data: bytes) -> str:
    """
    Base64 URL-safe 编码

    Args:
        data: 要编码的字节

    Returns:
        编码后的字符串（无 padding）
    """
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def b64decode(data: str) -> bytes:
    """
    Base64 URL-safe 解码

    Args:
        data: 要解码的字符串

    Returns:
        解码后的字节
    """
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def generate_keypair(output_dir: str) -> tuple[str, str]:
    """
    生成 Ed25519 密钥对

    Args:
        output_dir: 输出目录

    Returns:
        (私钥路径, 公钥路径)

    Raises:
        OSError: 目录创建或文件写入失败
    """
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        NoEncryption,
        PrivateFormat,
        PublicFormat,
    )

    os.makedirs(output_dir, exist_ok=True)

    # 生成密钥对
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    # 保存路径
    private_path = os.path.join(output_dir, "license_private.pem")
    public_path = os.path.join(output_dir, "license_public.pem")

    # 写入私钥
    with open(private_path, "wb") as f:
        f.write(
            private_key.private_bytes(
                encoding=Encoding.PEM,
                format=PrivateFormat.PKCS8,
                encryption_algorithm=NoEncryption(),
            )
        )

    # 写入公钥
    with open(public_path, "wb") as f:
        f.write(
            public_key.public_bytes(
                encoding=Encoding.PEM,
                format=PublicFormat.SubjectPublicKeyInfo,
            )
        )

    return private_path, public_path


def load_private_key(private_key_path: str):
    """
    加载私钥

    Args:
        private_key_path: 私钥 PEM 文件路径

    Returns:
        Ed25519 私钥对象

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 文件格式错误
    """
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    with open(private_key_path, "rb") as f:
        return load_pem_private_key(f.read(), password=None)


def load_private_key_from_content(pem_content: str):
    """
    从内容加载私钥

    Args:
        pem_content: 私钥 PEM 内容

    Returns:
        Ed25519 私钥对象

    Raises:
        ValueError: 内容格式错误
    """
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    return load_pem_private_key(pem_content.encode("utf-8"), password=None)


def issue_license(
    private_key_path: str | None,
    private_key_content: str | None,
    device_code: str,
    days: int,
    app_id: str = APP_ID,
    license_id: str | None = None,
) -> dict:
    """
    签发授权

    Args:
        private_key_path: 私钥文件路径（与 private_key_content 二选一）
        private_key_content: 私钥内容（与 private_key_path 二选一）
        device_code: 设备码
        days: 有效天数
        app_id: 应用标识
        license_id: 授权编号（可选，默认生成 UUID）

    Returns:
        授权数据字典，包含 payload 和 signature

    Raises:
        ValueError: 参数错误
        FileNotFoundError: 私钥文件不存在
    """
    # 加载私钥
    if private_key_content:
        private_key = load_private_key_from_content(private_key_content)
    elif private_key_path:
        private_key = load_private_key(private_key_path)
    else:
        raise ValueError("必须提供私钥路径或内容")

    # 生成时间戳
    issued_at = int(time.time())
    expires_at = issued_at + days * 24 * 60 * 60
    license_id = license_id or str(uuid.uuid4())

    # 构建 payload
    payload = {
        "app_id": app_id,
        "license_id": license_id,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "device": device_code,
        "features": ["recording"],
    }

    # 签名
    signature = private_key.sign(canonical_json(payload))

    return {
        "payload": payload,
        "signature": b64encode(signature),
    }


def to_activation_code(license_data: dict) -> str:
    """
    将授权数据转换为激活码

    激活码是 Base64 编码的 JSON 字符串。

    Args:
        license_data: 授权数据字典

    Returns:
        激活码字符串
    """
    license_json = json.dumps(license_data, ensure_ascii=False, separators=(",", ":"))
    return b64encode(license_json.encode("utf-8"))


def parse_activation_code(activation_code: str) -> dict | None:
    """
    解析激活码

    Args:
        activation_code: 激活码字符串

    Returns:
        授权数据字典，失败返回 None
    """
    try:
        license_json = b64decode(activation_code).decode("utf-8")
        return json.loads(license_json)
    except Exception:
        return None


def get_duration_preset_days(preset: Literal["one_month", "three_months", "one_year", "permanent"]) -> int:
    """
    获取时长预设对应的天数

    Args:
        preset: 时长预设键

    Returns:
        天数
    """
    return DURATION_PRESETS.get(preset, 365)


def get_duration_label(preset: str) -> str:
    """
    获取时长预设的显示标签

    Args:
        preset: 时长预设键

    Returns:
        显示标签
    """
    return DURATION_LABELS.get(preset, preset)


def format_expiration_date(timestamp: int) -> str:
    """
    格式化过期时间显示

    Args:
        timestamp: Unix 时间戳

    Returns:
        格式化的日期字符串 (YYYY-MM-DD)
    """
    from datetime import datetime

    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime("%Y-%m-%d")


def validate_device_code(device_code: str) -> tuple[bool, str]:
    """
    验证设备码格式

    设备码是 SHA256 哈希值，64 个十六进制字符（大写）。

    Args:
        device_code: 设备码字符串

    Returns:
        (是否有效, 错误消息)
    """
    if not device_code:
        return False, "设备码不能为空"

    # 设备码格式: 64 字符的十六进制哈希值
    # 例如: B24D6D5A6371E2F5618F5F1B710B8761CB84B796331AD02AE28ADDCF52CD8223
    device_code = device_code.strip().upper()

    if len(device_code) != 64:  # SHA256 哈希长度
        return False, "设备码长度错误（应为 64 字符）"

    try:
        int(device_code, 16)
    except ValueError:
        return False, "设备码格式错误（应为十六进制）"

    return True, ""


def validate_private_key_path(private_key_path: str) -> tuple[bool, str]:
    """
    验证私钥文件路径

    Args:
        private_key_path: 私钥文件路径

    Returns:
        (是否有效, 错误消息)
    """
    if not private_key_path:
        return False, "私钥路径不能为空"

    if not os.path.exists(private_key_path):
        return False, f"私钥文件不存在: {private_key_path}"

    if not os.path.isfile(private_key_path):
        return False, "私钥路径不是文件"

    try:
        # 尝试加载私钥验证格式
        load_private_key(private_key_path)
    except Exception as e:
        return False, f"私钥格式错误: {e}"

    return True, ""


def get_license_info(license_data: dict) -> dict:
    """
    获取授权信息摘要

    Args:
        license_data: 授权数据字典

    Returns:
        授权信息摘要字典
    """
    payload = license_data.get("payload", {})

    issued_at = payload.get("issued_at", 0)
    expires_at = payload.get("expires_at", 0)

    # 计算剩余天数
    now = int(time.time())
    remaining_days = max(0, (expires_at - now) // (24 * 60 * 60))

    return {
        "license_id": payload.get("license_id", ""),
        "app_id": payload.get("app_id", ""),
        "device": payload.get("device", ""),
        "issued_date": format_expiration_date(issued_at),
        "expires_date": format_expiration_date(expires_at),
        "remaining_days": remaining_days,
        "is_permanent": remaining_days > 365 * 50,  # 超过 50 年视为永久
    }
