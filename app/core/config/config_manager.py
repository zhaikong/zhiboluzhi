import asyncio
import json
import os
import shutil
from typing import TypeVar

import aiofiles

from ...utils.logger import logger
from .config_validation import validate_user_config

T = TypeVar("T")


class ConfigManager:
    def __init__(self, run_path, resource_path=None):
        self.config_path = os.path.join(run_path, "config")
        self.resource_path = resource_path or run_path
        self.resource_config_path = os.path.join(self.resource_path, "config")
        self.language_config_path = os.path.join(self.config_path, "language.json")
        self.default_config_path = os.path.join(self.config_path, "default_settings.json")
        self.user_config_path = os.path.join(self.config_path, "user_settings.json")
        self.cookies_config_path = os.path.join(self.config_path, "cookies.json")
        self.about_config_path = os.path.join(self.config_path, "version.json")
        self.recordings_config_path = os.path.join(self.config_path, "recordings.json")
        self.accounts_config_path = os.path.join(self.config_path, "accounts.json")
        self.web_auth_config_path = os.path.join(self.config_path, "web_auth.json")
        self.web_sessions_config_path = os.path.join(self.config_path, "web_sessions.json")
        self.recording_runtime_state_path = os.path.join(self.config_path, "recording_runtime_state.json")

        os.makedirs(os.path.dirname(self.default_config_path), exist_ok=True)
        self.init()

        # 添加配置缓存，防止频繁读取文件
        self._config_cache = {}
        self._config_cache_lock = asyncio.Lock()

    def init(self):
        self.init_default_config()
        self.init_language_config()
        self.init_user_config()
        self.init_cookies_config()
        self.init_accounts_config()
        self.init_recordings_config()
        self.init_about_config()
        self.init_web_auth_config()
        self.init_web_sessions_config()
        self.init_recording_runtime_state_config()

    @staticmethod
    def _init_config(config_path, default_config=None):
        """Initialize a configuration file with default values if it does not exist."""
        if not os.path.exists(config_path):
            if default_config is None:
                default_config = {}
            try:
                with open(config_path, "w", encoding="utf-8") as file:
                    json.dump(default_config, file, ensure_ascii=False, indent=4)
                logger.info(f"Initialized configuration file: {config_path}")
            except Exception as e:
                logger.error(f"Failed to initialize configuration file {config_path}: {e}")

    def _copy_resource_config_if_missing(self, filename: str) -> bool:
        resource_file = os.path.join(self.resource_config_path, filename)
        target_file = os.path.join(self.config_path, filename)
        if os.path.exists(target_file) or not os.path.exists(resource_file):
            return False
        try:
            shutil.copy2(resource_file, target_file)
            logger.info(f"Copied default resource config: {resource_file} -> {target_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to copy resource config {resource_file}: {e}")
            return False

    def init_default_config(self):
        if not self._copy_resource_config_if_missing("default_settings.json"):
            default_config = {}
            self._init_config(self.default_config_path, default_config)

    def init_language_config(self):
        if not self._copy_resource_config_if_missing("language.json"):
            language_config = {"Chinese": "zh_CN", "English": "en"}
            self._init_config(self.language_config_path, language_config)

    def init_user_config(self):
        if os.path.exists(self.user_config_path) and self.load_user_config():
            return
        shutil.copy(self.default_config_path, self.user_config_path)

    def init_cookies_config(self):
        cookies_config = {}
        self._init_config(self.cookies_config_path, cookies_config)

    def init_accounts_config(self):
        cookies_config = {}
        self._init_config(self.accounts_config_path, cookies_config)

    def init_recordings_config(self):
        cookies_config = {}
        self._init_config(self.recordings_config_path, cookies_config)

    def init_about_config(self):
        if not self._copy_resource_config_if_missing("version.json"):
            self._init_config(self.about_config_path, {})

    def init_web_auth_config(self):
        cookies_config = {}
        self._init_config(self.web_auth_config_path, cookies_config)

    def init_web_sessions_config(self):
        sessions_config = {}
        self._init_config(self.web_sessions_config_path, sessions_config)

    def init_recording_runtime_state_config(self):
        runtime_state = {"updated_at": None, "recordings": {}, "storage": {}}
        self._init_config(self.recording_runtime_state_path, runtime_state)

    @staticmethod
    def _load_config(config_path, error_message):
        """Load configuration from a JSON file."""
        try:
            with open(config_path, encoding="utf-8") as file:
                return json.load(file)
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON format in file: {config_path}")
            return {}
        except FileNotFoundError:
            logger.error(f"Configuration file not found: {config_path}")
            return {}
        except Exception as e:
            logger.error(f"{error_message}: {e}")
            return {}

    def load_default_config(self):
        return self._load_config(self.default_config_path, "An error occurred while loading default config")

    def load_user_config(self):
        """加载并验证用户配置"""
        raw_config = self._load_config(self.user_config_path, "An error occurred while loading user config")
        # 使用 Pydantic 验证配置
        return validate_user_config(raw_config)

    def load_recordings_config(self):
        return self._load_config(self.recordings_config_path, "An error occurred while loading recordings config")

    def load_accounts_config(self):
        return self._load_config(self.accounts_config_path, "An error occurred while loading accounts config")

    def load_cookies_config(self):
        return self._load_config(self.cookies_config_path, "An error occurred while loading cookies config")

    def load_about_config(self):
        return self._load_config(self.about_config_path, "An error occurred while loading about config")

    def load_language_config(self):
        return self._load_config(self.language_config_path, "An error occurred while loading language config")

    def load_i18n_config(self, path):
        """Load i18n configuration from a JSON file."""
        return self._load_config(path, "An error occurred while loading i18n config")

    def load_web_auth_config(self):
        return self._load_config(self.web_auth_config_path, "An error occurred while loading web auth config")

    def load_web_sessions_config(self):
        return self._load_config(self.web_sessions_config_path, "An error occurred while loading web sessions config")

    def load_recording_runtime_state_config(self):
        return self._load_config(
            self.recording_runtime_state_path,
            "An error occurred while loading recording runtime state config"
        )

    @staticmethod
    async def _save_config(config_path, config, success_message, error_message):
        """Save configuration to a JSON file using atomic write pattern."""
        import tempfile

        temp_path = None
        try:
            # Create a unique temp file in the same directory so os.replace is atomic.
            target_dir = os.path.dirname(config_path)
            os.makedirs(target_dir, exist_ok=True)
            fd, temp_path = tempfile.mkstemp(
                prefix=os.path.basename(config_path) + ".",
                suffix=".tmp",
                dir=target_dir,
                text=True,
            )
            os.close(fd)
            config_content = json.dumps(config, ensure_ascii=False, indent=4)

            # 写入临时文件
            async with aiofiles.open(temp_path, "w", encoding="utf-8") as file:
                await file.write(config_content)
                await file.flush()  # 确保数据写入磁盘
                # 强制刷到磁盘
                try:
                    await asyncio.to_thread(os.fsync, file.fileno())
                except (OSError, AttributeError):
                    pass  # fsync 可能不支持或失败

            # 原子性重命名（在 Windows 和 Unix 上都是原子的）
            await asyncio.to_thread(os.replace, temp_path, config_path)

            logger.info(success_message)
        except Exception as e:
            logger.error(f"{error_message}: {e}")
            # 清理临时文件（如果存在）
            if temp_path and os.path.exists(temp_path):
                try:
                    await asyncio.to_thread(os.remove, temp_path)
                except Exception:
                    pass

    async def save_recordings_config(self, config):
        await self._save_config(
            self.recordings_config_path,
            config,
            success_message="Recordings configuration saved.",
            error_message="An error occurred while saving recordings config",
        )

    async def save_accounts_config(self, config):
        await self._save_config(
            self.accounts_config_path,
            config,
            success_message="Accounts configuration saved.",
            error_message="An error occurred while saving accounts config",
        )

    async def save_web_auth_config(self, config):
        await self._save_config(
            self.web_auth_config_path,
            config,
            success_message="Web auth configuration saved.",
            error_message="An error occurred while saving web auth config",
        )

    async def save_web_sessions_config(self, config):
        await self._save_config(
            self.web_sessions_config_path,
            config,
            success_message="Web sessions configuration saved.",
            error_message="An error occurred while saving web sessions config",
        )

    async def save_recording_runtime_state_config(self, config):
        await self._save_config(
            self.recording_runtime_state_path,
            config,
            success_message="Recording runtime state configuration saved.",
            error_message="An error occurred while saving recording runtime state config",
        )

    async def save_user_config(self, config):
        await self._save_config(
            self.user_config_path,
            config,
            success_message="User configuration saved.",
            error_message="An error occurred while saving user config",
        )

    async def save_cookies_config(self, config):
        await self._save_config(
            self.cookies_config_path,
            config,
            success_message="Cookies configuration saved.",
            error_message="An error occurred while saving cookies config",
        )

    def get_config_value(self, key: str, default: T = None) -> T:
        user_config = self.load_user_config()
        default_config = self.load_default_config()
        return user_config.get(key, default_config.get(key, default))
