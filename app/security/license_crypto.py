"""
许可证加密模块
用于保护许可证密钥和验证逻辑
"""

import hashlib
import base64
import json
from typing import Dict, Any, Optional
from pathlib import Path
import secrets


class LicenseCrypto:
    """许可证加密处理器"""

    # 混淆密钥（实际部署时应该更复杂）
    OBFUSCATION_KEY = "VoxCap_Secure_2025"

    def __init__(self):
        self._secret_salt = secrets.token_hex(32)

    def encrypt_license_key(self, license_key: str) -> str:
        """加密许可证密钥"""
        # 组合密钥和盐值
        combined = f"{license_key}:{self._secret_salt}"
        hash_obj = hashlib.sha256(combined.encode())
        return base64.b64encode(hash_obj.digest()).decode()

    def verify_license_key(self, license_key: str, expected_hash: str) -> bool:
        """验证许可证密钥"""
        computed_hash = self.encrypt_license_key(license_key)
        # 使用常量时间比较防止时序攻击
        return self._constant_time_compare(computed_hash, expected_hash)

    def _constant_time_compare(self, val1: str, val2: str) -> bool:
        """常量时间字符串比较"""
        if len(val1) != len(val2):
            return False

        result = 0
        for x, y in zip(val1, val2):
            result |= ord(x) ^ ord(y)
        return result == 0

    def create_license_signature(self, license_data: Dict[str, Any]) -> str:
        """创建许可证签名"""
        # 对许可证数据进行排序并序列化
        sorted_data = json.dumps(license_data, sort_keys=True)
        signature = hashlib.sha512(
            (sorted_data + self.OBFUSCATION_KEY).encode()
        ).digest()
        return base64.b64encode(signature).decode()

    def verify_license_signature(
        self,
        license_data: Dict[str, Any],
        signature: str
    ) -> bool:
        """验证许可证签名"""
        expected_signature = self.create_license_signature(license_data)
        return self._constant_time_compare(signature, expected_signature)

    def create_hardware_bound_key(self) -> str:
        """创建硬件绑定密钥"""
        try:
            import platform
            import uuid

            # 获取机器标识
            machine_id = uuid.getnode()
            system_info = platform.platform()

            # 组合硬件信息
            hardware_info = f"{machine_id}:{system_info}"

            # 生成绑定密钥
            hash_obj = hashlib.sha256(hardware_info.encode())
            return base64.b64encode(hash_obj.digest()).decode()
        except Exception:
            # 如果无法获取硬件信息，返回随机密钥
            return secrets.token_hex(32)

    def encrypt_license_file(
        self,
        license_data: Dict[str, Any],
        output_path: Path
    ) -> bool:
        """加密并保存许可证文件"""
        try:
            # 添加签名
            signature = self.create_license_signature(license_data)
            license_data['_signature'] = signature

            # 序列化
            json_data = json.dumps(license_data)

            # 简单加密（实际应该使用更强的加密）
            encrypted = self._xor_encrypt(json_data, self.OBFUSCATION_KEY)

            # 保存
            output_path.write_bytes(encrypted)
            return True
        except Exception:
            return False

    def decrypt_license_file(
        self,
        license_path: Path
    ) -> Optional[Dict[str, Any]]:
        """解密许可证文件"""
        try:
            # 读取
            encrypted_data = license_path.read_bytes()

            # 解密
            json_data = self._xor_decrypt(encrypted_data, self.OBFUSCATION_KEY)
            license_data = json.loads(json_data)

            # 验证签名
            signature = license_data.pop('_signature', None)
            if signature and not self.verify_license_signature(license_data, signature):
                return None

            return license_data
        except Exception:
            return None

    def _xor_encrypt(self, data: str, key: str) -> bytes:
        """XOR 加密"""
        data_bytes = data.encode()
        key_bytes = key.encode()
        encrypted = bytearray(len(data_bytes))

        for i in range(len(data_bytes)):
            encrypted[i] = data_bytes[i] ^ key_bytes[i % len(key_bytes)]

        return bytes(encrypted)

    def _xor_decrypt(self, data: bytes, key: str) -> str:
        """XOR 解密（与加密相同）"""
        return self._xor_encrypt(data.decode('latin1'), key).decode('latin1')


class LicenseValidator:
    """许可证验证器"""

    def __init__(self):
        self.crypto = LicenseCrypto()
        self._cached_validation = None

    def validate_license(
        self,
        license_key: str,
        expected_hash: str
    ) -> bool:
        """验证许可证密钥"""
        return self.crypto.verify_license_key(license_key, expected_hash)

    def validate_license_file(self, license_path: Path) -> bool:
        """验证许可证文件"""
        license_data = self.crypto.decrypt_license_file(license_path)

        if not license_data:
            return False

        # 检查过期时间
        expiry = license_data.get('expiry_date')
        if expiry:
            from datetime import datetime
            try:
                expiry_date = datetime.fromisoformat(expiry)
                if datetime.now() > expiry_date:
                    return False
            except ValueError:
                pass

        return True

    def get_hardware_fingerprint(self) -> str:
        """获取硬件指纹"""
        return self.crypto.create_hardware_bound_key()


# 创建全局实例
_license_validator = None


def get_license_validator() -> LicenseValidator:
    """获取许可证验证器实例"""
    global _license_validator
    if _license_validator is None:
        _license_validator = LicenseValidator()
    return _license_validator


__all__ = [
    'LicenseCrypto',
    'LicenseValidator',
    'get_license_validator'
]
