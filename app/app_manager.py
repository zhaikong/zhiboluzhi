import os
import re
import sys
import time
import asyncio

import flet as ft

from . import execute_dir, resource_dir
from .core.config.config_manager import ConfigManager
from .core.config.language_manager import LanguageManager
from .core.recording.record_manager import RecordingManager
from .core.recording.recording_runtime import FletRecordingRuntime
from .core.media.intro_manager import IntroManager
from .core.runtime.process_manager import AsyncProcessManager
from .core.update.update_checker import UpdateChecker
from .initialization.installation_manager import InstallationManager
from .licensing.license_manager import LicenseManager
from .ui.components.business.recording_card_manager import RecordingCardManager
from .ui.components.common.show_snackbar import ShowSnackBar
from .ui.navigation.sidebar import LeftNavigationMenu, NavigationSidebar
from .ui.views.about_view import AboutPage
from .ui.views.home_view import HomePage
from .ui.views.recordings_view import RecordingsPage
from .ui.views.settings_view import SettingsPage

# Lazy imports for optional feature pages (dependencies may not be available)
try:
    from .ui.views.transcripts_view import TranscriptsPage
except ImportError:
    TranscriptsPage = None

try:
    from .ui.views.downloads_view import DownloadsPage
except ImportError:
    DownloadsPage = None


from .utils import utils
from .utils.app_paths import get_default_download_dir, get_user_data_dir
from .utils.logger import logger


class _ComingSoonPage:
    """Placeholder page for features not yet available"""

    def __init__(self, app, feature_name: str = ""):
        self.app = app
        self.feature_name = feature_name

    async def load(self):
        import flet as ft
        self.app.content_area.controls = [
            ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(ft.Icons.CONSTRUCTION_ROUNDED, size=64, color=ft.Colors.GREY_400),
                        ft.Text(
                            self.feature_name,
                            size=22, weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text(
                            "即将上线，敬请期待",
                            size=14, color=ft.Colors.GREY_500,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                ),
                expand=True,
                alignment=ft.alignment.center,
            )
        ]
        self.app.content_area.update()


