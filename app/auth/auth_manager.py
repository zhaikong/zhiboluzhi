import base64
import hashlib
import os
import secrets
import time
from typing import Optional

from ..utils.logger import logger


class AuthManager:
    DEFAULT_USERNAME = "admin"
    DEFAULT_SESSION_HOURS = 12
    PASSWORD_HASH_ALGO = "pbkdf2_sha256"
    PASSWORD_HASH_ITERATIONS = 600_000

    def __init__(self, app):
        self.app = app
        self.config_manager = app.config_manager
        self.is_authenticated = False
        self.session_token = None
        self.active_sessions = {}
        self.login_tip_override: str | None = None

    async def initialize(self):
        web_auth = self.config_manager.load_web_auth_config()
        created_default_user = False

        if not web_auth.get("users"):
            created_default_user = True
            initial_password = (
                os.getenv("VOXCAP_INITIAL_ADMIN_PASSWORD", "").strip()
                or self._generate_initial_password()
            )
            salt = secrets.token_hex(16)
            hashed_password = self._hash_password(initial_password, salt)

            web_auth["users"] = [{
                "username": self.DEFAULT_USERNAME,
                "password_hash": hashed_password,
                "salt": salt,
                "password_algo": self.PASSWORD_HASH_ALGO,
                "password_iterations": self.PASSWORD_HASH_ITERATIONS,
                "is_admin": True,
                "created_at": int(time.time()),
            }]

            await self.config_manager.save_web_auth_config(web_auth)
            self.login_tip_override = (
                "首次启用 Web 登录，系统已生成初始管理员密码，请查看启动日志中的 Initial web admin credentials。"
            )
            logger.warning(
                "Web login initialized with a generated admin password. "
                "Please update config/web_auth.json before exposing web mode."
            )
            logger.warning(
                f"Initial web admin credentials -> username: {self.DEFAULT_USERNAME}, "
                f"password: {initial_password}"
            )

        await self._load_sessions()
        await self.cleanup_expired_sessions()

        if not created_default_user and not self.login_tip_override:
            self.login_tip_override = None

    @staticmethod
    def _generate_initial_password(length: int = 18) -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
        return "".join(secrets.choice(alphabet) for _ in range(length))

    @staticmethod
    def _hash_password_legacy(password: str, salt: str) -> str:
        return hashlib.sha256((password + salt).encode()).hexdigest()

    def _hash_password(self, password: str, salt: str, iterations: int | None = None) -> str:
        iteration_count = iterations or self.PASSWORD_HASH_ITERATIONS
        try:
            salt_bytes = bytes.fromhex(salt)
        except ValueError:
            salt_bytes = salt.encode("utf-8")
        derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, iteration_count)
        return base64.b64encode(derived).decode("ascii")

    def _verify_password(self, user: dict, password: str) -> bool:
        salt = user.get("salt", "")
        password_hash = user.get("password_hash", "")
        algo = user.get("password_algo", "sha256")

        if algo == self.PASSWORD_HASH_ALGO:
            iterations = int(user.get("password_iterations", self.PASSWORD_HASH_ITERATIONS))
            computed_hash = self._hash_password(password, salt, iterations=iterations)
        else:
            computed_hash = self._hash_password_legacy(password, salt)

        return secrets.compare_digest(computed_hash, password_hash)

    async def _upgrade_legacy_password_if_needed(self, web_auth: dict, user_index: int, password: str) -> None:
        user = web_auth["users"][user_index]
        if user.get("password_algo") == self.PASSWORD_HASH_ALGO:
            return

        new_salt = secrets.token_hex(16)
        web_auth["users"][user_index]["salt"] = new_salt
        web_auth["users"][user_index]["password_hash"] = self._hash_password(password, new_salt)
        web_auth["users"][user_index]["password_algo"] = self.PASSWORD_HASH_ALGO
        web_auth["users"][user_index]["password_iterations"] = self.PASSWORD_HASH_ITERATIONS
        await self.config_manager.save_web_auth_config(web_auth)
        logger.info(f"Upgraded legacy password hash for user: {user.get('username', 'unknown')}")

    @staticmethod
    def _generate_session_token() -> str:
        return secrets.token_urlsafe(32)

    @staticmethod
    def _get_session_duration_seconds() -> int:
        raw_hours = os.getenv("VOXCAP_WEB_SESSION_HOURS", "").strip()
        try:
            hours = int(raw_hours) if raw_hours else AuthManager.DEFAULT_SESSION_HOURS
        except ValueError:
            hours = AuthManager.DEFAULT_SESSION_HOURS
        return max(1, hours) * 3600

    async def _load_sessions(self) -> None:
        sessions_data = self.config_manager.load_web_sessions_config()
        sessions = sessions_data.get("sessions", {})
        if isinstance(sessions, dict):
            self.active_sessions = sessions
        else:
            self.active_sessions = {}

    async def _persist_sessions(self) -> None:
        await self.config_manager.save_web_sessions_config({"sessions": self.active_sessions})

    async def cleanup_expired_sessions(self) -> None:
        now = int(time.time())
        expired_tokens = [
            token
            for token, session in self.active_sessions.items()
            if int(session.get("expires_at", 0)) <= now
        ]
        if not expired_tokens:
            return

        for token in expired_tokens:
            self.active_sessions.pop(token, None)

        await self._persist_sessions()

    async def authenticate(self, username: str, password: str) -> tuple[bool, Optional[str]]:
        await self.cleanup_expired_sessions()

        web_auth = self.config_manager.load_web_auth_config()
        users = web_auth.get("users", [])

        for index, user in enumerate(users):
            if user.get("username") != username:
                continue

            if not self._verify_password(user, password):
                return False, None

            await self._upgrade_legacy_password_if_needed(web_auth, index, password)

            session_token = self._generate_session_token()
            now = int(time.time())
            self.active_sessions[session_token] = {
                "username": username,
                "is_admin": user.get("is_admin", False),
                "created_at": now,
                "expires_at": now + self._get_session_duration_seconds(),
            }
            await self._persist_sessions()
            return True, session_token

        return False, None

    def validate_session(self, session_token: str) -> bool:
        session = self.active_sessions.get(session_token)
        if not session:
            return False

        if int(session.get("expires_at", 0)) <= int(time.time()):
            self.active_sessions.pop(session_token, None)
            return False

        return True

    async def logout(self, session_token: str) -> bool:
        if session_token in self.active_sessions:
            del self.active_sessions[session_token]
            await self._persist_sessions()
            return True
        return False

    async def change_password(self, username: str, old_password: str, new_password: str) -> bool:
        web_auth = self.config_manager.load_web_auth_config()
        users = web_auth.get("users", [])

        for i, user in enumerate(users):
            if user.get("username") != username:
                continue

            if not self._verify_password(user, old_password):
                return False

            new_salt = secrets.token_hex(16)
            web_auth["users"][i]["password_hash"] = self._hash_password(new_password, new_salt)
            web_auth["users"][i]["salt"] = new_salt
            web_auth["users"][i]["password_algo"] = self.PASSWORD_HASH_ALGO
            web_auth["users"][i]["password_iterations"] = self.PASSWORD_HASH_ITERATIONS

            await self.config_manager.save_web_auth_config(web_auth)

            revoked_tokens = [
                token
                for token, session in self.active_sessions.items()
                if session.get("username") == username
            ]
            for token in revoked_tokens:
                self.active_sessions.pop(token, None)
            await self._persist_sessions()
            return True

        return False
