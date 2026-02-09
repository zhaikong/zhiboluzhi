"""
私钥加密存储模块

使用 Fernet 对称加密存储私钥路径和内容。
密码派生使用 PBKDF2-HMAC-SHA256 算法。
"""

import base64
import json
import os
from typing import Any


try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


# 配置文件路径
CONFIG_PATH = os.path.expanduser("~/.voxcap_license_generator.json")

# 加密配置
KDF_ITERATIONS = 100000  # PBKDF2 迭代次数


class KeyStorage:
    """
    私钥加密存储管理器

    功能：
    - 加密存储私钥路径
    - 使用密码保护私钥访问
    - 持久化配置到用户目录
    """

    def __init__(self):
        """初始化存储管理器"""
        if not CRYPTO_AVAILABLE:
            raise RuntimeError("cryptography 库未安装，请运行: pip install cryptography")

        self.config_path = CONFIG_PATH
        self.config = self._load_config()

    def _load_config(self) -> dict[str, Any]:
        """加载配置文件"""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        # 返回默认配置
        return {
            "version": 1,
            "salt": None,
            "encrypted_data": None,
        }

    def _save_config(self) -> None:
        """保存配置文件"""
        os.makedirs(os.path.dirname(self.config_path) or ".", exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def _derive_key(self, password: str, salt: bytes) -> bytes:
        """
        从密码派生加密密钥

        Args:
            password: 用户密码
            salt: 盐值

        Returns:
            32 字节的加密密钥（URL-safe Base64 编码）
        """
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=KDF_ITERATIONS,
        )
        key_bytes = kdf.derive(password.encode("utf-8"))
        return base64.urlsafe_b64encode(key_bytes)

    def _encrypt_data(self, data: str, password: str) -> tuple[bytes, bytes]:
        """
        加密数据

        Args:
            data: 要加密的明文字符串
            password: 加密密码

        Returns:
            (salt, encrypted_data) 盐值和加密后的数据
        """
        # 生成随机盐值
        salt = os.urandom(16)

        # 派生密钥
        key = self._derive_key(password, salt)

        # 加密数据
        fernet = Fernet(key)
        encrypted_data = fernet.encrypt(data.encode("utf-8"))

        return salt, encrypted_data

    def _decrypt_data(self, encrypted_data: bytes, password: str, salt: bytes) -> str | None:
        """
        解密数据

        Args:
            encrypted_data: 加密的数据
            password: 解密密码
            salt: 盐值

        Returns:
            解密后的明文字符串，失败返回 None
        """
        try:
            # 派生密钥
            key = self._derive_key(password, salt)

            # 解密数据
            fernet = Fernet(key)
            decrypted_data = fernet.decrypt(encrypted_data)

            return decrypted_data.decode("utf-8")
        except Exception:
            return None

    def is_initialized(self) -> bool:
        """检查是否已初始化（存储了私钥）"""
        return self.config.get("salt") is not None and self.config.get("encrypted_data") is not None

    def store_private_key(self, pem_path: str, password: str) -> bool:
        """
        存储私钥路径（加密）

        Args:
            pem_path: 私钥 PEM 文件路径
            password: 保护密码

        Returns:
            是否成功
        """
        try:
            # 读取私钥内容
            if not os.path.exists(pem_path):
                raise FileNotFoundError(f"私钥文件不存在: {pem_path}")

            with open(pem_path, "r", encoding="utf-8") as f:
                pem_content = f.read()

            # 加密数据（存储路径+内容）
            data_to_store = json.dumps({
                "path": pem_path,
                "content": pem_content,
            })

            salt, encrypted_data = self._encrypt_data(data_to_store, password)

            # 保存到配置
            self.config["salt"] = base64.b64encode(salt).decode("ascii")
            self.config["encrypted_data"] = base64.b64encode(encrypted_data).decode("ascii")
            self._save_config()

            return True
        except Exception as e:
            raise RuntimeError(f"存储私钥失败: {e}")

    def load_private_key(self, password: str) -> tuple[str, str] | None:
        """
        加载私钥（解密）

        Args:
            password: 保护密码

        Returns:
            (私钥路径, 私钥内容) 或 None（密码错误）
        """
        if not self.is_initialized():
            return None

        try:
            # 从配置读取加密数据
            salt = base64.b64decode(self.config["salt"])
            encrypted_data = base64.b64decode(self.config["encrypted_data"])

            # 解密
            decrypted = self._decrypt_data(encrypted_data, password, salt)
            if decrypted is None:
                return None

            # 解析数据
            data = json.loads(decrypted)
            return data.get("path"), data.get("content")
        except Exception:
            return None

    def verify_password(self, password: str) -> bool:
        """
        验证密码是否正确

        Args:
            password: 要验证的密码

        Returns:
            密码是否正确
        """
        if not self.is_initialized():
            return False

        try:
            salt = base64.b64decode(self.config["salt"])
            encrypted_data = base64.b64decode(self.config["encrypted_data"])
            return self._decrypt_data(encrypted_data, password, salt) is not None
        except Exception:
            return False

    def clear(self) -> None:
        """清除存储的私钥"""
        self.config["salt"] = None
        self.config["encrypted_data"] = None
        self._save_config()

    def change_password(self, old_password: str, new_password: str) -> bool:
        """
        更改密码

        Args:
            old_password: 旧密码
            new_password: 新密码

        Returns:
            是否成功
        """
        if not self.verify_password(old_password):
            return False

        # 加载旧数据
        data = self.load_private_key(old_password)
        if data is None:
            return False

        path, content = data

        # 用新密码重新存储
        try:
            data_to_store = json.dumps({
                "path": path,
                "content": content,
            })

            salt, encrypted_data = self._encrypt_data(data_to_store, new_password)

            self.config["salt"] = base64.b64encode(salt).decode("ascii")
            self.config["encrypted_data"] = base64.b64encode(encrypted_data).decode("ascii")
            self._save_config()

            return True
        except Exception:
            return False