class App:
    def __init__(self, page: ft.Page):
        self.install_progress = None
        self.page = page
        self.run_path = execute_dir
        self.resource_path = resource_dir
        self.assets_dir = os.path.join(self.resource_path, "assets")
        self.process_manager = AsyncProcessManager()
        self.config_manager = ConfigManager(self.run_path, resource_path=self.resource_path)
        self.license_manager = LicenseManager()
        self.disk_recording_enabled = True
        self.is_web_mode = False
        self.auth_manager = None
        self.current_username = None
        self.content_area = ft.Column(
            controls=[],
            expand=True,
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )

        self.settings = SettingsPage(self)
        self.language_manager = LanguageManager(self)
        self.language_code = self.settings.language_code
        self.is_mobile = False
        self.about = AboutPage(self)
        self.recordings = RecordingsPage(self)
        self.home = HomePage(self)

        self.transcripts = TranscriptsPage(self) if TranscriptsPage else _ComingSoonPage(self, "语音转文字")
        self.downloads = DownloadsPage(self) if DownloadsPage else _ComingSoonPage(self, "短视频下载")
        self.pages = self.initialize_pages()
        self.sidebar = NavigationSidebar(self)
        self.left_navigation_menu = LeftNavigationMenu(self)

        self.snack_bar_area = ft.Container()
        self.dialog_area = ft.Container()
        self.complete_page = ft.Row(
            expand=True,
            controls=[
                self.left_navigation_menu,
                ft.VerticalDivider(width=1),
                self.content_area,
                self.dialog_area,
                self.snack_bar_area,
            ]
        )
        self.snack_bar = ShowSnackBar(self)
        self.record_runtime = FletRecordingRuntime(self)
        self.subprocess_start_up_info = utils.get_startup_info()
        self.record_manager = RecordingManager(self)
        self.record_card_manager = RecordingCardManager(self)
        self.current_page = None
        self._loading_page = False
        self.recording_enabled = True
        self.permission_dialog_shown = False
        self.shutdown_in_progress = False
        self._cleanup_lock = asyncio.Lock()
        self.install_manager = InstallationManager(self)
        self.update_checker = UpdateChecker(self)
        self.license_manager.refresh_state()
        self.update_recording_enabled()
        self.ensure_safe_save_path()
        self.page.run_task(self.install_manager.check_env)
        self.page.run_task(self.record_manager.check_free_space)
        self.page.run_task(self._check_for_updates)

    def initialize_pages(self):
        return {
            "settings": self.settings,
            "home": self.home,
            "recordings": self.recordings,

            "about": self.about,
            "transcripts": self.transcripts,
            "downloads": self.downloads,
        }

    async def switch_page(self, page_name):
        if self._loading_page:
            return

        self._loading_page = True

        try:
            await self.clear_content_area()
            if page := self.pages.get(page_name):
                await self.settings.is_changed()
                self.current_page = page
                await page.load()
        finally:
            self._loading_page = False

    async def clear_content_area(self):
        self.content_area.clean()
        self.content_area.update()

    async def cleanup(self):
        async with self._cleanup_lock:
            if self.shutdown_in_progress:
                logger.info("Cleanup already in progress, skipping duplicate request")
                return

            self.shutdown_in_progress = True
            try:
                await self.record_manager.prepare_shutdown()
                await self.process_manager.cleanup()
                await IntroManager.close_shared_browser()
            except ConnectionError:
                logger.warning("Connection lost, process may have terminated")
            except Exception as e:
                logger.error(f"Error during cleanup: {e}")
            finally:
                logger.info("Application cleanup finished")

    def add_ffmpeg_process(self, process):
        self.process_manager.add_process(process)

    async def _check_for_updates(self):
        """Check for updates when the application starts"""
        try:
            if not self.update_checker.update_config["auto_check"]:
                return
                
            last_check_time = self.settings.user_config.get("last_update_check", 0)
            current_time = time.time()
            check_interval = self.update_checker.update_config["check_interval"]
            
            if current_time - last_check_time >= check_interval:
                update_info = await self.update_checker.check_for_updates()
                self.settings.user_config["last_update_check"] = current_time
                await self.config_manager.save_user_config(self.settings.user_config)

                if update_info.get("has_update", False):
                    await self.update_checker.show_update_dialog(update_info)
        except Exception as e:
            logger.error(f"Update check failed: {e}")

    async def start_periodic_tasks(self):
        """Start all periodic tasks"""
        if not self.license_manager.can_record:
            logger.info("Recording disabled by license, skipping periodic tasks")
            return
        await self.record_manager.setup_periodic_live_check(
            int(self.record_manager.loop_time_seconds or 180)
        )

    def update_recording_enabled(self):
        self.recording_enabled = self.disk_recording_enabled and self.license_manager.can_record

    def ensure_can_record(self) -> bool:
        self.license_manager.refresh_state()
        self.update_recording_enabled()
        if self.recording_enabled:
            return True

        license_strings = self.language_manager.language.get("license", {})
        message = self.license_manager.get_block_message(license_strings)
        self.page.run_task(self.snack_bar.show_snack_bar, message)
        return False

    async def show_permission_dialog(self, blocked_path: str):
        if self.permission_dialog_shown:
            return
        self.permission_dialog_shown = True

        language = self.language_manager.language.get("permission_dialog", {})
        # 便携式应用模式：使用程序所在目录作为推荐路径
        recommended_path = get_default_download_dir()
        if self.settings.user_config.get("live_save_path") != recommended_path:
            self.settings.user_config["live_save_path"] = recommended_path
            await self.config_manager.save_user_config(self.settings.user_config)

        if sys.platform == "darwin":
            steps = [
                language.get("intro", "").format(path=recommended_path),
                language.get("blocked_path", "").format(path=blocked_path),
                language.get("mac_step_1", ""),
                language.get("mac_step_2", ""),
            ]
        elif sys.platform == "win32":
            steps = [
                language.get("intro", "").format(path=recommended_path),
                language.get("blocked_path", "").format(path=blocked_path),
                language.get("win_step_1", ""),
                language.get("win_step_2", "").format(path=recommended_path),
            ]
        else:
            steps = [
                language.get("intro", "").format(path=recommended_path),
                language.get("blocked_path", "").format(path=blocked_path),
                language.get("other_step", ""),
            ]

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(language.get("title", "Permission Required")),
            content=ft.Column([ft.Text(line) for line in steps if line], tight=True, spacing=6),
            actions=[
                ft.TextButton(text=language.get("close", "OK"), on_click=self._close_permission_dialog),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        self.dialog_area.content = dialog
        self.dialog_area.content.open = True
        self.dialog_area.update()

    async def _close_permission_dialog(self, _):
        if self.dialog_area.content and isinstance(self.dialog_area.content, ft.AlertDialog):
            self.dialog_area.content.open = False
            self.dialog_area.update()

    @staticmethod
    def _is_windows_style_path(path: str) -> bool:
        return bool(re.match(r"^[A-Za-z]:[\\/]", (path or "").strip()))

    @classmethod
    def _is_foreign_platform_path(cls, path: str) -> bool:
        path = (path or "").strip()
        if not path:
            return False
        if sys.platform != "win32" and cls._is_windows_style_path(path):
            return True
        if sys.platform == "win32" and path.startswith("/"):
            return True
        return False

    @staticmethod
    def _is_path_within(path: str, root: str) -> bool:
        try:
            path_abs = os.path.abspath(os.path.normcase(path))
            root_abs = os.path.abspath(os.path.normcase(root))
            return os.path.commonpath([path_abs, root_abs]) == root_abs
        except ValueError:
            return False

    def _sanitize_recording_dirs(self, restricted_roots: list[str]) -> None:
        if not restricted_roots and sys.platform == "win32":
            return

        updated = False
        for recording in self.record_manager.recordings:
            recording_dir = (recording.recording_dir or "").strip()
            if not recording_dir:
                continue
            if self._is_foreign_platform_path(recording_dir):
                recording.recording_dir = None
                updated = True
                continue
            expanded_dir = os.path.expanduser(recording_dir)
            for root in restricted_roots:
                if self._is_path_within(expanded_dir, root):
                    recording.recording_dir = None
                    updated = True
                    break

        if updated:
            self.page.run_task(self.record_manager.persist_recordings)

    def ensure_safe_save_path(self):
        live_save_path = (self.settings.user_config.get("live_save_path") or "").strip()
        should_handle_live_save_path = getattr(sys, "frozen", False) or self._is_foreign_platform_path(live_save_path)
        # 便携式应用模式：使用程序所在目录作为推荐路径
        recommended_path = get_default_download_dir()
        needs_override = False
        blocked_path = live_save_path or recommended_path

        restricted_roots = []

        if should_handle_live_save_path and not live_save_path:
            needs_override = True
        elif should_handle_live_save_path:
            expanded_path = os.path.expanduser(live_save_path)
            blocked_path = expanded_path
            if self._is_foreign_platform_path(live_save_path):
                needs_override = True
            else:
                for root in restricted_roots:
                    if self._is_path_within(expanded_path, root):
                        needs_override = True
                        break
            if not needs_override:
                try:
                    os.makedirs(expanded_path, exist_ok=True)
                    if not os.access(expanded_path, os.W_OK):
                        needs_override = True
                except OSError:
                    needs_override = True

        if should_handle_live_save_path and needs_override and live_save_path != recommended_path:
            self.settings.user_config["live_save_path"] = recommended_path
            self.page.run_task(self.config_manager.save_user_config, self.settings.user_config)
            if live_save_path:
                self.page.run_task(self.show_permission_dialog, blocked_path)

        self._sanitize_recording_dirs(restricted_roots)
