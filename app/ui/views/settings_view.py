import asyncio
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import flet as ft
from dotenv import find_dotenv, load_dotenv

from ...models.media.audio_format_model import AudioFormat
from ...models.media.video_format_model import VideoFormat
from ...models.media.video_quality_model import VideoQuality
from ...utils import utils
from ...utils.app_paths import get_default_download_dir, get_logs_dir, get_user_data_dir
from ...utils.delay import DelayedTaskExecutor
from ...utils.logger import logger
from ..base_page import PageBase
from ..components.dialogs.help_dialog import HelpDialog
from ..design import (
    Win11CollapsibleCard, Win11Button, Win11IconActionButton,
    Win11Colors, Win11DarkColors, Spacing, BorderRadius
)
from ..design.modern_settings import (
    ModernSettingsSection, ModernSettingsRow,
    create_modern_dropdown, create_modern_textfield, create_modern_switch
)

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)
VIDEO_API_EXTERNAL_URL = os.getenv("VIDEO_API_EXTERNAL_URL")

class SettingsPage(PageBase):
    DEFAULT_SAVE_DELAY_SECONDS = 0.8

    def __init__(self, app):
        super().__init__(app)
        self.page_name = "settings"
        self.config_manager = self.app.config_manager

        self.user_config = self.config_manager.load_user_config()
        self.language_option = self.config_manager.load_language_config()
        self.default_config = self.config_manager.load_default_config()
        self.cookies_config = self.config_manager.load_cookies_config()
        self.accounts_config = self.config_manager.load_accounts_config()

        self.language_code = None
        self.default_language = None
        self.focused_control = None

        # Tabs
        self.tab_recording = None
        self.tab_push = None
        self.tab_cookies = None
        self.tab_accounts = None
        self.tab_license = None
        self.tab_security = None
        self.tab_storage = None # New Tab

        # License
        self.license_status_text = None
        self.license_detail_text = None
        self.license_device_field = None
        self.license_activation_field = None
        self.license_file_picker = None

        # Storage
        self.root_path = None
        self.current_path = None
        self.path_display = None
        self.file_list = None
        self.executor = ThreadPoolExecutor(max_workers=4)

        self.has_unsaved_changes = {}
        self.delay_handler = DelayedTaskExecutor(self.app, self)
        self.load_language()
        self.init_unsaved_changes()
        self.page.on_keyboard_event = self.on_keyboard

    async def load(self):
        self.content_area.clean()
        language = self.app.language_manager.language
        self._ = language["settings_page"] | language["video_quality"] | language["storage_page"] | language["base"]
        self._normalize_time_proof_fps()

        # Init functionality
        self.root_path = self.app.settings.get_video_save_path()
        self.current_path = self.root_path

        try:
            self.tab_recording = self.create_recording_settings_tab()
        except Exception as e:
            logger.error(f"Failed to create recording tab: {e}")
            self.tab_recording = ft.Container(content=ft.Text(f"Error loading tab: {e}", color=ft.colors.RED), padding=20)

        try:
            self.tab_push = self.create_push_settings_tab()
        except Exception as e:
            logger.error(f"Failed to create push tab: {e}")
            self.tab_push = ft.Container(content=ft.Text(f"Error loading tab: {e}", color=ft.colors.RED), padding=20)

        try:
            self.tab_accounts = self.create_accounts_settings_tab()
        except Exception as e:
            logger.error(f"Failed to create accounts tab: {e}")
            self.tab_accounts = ft.Container(content=ft.Text(f"Error loading tab: {e}", color=ft.colors.RED), padding=20)

        try:
            self.tab_license = self.create_license_settings_tab()
        except Exception as e:
            logger.error(f"Failed to create license tab: {e}")
            self.tab_license = ft.Container(content=ft.Text(f"Error loading tab: {e}", color=ft.colors.RED), padding=20)

        try:
            self.tab_storage = self.create_storage_settings_tab()
        except Exception as e:
            logger.error(f"Failed to create storage tab: {e}")
            self.tab_storage = ft.Container(content=ft.Text(f"Error loading tab: {e}", color=ft.colors.RED), padding=20)

        self.page.on_keyboard_event = self.on_keyboard

        tabs = [
            ft.Tab(text=self._["recording_settings"], content=self.tab_recording),
            ft.Tab(text=self._["push_settings"], content=self.tab_push),
            ft.Tab(text="存储管理", content=self.tab_storage),
            ft.Tab(text=self._["accounts_settings"], content=self.tab_accounts),
            ft.Tab(text=self._["license_settings"], content=self.tab_license),
        ]

        if self.app.page.web:
            self.tab_security = self.create_security_settings_tab()
            tabs.append(ft.Tab(text=self._["security_settings"], content=self.tab_security))

        settings_tabs = ft.Tabs(
            selected_index=0,
            animation_duration=300,
            tabs=tabs,
            expand=True,
        )

        content_container = ft.Container(
            content=settings_tabs,
            expand=True,
        )

        self.content_area.controls.append(content_container)

        self.app.complete_page.update()

    # ------------------ Storage Logic ------------------

    def create_storage_settings_tab(self):
        self.path_display = ft.Text(
             f"{self._.get('current_path', 'Path')}: {self.current_path}",
            size=14,
            color=Win11Colors.TEXT_SECONDARY,
            selectable=True,
        )
        self.file_list = ft.ListView(expand=True, spacing=4, padding=12)

        return ft.Column(
            controls=[
                ModernSettingsSection(
                    "录制文件管理",
                    ft.Column([
                        self.path_display,
                        ft.Container(height=Spacing.SM),
                    ], spacing=0),
                    "查看和管理已录制的视频文件"
                ),
                ft.Container(
                    content=self.file_list,
                    expand=True,
                    bgcolor=Win11Colors.SURFACE,
                    border_radius=BorderRadius.MEDIUM,
                    border=ft.border.all(1, Win11Colors.DIVIDER)
                )
            ],
            expand=True,
            spacing=Spacing.MD
        )

    async def update_file_list(self):
        try:
            if not self.path_display: return
            self.path_display.value = f"{self._.get('current_path', 'Path')}: {self.current_path}"
            self.file_list.controls.clear()

            if self.current_path != self.root_path:
                back_button = ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.ARROW_BACK, size=18, color=Win11Colors.PRIMARY),
                        ft.Text("返回上级", size=13, color=Win11Colors.PRIMARY),
                    ], spacing=8),
                    padding=ft.padding.symmetric(horizontal=Spacing.SM, vertical=Spacing.XS),
                    border_radius=BorderRadius.SMALL,
                    on_click=lambda _: self.app.page.run_task(self.navigate_to_parent),
                )
                self.file_list.controls.append(back_button)

            exists, is_empty = await self.check_directory()
            if not exists or is_empty:
                self.show_empty_folder_message()
            else:
                await self.create_file_buttons()

            self.file_list.update()

        except Exception as e:
            logger.error(f"Error updating file list: {e}")
            await self.app.snack_bar.show_snack_bar("Failed to update file list")

    async def check_directory(self):
        def _check():
            if not os.path.exists(self.current_path):
                return False, True
            try:
                with os.scandir(self.current_path) as it:
                    return True, not any(True for _ in it)
            except Exception:
                return False, True
        return await asyncio.get_event_loop().run_in_executor(self.executor, _check)

    async def create_file_buttons(self):
        def _get_items():
            try:
                _items = []
                with os.scandir(self.current_path) as it:
                    for entry in it:
                        _items.append((entry.name, entry.is_dir(), entry.path))
                return sorted(_items, key=lambda x: (-x[1], x[0].lower()))
            except Exception as e:
                logger.error(f"Error listing directory: {e}")
                return []

        items = await asyncio.get_event_loop().run_in_executor(self.executor, _get_items)

        for name, is_dir, full_path in items:
            icon = ft.Icons.FOLDER if is_dir else ft.Icons.VIDEO_FILE
            color = Win11Colors.PRIMARY if is_dir else Win11Colors.TEXT_PRIMARY

            item = ft.Container(
                content=ft.Row([
                    ft.Icon(icon, size=20, color=color),
                    ft.Container(width=Spacing.SM),
                    ft.Text(name, size=14, color=Win11Colors.TEXT_PRIMARY),
                ], spacing=Spacing.SM),
                padding=ft.padding.symmetric(horizontal=Spacing.SM, vertical=Spacing.XS),
                border_radius=BorderRadius.SMALL,
                on_click=lambda e, path=full_path, directory=is_dir: self.app.page.run_task(
                    self.navigate_to if directory else self.preview_file,
                    path
                ),
            )
            self.file_list.controls.append(item)

    def show_empty_folder_message(self):
        self.file_list.controls.append(
            ft.Container(
                content=ft.Column([
                    ft.Icon(ft.Icons.FOLDER_OPEN, size=48, color=Win11Colors.TEXT_DISABLED),
                    ft.Container(height=Spacing.MD),
                    ft.Text(
                        self._.get("empty_recording_folder", "Folder is empty"),
                        size=14,
                        color=Win11Colors.TEXT_SECONDARY
                    ),
                ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                alignment=ft.alignment.center,
                padding=40
            )
        )

    async def navigate_to(self, path):
        self.current_path = path
        await self.update_file_list()

    async def navigate_to_parent(self):
        self.current_path = os.path.dirname(self.current_path)
        await self.update_file_list()

    async def preview_file(self, file_path, room_url=None):
        import urllib.parse
        from ..components.business.video_player import VideoPlayer
        video_player = VideoPlayer(self.app)

        if self.app.page.web:
            if not VIDEO_API_EXTERNAL_URL:
                 await self.app.snack_bar.show_snack_bar("VIDEO_API_EXTERNAL_URL not configured")
                 return
            relative_path = os.path.relpath(file_path, self.root_path)
            filename = urllib.parse.quote(os.path.basename(file_path))
            subfolder = urllib.parse.quote(os.path.dirname(relative_path).replace("\\", "/"))
            api_url = f"{VIDEO_API_EXTERNAL_URL}/api/videos?filename={filename}&subfolder={subfolder}"
            await video_player.preview_video(api_url, is_file_path=False, room_url=room_url)
        else:
            await video_player.preview_video(file_path, is_file_path=True, room_url=room_url)

    # ------------------ Existing logic preserved ------------------

    def _normalize_time_proof_fps(self):
        raw_value = self.user_config.get("time_proof_capture_fps", "30")
        try: fps_value = int(raw_value)
        except (TypeError, ValueError): fps_value = 30
        if fps_value <= 5 or fps_value not in (25, 30):
            self.user_config["time_proof_capture_fps"] = "30"
            self.has_unsaved_changes["user_config"] = True
            self.page.run_task(self.save_user_config_after_delay, 0)

    def init_unsaved_changes(self):
        self.has_unsaved_changes = {"user_config": False, "cookies_config": False, "accounts_config": False}

    def load_language(self):
        if not self.language_option:
            logger.warning("Language option is empty, using default language")
            self.default_language = "Chinese"
            self.language_code = "zh_CN"
            self.app.language_code = self.language_code
            return

        self.default_language, default_language_code = list(self.language_option.items())[0]
        select_language = self.user_config.get("language")
        self.language_code = self.language_option.get(select_language, default_language_code)
        self.app.language_code = self.language_code

    def get_config_value(self, key, default=None): return self.user_config.get(key, self.default_config.get(key, default))
    def get_cookies_value(self, key, default=""): return self.cookies_config.get(key, default)
    def get_accounts_value(self, key, default=None):
        k1, k2 = key.split("_", maxsplit=1)
        return self.accounts_config.get(k1, {}).get(k2, default)

    async def restore_default_config(self, _):
        async def confirm_dlg(_):
            ui_language = self.user_config.get("language", "zh_CN")
            self.user_config = self.default_config.copy()
            self.user_config["language"] = ui_language
            self.app.language_manager.notify_observers()
            self.page.run_task(self.load)
            await self.config_manager.save_user_config(self.user_config)
            logger.success("Default configuration restored.")
            await self.app.snack_bar.show_snack_bar(self._["success_restore_tip"], bgcolor=Win11Colors.SUCCESS)
            await close_dialog(None)
        async def close_dialog(_): restore_alert_dialog.open = False; restore_alert_dialog.update()
        restore_alert_dialog = ft.AlertDialog(title=ft.Text(self._["confirm"]), content=ft.Text(self._["query_restore_config_tip"]), actions=[ft.TextButton(text=self._["cancel"], on_click=close_dialog), ft.TextButton(text=self._["sure"], on_click=confirm_dlg)], actions_alignment=ft.MainAxisAlignment.END, modal=False)
        self.app.dialog_area.content = restore_alert_dialog; self.app.dialog_area.content.open = True; self.app.dialog_area.update()

    async def on_change(self, e):
        key = e.control.data
        if isinstance(e.control, (ft.Switch, ft.Checkbox)): self.user_config[key] = e.control.value
        else: self.user_config[key] = e.data
        if key in ["folder_name_platform", "folder_name_author", "folder_name_time", "folder_name_title"]:
            for recording in self.app.record_manager.recordings: recording.recording_dir = None
            self.page.run_task(self.app.record_manager.persist_recordings)
        if key == "language": self.load_language(); self.app.language_manager.load(); self.app.language_manager.notify_observers(); self.page.run_task(self.load)
        if key == "loop_time_seconds": self.app.record_manager.initialize_dynamic_state()
        self.page.run_task(self.delay_handler.start_task_timer, self.save_user_config_after_delay, None)
        self.has_unsaved_changes['user_config'] = True

    async def is_changed(self):
        """Check for unsaved changes and prompt user if needed."""
        if any(self.has_unsaved_changes.values()):
            if self.has_unsaved_changes.get('user_config'):
                await self.config_manager.save_user_config(self.user_config)
            if self.has_unsaved_changes.get('cookies_config'):
                await self.config_manager.save_cookies_config(self.cookies_config)

            for k in self.has_unsaved_changes:
                self.has_unsaved_changes[k] = False

            logger.info("Auto-saved changes before navigation")
        return False


    async def open_log_folder(self, _):
        if self.app.page.web: await self.app.snack_bar.show_snack_bar(self._["no_support_open_log_dir"]); return
        log_dir = get_logs_dir()
        if not utils.open_folder(log_dir): await self.app.snack_bar.show_snack_bar(self._["open_log_folder_failed"])

    def on_cookies_change(self, e): key = e.control.data; self.cookies_config[key] = e.data; self.page.run_task(self.delay_handler.start_task_timer, self.save_cookies_after_delay, None); self.has_unsaved_changes['cookies_config'] = True
    def on_accounts_change(self, e):
        key = e.control.data; k1, k2 = key.split("_", maxsplit=1)
        if k1 not in self.accounts_config: self.accounts_config[k1] = {}
        self.accounts_config[k1][k2] = e.data; self.page.run_task(self.delay_handler.start_task_timer, self.save_accounts_after_delay, None); self.has_unsaved_changes['accounts_config'] = True

    async def save_user_config_after_delay(self, delay: int | None = None):
        """Save user config after a short delay (default 3 seconds, can be set to 0 for immediate save)."""
        if delay is None:
            delay = self.DEFAULT_SAVE_DELAY_SECONDS

        if delay == 0:
            # 立即保存，无需延迟
            await self.config_manager.save_user_config(self.user_config)
            self.has_unsaved_changes['user_config'] = False
        else:
            # 有延迟时才使用定时器（保持原有行为）
            await asyncio.sleep(delay)
            await self.config_manager.save_user_config(self.user_config)
            self.has_unsaved_changes['user_config'] = False

    async def save_cookies_after_delay(self, delay):
        """Save cookies config after a short delay (default 3 seconds, can be set to 0 for immediate save)."""
        if delay is None:
            delay = self.DEFAULT_SAVE_DELAY_SECONDS

        if delay == 0:
            # 立即保存，无需延迟
            await self.config_manager.save_cookies_config(self.cookies_config)
            self.has_unsaved_changes['cookies_config'] = False
        else:
            # 有延迟时才使用定时器（保持原有行为）
            await asyncio.sleep(delay)
            await self.config_manager.save_cookies_config(self.cookies_config)
            self.has_unsaved_changes['cookies_config'] = False

    async def save_accounts_after_delay(self, delay):
        """Save accounts config after a short delay (default 3 seconds, can be set to 0 for immediate save)."""
        if delay is None:
            delay = self.DEFAULT_SAVE_DELAY_SECONDS

        if delay == 0:
            # 立即保存，无需延迟
            await self.config_manager.save_accounts_config(self.accounts_config)
            self.has_unsaved_changes['accounts_config'] = False
        else:
            # 有延迟时才使用定时器（保持原有行为）
            await asyncio.sleep(delay)
            await self.config_manager.save_accounts_config(self.accounts_config)
            self.has_unsaved_changes['accounts_config'] = False

    def get_video_save_path(self):
        live_save_path = self.get_config_value("live_save_path")
        if not live_save_path: live_save_path = get_default_download_dir()
        return live_save_path
    @staticmethod
    def get_supported_record_format() -> list: return VideoFormat.get_formats() + AudioFormat.get_formats()

    # Re-declare generic UI helpers
    def create_setting_group(self, title, description, settings, is_mobile=False):
        card = ft.Card(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Text(title, size=16, weight=ft.FontWeight.BOLD),
                        ft.Text(description, theme_style=ft.TextThemeStyle.BODY_MEDIUM, opacity=0.7) if description else ft.Container(),
                        *settings,
                    ],
                    spacing=5,
                ),
                padding=10,
            ),
            elevation=2,
            margin=10,
        )
        return card

    def create_folder_setting_row(self, text):
        return ft.Container(
            content=ft.Text(text, size=13),
            bgcolor=ft.colors.with_opacity(0.05, ft.colors.BLACK) if self.app.page.theme_mode == ft.ThemeMode.LIGHT else ft.colors.with_opacity(0.1, ft.colors.WHITE),
            padding=5,
            border_radius=5
        )

    def create_setting_row(self, label, control):
        return ft.Row(
            [ft.Text(label, width=200, text_align=ft.TextAlign.RIGHT), control],
            alignment=ft.MainAxisAlignment.START,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def on_folder_picked(self, e: ft.FilePickerResultEvent, control: ft.TextField, config_key: str):
        if e.path:
            control.value = e.path
            self.user_config[config_key] = e.path
            control.update()
            self.has_unsaved_changes['user_config'] = True
            self.page.run_task(self.delay_handler.start_task_timer, self.save_user_config_after_delay, None)

    # ------------------ Recording Settings ------------------
    def create_recording_settings_tab(self):
        # 视频格式选择
        video_format = create_modern_dropdown(
            options=[ft.dropdown.Option(fmt) for fmt in VideoFormat.get_formats()],
            value=self.get_config_value("video_format", "TS"),
            width=200,
            on_change=lambda e: self.on_change(e)
        )
        video_format.data = "video_format"

        # 视频质量选择
        video_quality = create_modern_dropdown(
            options=[ft.dropdown.Option(key=k, text=f"{self._.get(k, k)}") for k in VideoQuality.get_qualities()],
            value=self.get_config_value("record_quality", "OD"),
            width=200,
            on_change=lambda e: self.on_change(e)
        )
        video_quality.data = "record_quality"

        # 录制路径（录屏 - 直播流）
        live_save_path_input = create_modern_textfield(
            value=self.get_video_save_path(),
            read_only=True,
            width=350,
        )
        live_save_path_label = self._.get("live_save_path", "Live Save Path")

        def pick_folder_click(_):
            self.app.page.get_directory_path(
                on_result=lambda e: self.on_folder_picked(e, live_save_path_input, "live_save_path")
            )

        live_save_path_control = ft.Row([
            live_save_path_input,
            Win11IconActionButton(ft.Icons.FOLDER_OPEN, on_click=pick_folder_click, tooltip=self._.get("select_folder", "Select Folder"))
        ])


        # 分段录制
        segment_time = create_modern_textfield(
            value=self.get_config_value("video_segment_time", "1800"),
            width=100,
            suffix_text="s",
            on_change=lambda e: self.on_change(e)
        )
        segment_time.data = "video_segment_time"

        segmented_recording = create_modern_switch(
            value=self.get_config_value("segmented_recording_enabled", True),
            on_change=lambda e: self.on_change(e)
        )
        segmented_recording.data = "segmented_recording_enabled"

        # 自动转换MP4
        convert_to_mp4 = create_modern_switch(
            value=self.get_config_value("convert_to_mp4", True),
            on_change=lambda e: self.on_change(e),
        )
        convert_to_mp4.data = "convert_to_mp4"

        # 强制HTTPS
        force_https = create_modern_switch(
            value=self.get_config_value("force_https_recording", True),
            on_change=lambda e: self.on_change(e)
        )
        force_https.data = "force_https_recording"

        # 代理设置 - 需要自定义逻辑，不使用工厂函数
        proxy_address = create_modern_textfield(
            value=self.get_config_value("proxy_address", ""),
            width=300,
            on_change=lambda e: self.on_change(e)
        )
        proxy_address.data="proxy_address"
        proxy_address.hint_text="http://127.0.0.1:7890"
        proxy_address.visible=self.get_config_value("enable_proxy", False)

        def on_proxy_switch_change(e):
             proxy_address.visible = e.control.value
             proxy_address.update()
             self.on_change(e)

        proxy_switch = ft.Switch(
            value=self.get_config_value("enable_proxy", False),
            on_change=on_proxy_switch_change,
            active_color=Win11Colors.PRIMARY,
            data="enable_proxy"
        )

        # 命名规则
        folder_switches = [
            ft.Checkbox(label=label, value=self.get_config_value(key, default), on_change=lambda e: self.on_change(e), data=key)
            for key, label, default in [
                ("folder_name_platform", self._.get("platform_name", "平台"), True),
                ("folder_name_author", self._.get("streamer_name", "主播"), True),
                ("folder_name_time", self._.get("create_time", "时间"), False),
                ("folder_name_title", self._.get("stream_title", "标题"), False)
            ]
        ]

        # 组装
        general_group = ModernSettingsSection(
            self._.get("general_settings", "常规设置"),
            ft.Column([
                ModernSettingsRow("视频格式", video_format),
                ModernSettingsRow("录制质量", video_quality),
                ModernSettingsRow("录屏输出路径", live_save_path_control),
            ], spacing=Spacing.XS),
            "配置视频格式、质量和各功能输出路径"
        )

        advanced_group = ModernSettingsSection(
             self._.get("advanced_settings", "高级设置"),
             ft.Column([
                 ModernSettingsRow("分段录制",
                     ft.Row([segmented_recording, ft.Text(self._.get("split_time", "分段时间")), segment_time])),
                 ModernSettingsRow("转换为MP4", convert_to_mp4),
                 ModernSettingsRow("强制HTTPS", force_https),
                 ModernSettingsRow("代理设置", ft.Row([proxy_switch, proxy_address])),
             ], spacing=Spacing.XS),
             "分段录制、格式转换和网络设置"
        )

        naming_group = ModernSettingsSection(
            self._.get("folder_structure", "文件夹结构"),
            ft.Row(folder_switches, wrap=True),
            "选择文件夹名称组成部分"
        )

        # 时间校准片头设置
        time_proof_enabled = create_modern_switch(
            value=self.get_config_value("time_proof_enabled", True),
            on_change=lambda e: self.on_change(e),
            data="time_proof_enabled"
        )

        time_proof_url = create_modern_textfield(
            value=self.get_config_value("time_proof_url", "https://bjtime.org.cn"),
            width=300,
            on_change=lambda e: self.on_change(e),
            data="time_proof_url"
        )

        time_proof_duration = create_modern_textfield(
            value=str(self.get_config_value("time_proof_duration_seconds", "10")),
            width=80,
            suffix_text="s",
            on_change=lambda e: self.on_change(e),
            data="time_proof_duration_seconds"
        )

        time_proof_fps = create_modern_textfield(
            value=str(self.get_config_value("time_proof_capture_fps", "30")),
            width=80,
            suffix_text="fps",
            on_change=lambda e: self.on_change(e),
            data="time_proof_capture_fps"
        )

        time_proof_group = ModernSettingsSection(
            "🎬 时间校准片头",
            ft.Column([
                ModernSettingsRow("启用片头", time_proof_enabled),
                ModernSettingsRow("时间校准网址", time_proof_url),
                ModernSettingsRow("片头时长", time_proof_duration),
                ModernSettingsRow("帧率", time_proof_fps),
            ], spacing=Spacing.XS),
            "录制开始时自动生成北京时间校准片头"
        )

        # 自动转写设置
        auto_transcribe_enabled = create_modern_switch(
            value=self.get_config_value("auto_transcribe_after_record", False),
            on_change=lambda e: self.on_change(e),
            data="auto_transcribe_after_record"
        )

        transcription_model_options = [
            ft.dropdown.Option("funasr_nano_2512", "Fun-ASR-Nano-2512 - 中文/方言推荐"),
        ]
        transcription_model = ft.Dropdown(
            options=transcription_model_options,
            value=self.get_config_value(
                "transcription_model",
                self.get_config_value("whisper_model", "funasr_nano_2512")
            ),
            width=200,
            on_change=lambda e: self.on_change(e),
            data="transcription_model"
        )

        auto_transcribe_group = ModernSettingsSection(
            "🎤 自动转写",
            ft.Column([
                ModernSettingsRow("录制后自动转写", auto_transcribe_enabled),
                ModernSettingsRow("本地转写模型", transcription_model),
            ], spacing=Spacing.XS),
            "录制完成后自动提取音频，并使用 Fun-ASR-Nano-2512 本地转写为文字"
        )

        # 短视频下载设置
        configured_download_dir = (self.get_config_value("download_dir", "") or "").strip()
        download_dir = create_modern_textfield(
            value=configured_download_dir or get_default_download_dir(),
            hint_text="下载目录",
            on_change=self.on_change,
            data="download_dir"
        )

        max_concurrent = create_modern_textfield(
            value=str(self.get_config_value("max_concurrent_downloads", 3)),
            hint_text="最大并发数",
            on_change=self.on_change,
            data="max_concurrent_downloads"
        )

        default_quality = create_modern_dropdown(
            options=[
                ft.dropdown.Option("best", "最佳质量"),
                ft.dropdown.Option("1080p", "1080P"),
                ft.dropdown.Option("720p", "720P"),
                ft.dropdown.Option("480p", "480P"),
            ],
            value=self.get_config_value("default_download_quality", "best"),
            on_change=self.on_change,
            data="default_download_quality"
        )

        download_group = ModernSettingsSection(
            "📥 短视频下载",
            ft.Column([
                ModernSettingsRow("下载目录", download_dir),
                ModernSettingsRow("最大并发", max_concurrent),
                ModernSettingsRow("默认质量", default_quality),
            ], spacing=Spacing.XS),
            "支持抖音、快手、TikTok 等平台短视频下载"
        )

        return ft.Column([general_group, advanced_group, naming_group, time_proof_group, auto_transcribe_group, download_group], scroll=ft.ScrollMode.HIDDEN, spacing=Spacing.MD)

    # ------------------ Push Settings ------------------
    def create_push_settings_tab(self):
        # 系统通知
        sys_notify = create_modern_switch(
            value=self.get_config_value("system_notification_enabled", True),
            on_change=self.on_change,
            data="system_notification_enabled"
        )

        # 钉钉
        dingtalk_enabled = create_modern_switch(
            value=self.get_config_value("dingtalk_enabled", False),
            on_change=self.on_change,
            data="dingtalk_enabled"
        )
        dingtalk_url = create_modern_textfield(
            value=self.get_config_value("dingtalk_webhook_url", ""),
            on_change=self.on_change,
            data="dingtalk_webhook_url",
            width=400
        )
        dingtalk_url.hint_text = "Webhook URL"

        # 微信 (企业微信)
        wechat_enabled = create_modern_switch(
            value=self.get_config_value("wechat_enabled", False),
            on_change=self.on_change,
            data="wechat_enabled"
        )
        wechat_url = create_modern_textfield(
            value=self.get_config_value("wechat_webhook_url", ""),
            on_change=self.on_change,
            data="wechat_webhook_url",
            width=400
        )
        wechat_url.hint_text = "Webhook URL"

        # ServerChan
        serverchan_enabled = create_modern_switch(
            value=self.get_config_value("serverchan_enabled", False),
            on_change=self.on_change,
            data="serverchan_enabled"
        )
        serverchan_key = create_modern_textfield(
            value=self.get_config_value("serverchan_sendkey", ""),
            on_change=self.on_change,
            data="serverchan_sendkey",
            width=400
        )
        serverchan_key.hint_text = "SendKey"

        # Bark
        bark_enabled = create_modern_switch(
            value=self.get_config_value("bark_enabled", False),
            on_change=self.on_change,
            data="bark_enabled"
        )
        bark_url = create_modern_textfield(
            value=self.get_config_value("bark_webhook_url", ""),
            on_change=self.on_change,
            data="bark_webhook_url",
            width=400
        )
        bark_url.hint_text = "Server URL"

        # 创建设置组
        settings_rows = [
            ModernSettingsRow("系统通知", sys_notify),
            ft.Divider(height=1, color=Win11Colors.DIVIDER),
            ModernSettingsRow("钉钉", ft.Column([
                ft.Row([dingtalk_enabled, ft.Text("启用", size=13, color=Win11Colors.TEXT_SECONDARY)], spacing=Spacing.SM),
                ft.Container(height=Spacing.XS),
                dingtalk_url
            ], spacing=Spacing.XS)),
            ft.Divider(height=1, color=Win11Colors.DIVIDER),
            ModernSettingsRow("企业微信", ft.Column([
                ft.Row([wechat_enabled, ft.Text("启用", size=13, color=Win11Colors.TEXT_SECONDARY)], spacing=Spacing.SM),
                ft.Container(height=Spacing.XS),
                wechat_url
            ], spacing=Spacing.XS)),
            ft.Divider(height=1, color=Win11Colors.DIVIDER),
            ModernSettingsRow("Server酱", ft.Column([
                ft.Row([serverchan_enabled, ft.Text("启用", size=13, color=Win11Colors.TEXT_SECONDARY)], spacing=Spacing.SM),
                ft.Container(height=Spacing.XS),
                serverchan_key
            ], spacing=Spacing.XS)),
            ft.Divider(height=1, color=Win11Colors.DIVIDER),
            ModernSettingsRow("Bark", ft.Column([
                ft.Row([bark_enabled, ft.Text("启用", size=13, color=Win11Colors.TEXT_SECONDARY)], spacing=Spacing.SM),
                ft.Container(height=Spacing.XS),
                bark_url
            ], spacing=Spacing.XS)),
        ]

        return ModernSettingsSection(
            "消息推送设置",
            ft.Column(settings_rows, spacing=Spacing.SM),
            "配置各种推送通知方式"
        )

    # ------------------ Cookies Settings ------------------
    def create_cookies_settings_tab(self):
        douyin_cookie = create_modern_textfield(
            value=self.get_cookies_value("douyin_cookie"),
            on_change=self.on_cookies_change,
            data="douyin_cookie",
            multiline=True,
            min_lines=4,
            max_lines=6,
            width=500
        )
        douyin_cookie.hint_text = "粘贴 Douyin Cookie..."

        tiktok_cookie = create_modern_textfield(
            value=self.get_cookies_value("tiktok_cookie"),
            on_change=self.on_cookies_change,
            data="tiktok_cookie",
            multiline=True,
            min_lines=4,
            max_lines=6,
            width=500
        )
        tiktok_cookie.hint_text = "粘贴 TikTok Cookie..."

        kuaishou_cookie = create_modern_textfield(
            value=self.get_cookies_value("kuaishou_cookie"),
            on_change=self.on_cookies_change,
            data="kuaishou_cookie",
            multiline=True,
            min_lines=4,
            max_lines=6,
            width=500
        )
        kuaishou_cookie.hint_text = "粘贴 Kuaishou Cookie..."

        return ft.Column([
            ModernSettingsSection(
                "Douyin Cookie",
                douyin_cookie,
                "用于访问需要登录的 Douyin 内容"
            ),
            ModernSettingsSection(
                "Kuaishou Cookie",
                kuaishou_cookie,
                "用于打开快手主播主页、截图和直播检测"
            ),
            ModernSettingsSection(
                "TikTok Cookie",
                tiktok_cookie,
                "用于访问需要登录的 TikTok 内容"
            ),
        ], scroll=ft.ScrollMode.HIDDEN, spacing=Spacing.MD)

    # ------------------ Account Settings ------------------
    def create_accounts_settings_tab(self):
        douyin_user = create_modern_textfield(
            label="用户名",
            value=self.get_accounts_value("douyin_username", ""),
            on_change=self.on_accounts_change,
            data="douyin_username",
            width=300
        )
        douyin_pass = create_modern_textfield(
            label="密码",
            value=self.get_accounts_value("douyin_password", ""),
            on_change=self.on_accounts_change,
            data="douyin_password",
            width=300,
            password=True,
            can_reveal_password=True
        )

        return ModernSettingsSection(
            "账号凭据",
            ft.Column([
                ft.Text("Douyin", size=14, weight=ft.FontWeight.W_600, color=Win11Colors.TEXT_PRIMARY),
                ft.Container(height=Spacing.SM),
                douyin_user,
                ft.Container(height=Spacing.SM),
                douyin_pass,
            ], spacing=0),
            "Douyin 账号信息（自动保存）"
        )

    # ------------------ License Settings ------------------
    def create_license_settings_tab(self):
        # 获取授权状态摘要
        language = self.app.language_manager.language.get("license_page", {})
        status_summary = self.app.license_manager.get_status_summary(language)

        self.license_status_text = ft.Text(
            status_summary["status_text"],
            color=Win11Colors.SUCCESS if self.app.license_manager.can_record else Win11Colors.ERROR,
            size=14,
            weight=ft.FontWeight.W_500
        )

        # 授权详情（过期时间等）
        self.license_detail_text = ft.Text(
            status_summary.get("detail_text", ""),
            color=Win11Colors.TEXT_SECONDARY,
            size=12,
        )

        fingerprint = self.app.license_manager.device_code
        self.license_device_field = create_modern_textfield(
            label="设备指纹",
            value=fingerprint,
            read_only=True,
            width=400
        )

        self.license_file_picker = ft.FilePicker(on_result=self.on_license_file_picked)
        self.page.overlay.append(self.license_file_picker)

        btn_import = ft.ElevatedButton(
            "导入授权文件",
            icon=ft.Icons.UPLOAD_FILE,
            on_click=lambda _: self.license_file_picker.pick_files(allow_multiple=False),
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.PRIMARY,
                color=ft.colors.WHITE,
                padding=ft.padding.symmetric(horizontal=20, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM)
            )
        )

        copy_btn = ft.IconButton(
            icon=ft.Icons.COPY,
            tooltip="复制",
            on_click=lambda _: self.page.set_clipboard(fingerprint),
            style=ft.ButtonStyle(
                padding=8
            )
        )

        # 激活码输入框
        self.license_code_field = create_modern_textfield(
            value="",
            label="激活码",
            hint_text="粘贴激活码到这里...",
            width=400,
        )

        # 激活按钮
        btn_activate = ft.ElevatedButton(
            "激活",
            icon=ft.Icons.CHECK_ROUNDED,
            on_click=self._on_activate_license,
            style=ft.ButtonStyle(
                bgcolor=Win11Colors.SUCCESS,
                color=ft.colors.WHITE,
                padding=ft.padding.symmetric(horizontal=20, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM)
            )
        )

        return ft.Column([
            ModernSettingsSection(
                "授权管理",
                ft.Column([
                    ft.Row([
                        ft.Icon(ft.Icons.VERIFIED, color=Win11Colors.PRIMARY),
                        ft.Container(width=Spacing.SM),
                        ft.Column([
                            self.license_status_text,
                            self.license_detail_text,
                        ], spacing=2),
                    ], spacing=Spacing.SM),
                    ft.Container(height=Spacing.MD),
                    ModernSettingsRow("设备指纹", ft.Row([self.license_device_field, copy_btn])),
                    ft.Container(height=Spacing.SM),
                    ModernSettingsRow("激活码", self.license_code_field),
                    ft.Container(height=Spacing.SM),
                    ft.Row([
                        btn_activate,
                        ft.Container(width=Spacing.SM),
                        btn_import,
                    ], spacing=Spacing.SM),
                ], spacing=0),
                "查看和管理软件授权状态"
            ),
        ], scroll=ft.ScrollMode.HIDDEN, spacing=Spacing.MD)

    def on_license_file_picked(self, e: ft.FilePickerResultEvent):
        if e.files:
            file_path = e.files[0].path
            try:
                with open(file_path, "r") as f:
                    blob = f.read()
                self._activate_license_blob(blob)
            except Exception as ex:
                self.app.snack_bar.show_snack_bar(f"Error reading license: {ex}")

    def _update_license_status_display(self):
        """更新授权状态显示"""
        language = self.app.language_manager.language.get("license_page", {})
        status_summary = self.app.license_manager.get_status_summary(language)

        self.license_status_text.value = status_summary["status_text"]
        self.license_status_text.color = Win11Colors.SUCCESS if self.app.license_manager.can_record else Win11Colors.ERROR

        self.license_detail_text.value = status_summary.get("detail_text", "")

        self.license_status_text.update()
        self.license_detail_text.update()

    def _activate_license_blob(self, blob):
        success, msg = self.app.license_manager.activate(blob)
        license_strings = self.app.language_manager.language.get("license", {})
        readable = license_strings.get(f"reason_{msg}", msg)
        if success:
            self.app.snack_bar.show_snack_bar(license_strings.get("activate_success", "激活成功"), bgcolor=Win11Colors.SUCCESS)
            self.app.update_recording_enabled()
            self.page.run_task(self.app.start_periodic_tasks)
            self._update_license_status_display()
        else:
            self.app.snack_bar.show_snack_bar(
                license_strings.get("activate_failed", "激活失败：{reason}").format(reason=readable)
            )

    async def _on_activate_license(self, e):
        """处理激活码输入"""
        try:
            code = self.license_code_field.value.strip()
            if not code:
                await self.app.snack_bar.show_snack_bar("请输入激活码")
                return

            success, reason = self.app.license_manager.activate(code)
            license_strings = self.app.language_manager.language.get("license", {})
            readable = license_strings.get(f"reason_{reason}", reason)
            if success:
                await self.app.snack_bar.show_snack_bar(license_strings.get("activate_success", "激活成功"), bgcolor=Win11Colors.SUCCESS)
                self.app.update_recording_enabled()
                await self.app.start_periodic_tasks()
                self._update_license_status_display()
            else:
                await self.app.snack_bar.show_snack_bar(
                    license_strings.get("activate_failed", "激活失败：{reason}").format(reason=readable)
                )
        except Exception as ex:
            await self.app.snack_bar.show_snack_bar(f"激活过程出错: {ex}")

    # ------------------ Security Settings (Web Only) ------------------
    def create_security_settings_tab(self):
        return ModernSettingsSection(
            "安全设置",
            ft.Text("仅Web模式可用", color=Win11Colors.TEXT_SECONDARY),
            "配置应用程序安全选项"
        )

    async def on_keyboard(self, e: ft.KeyboardEvent):
        pass
