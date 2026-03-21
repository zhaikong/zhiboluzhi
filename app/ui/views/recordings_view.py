import asyncio
import uuid
import flet as ft

from ...core.platforms.platform_handlers import get_platform_info
from ...core.recording.record_manager import RecordingManager
from ...models.recording.recording_model import Recording
from ...utils.logger import logger
from ..base_page import PageBase
from ..components.business.recording_dialog import RecordingDialog
from ..components.dialogs.help_dialog import HelpDialog
from ..components.dialogs.search_dialog import SearchDialog
from ..filters import RecordingFilters
from ..design import (
    Win11Button, Win11IconActionButton,
    Win11Colors, Win11DarkColors, Spacing, BorderRadius,
    AnimationDuration, AnimationCurve
)


class RecordingsPage(PageBase):
    def __init__(self, app):
        super().__init__(app)
        self.page_name = "recordings"
        self.layout = None
        self.filter_chips_area = None
        self.recording_card_area = None
        self.empty_state = None
        self.add_recording_dialog = None
        self.is_grid_view = app.settings.user_config.get("is_grid_view", True)
        self.loading_indicator = None
        self.app.language_manager.add_observer(self)
        self.load_language()
        self.current_filter = "all"
        self.current_platform_filter = "all"
        self.platform_buttons = {}
        self.init()

    def load_language(self):
        language = self.app.language_manager.language
        for key in ("recordings_page", "video_quality", "base"):
            self._.update(language.get(key, {}))

    def init(self):
        self.loading_indicator = ft.ProgressRing(
            width=30, height=30, stroke_width=3, color=Win11Colors.PRIMARY, visible=False
        )
        runs_count, child_aspect_ratio = self._get_grid_layout_metrics()

        if self.is_grid_view:
            initial_content = ft.GridView(
                expand=True,
                runs_count=runs_count,
                spacing=16,
                run_spacing=16,
                child_aspect_ratio=child_aspect_ratio,
                controls=[]
            )
        else:
            initial_content = ft.ListView(
                controls=[], spacing=12, expand=True
            )

        self.recording_card_area = ft.Container(
            content=initial_content,
            expand=True
        )
        self.empty_state = self._create_empty_state()
        self.add_recording_dialog = RecordingDialog(self.app, self.add_recording)
        self.pubsub_subscribe()

    def _create_empty_state(self):
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Icon(ft.Icons.VIDEO_LIBRARY_OUTLINED, size=44, color=Win11Colors.TEXT_SECONDARY),
                    ft.Text(
                        "暂无录制任务",
                        size=16,
                        weight=ft.FontWeight.W_600,
                        color=Win11Colors.TEXT_PRIMARY,
                    ),
                    ft.Text(
                        "已有任务会显示在这里；如果筛选后为空，可切回“全部”查看。",
                        size=12,
                        color=Win11Colors.TEXT_SECONDARY,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            padding=ft.padding.symmetric(horizontal=24, vertical=32),
            alignment=ft.alignment.center,
            visible=False,
        )

    def _get_grid_layout_metrics(self) -> tuple[int, float]:
        width = max(int(getattr(self.page, "width", 0) or 0), 0)
        if bool(getattr(self.app, "is_mobile", False)) or width <= 900:
            return 1, 1.65
        if width <= 1500:
            return 2, 1.9
        if width <= 2200:
            return 3, 2.0
        return 4, 2.1

    async def load(self):
        """Load the recordings page content."""
        self.content_area.controls.clear()

        # 确保recording_card_area已初始化
        if not self.recording_card_area:
            self.init()

        try:
            # 使用垂直布局包裹 ToolBar, Filter, Content
            self.filter_chips_area = self._create_filter_chips_area()
            self.layout = ft.Column(
                controls=[
                    self._create_toolbar(),
                    ft.Container(height=Spacing.SM),
                    self.filter_chips_area,
                    ft.Divider(height=1, color=Win11Colors.DIVIDER),
                    self._create_content_area()
                ],
                spacing=0,
                expand=True
            )

            self.content_area.controls.append(self.layout)
            self.app.complete_page.update()

            # 强制刷新卡片列表
            self.recording_card_area.content.controls.clear()
            await self.add_record_cards()

            if self.is_grid_view:
                await self.recalculate_grid_columns()

            self.page.on_keyboard_event = self.on_keyboard
            self.page.on_resized = self.update_grid_layout
        except Exception as e:
            logger.error(f"Failed to load recordings page: {e}")
            import traceback
            traceback.print_exc()
            self.content_area.controls.append(
                ft.Container(
                    content=ft.Text(f"Error loading recordings page: {e}", color=ft.colors.RED),
                    padding=20
                )
            )
            self.app.complete_page.update()

    def pubsub_subscribe(self):
        self.app.page.pubsub.subscribe_topic('add', self.subscribe_add_cards)
        self.app.page.pubsub.subscribe_topic('delete_all', self.subscribe_del_all_cards)

    async def toggle_view_mode(self, _):
        self.is_grid_view = not self.is_grid_view
        current_content = self.recording_card_area.content
        current_controls = current_content.controls if hasattr(current_content, 'controls') else []

        if self.is_grid_view:
            runs_count, child_aspect_ratio = self._get_grid_layout_metrics()
            new_content = ft.GridView(
                expand=True,
                runs_count=runs_count,
                spacing=16, run_spacing=16, child_aspect_ratio=child_aspect_ratio,
                controls=current_controls
            )
        else:
            new_content = ft.ListView(
                controls=current_controls, spacing=12, expand=True
            )

        self.recording_card_area.content = new_content

        self.app.settings.user_config["is_grid_view"] = self.is_grid_view
        self.page.run_task(self.app.config_manager.save_user_config, self.app.settings.user_config)

        if self.is_grid_view:
             await self.recalculate_grid_columns()
        self.recording_card_area.update()


    def _create_toolbar(self):
        """现代化圆角工具栏 - 增强版"""
        is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK

        return ft.Container(
            content=ft.Row(
                controls=[
                    # 标题
                    ft.Text(
                        self._["recording_list"],
                        size=22,
                        weight=ft.FontWeight.BOLD,
                        color=Win11Colors.TEXT_PRIMARY
                    ),
                    ft.Container(width=Spacing.MD),

                    # 左侧操作组 - 精美化
                    ft.Container(
                        content=ft.Row([
                            self._create_toolbar_button(
                                ft.Icons.SEARCH,
                                self._["search"],
                                self.search_on_click
                            ),
                            self._create_toolbar_button(
                                ft.Icons.ADD,
                                self._["add_record"],
                                self.add_recording_on_click,
                                is_primary=True
                            ),
                            self._create_toolbar_button(
                                ft.Icons.REFRESH,
                                self._["refresh"],
                                self.refresh_cards_on_click
                            ),
                        ], spacing=4),
                        padding=ft.padding.symmetric(horizontal=8, vertical=6),
                        bgcolor=ft.colors.with_opacity(0.05, ft.colors.BLACK) if not is_dark else ft.colors.with_opacity(0.08, ft.colors.WHITE),
                        border_radius=BorderRadius.LARGE,
                    ),
                    ft.Container(expand=True),

                    # 视图切换
                    ft.IconButton(
                        icon=ft.Icons.GRID_VIEW_ROUNDED if self.is_grid_view else ft.Icons.VIEW_LIST_ROUNDED,
                        tooltip=self._["toggle_view"],
                        on_click=self.toggle_view_mode,
                        style=ft.ButtonStyle(
                            bgcolor=ft.colors.with_opacity(0.05, ft.colors.BLACK) if not is_dark else ft.colors.with_opacity(0.08, ft.colors.WHITE),
                            padding=10
                        )
                    ),

                    ft.Container(width=Spacing.SM),

                    # 批量操作组 - 精美化
                    ft.Container(
                        content=ft.Row([
                            ft.Container(
                                content=ft.Text(
                                    self._["operations"],
                                    size=12,
                                    color=Win11Colors.TEXT_SECONDARY
                                ),
                                padding=ft.padding.symmetric(horizontal=8, vertical=4)
                            ),
                            self._create_toolbar_button(
                                ft.Icons.PLAY_ARROW_ROUNDED,
                                self._["batch_start"],
                                self.start_monitor_recordings_on_click,
                                icon_color=Win11Colors.SUCCESS
                            ),
                            self._create_toolbar_button(
                                ft.Icons.STOP_ROUNDED,
                                self._["batch_stop"],
                                self.stop_monitor_recordings_on_click,
                                icon_color=Win11Colors.WARNING
                            ),
                            self._create_toolbar_button(
                                ft.Icons.DELETE_SWEEP_ROUNDED,
                                self._["batch_delete"],
                                self.delete_monitor_recordings_on_click,
                                icon_color=Win11Colors.ERROR
                            ),
                        ], spacing=2),
                        padding=ft.padding.symmetric(horizontal=10, vertical=6),
                        bgcolor=ft.colors.with_opacity(0.03, ft.colors.BLACK) if not is_dark else ft.colors.with_opacity(0.06, ft.colors.WHITE),
                        border_radius=BorderRadius.LARGE,
                    )
                ],
                alignment=ft.MainAxisAlignment.START,
                wrap=True,
                run_spacing=Spacing.SM,
            ),
            padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
        )

    def _create_toolbar_button(self, icon, tooltip, on_click, is_primary=False, icon_color=None):
        """创建工具栏按钮"""
        color = Win11Colors.PRIMARY if is_primary else (icon_color or Win11Colors.TEXT_PRIMARY)

        return ft.IconButton(
            icon=icon,
            tooltip=tooltip,
            on_click=on_click,
            icon_size=20,
            style=ft.ButtonStyle(
                color=color,
                padding=8,
                bgcolor=ft.colors.with_opacity(0.1, color) if is_primary else None,
            )
        )

    def _create_filter_chips_area(self):
        """使用 Chip 组件的筛选区 - 增强版"""
        def on_filter_click(e):
            self.current_filter = e.control.data
            self.page.run_task(self.apply_filter)

        filters = [
            ("all", self._["filter_all"]),
            ("recording", self._["filter_recording"]),
            ("living", self._["filter_living"]),
            ("offline", self._["filter_offline"]),
            ("error", self._["filter_error"]),
            ("stopped", self._["filter_stopped"]),
        ]

        chips = []
        for key, label in filters:
            is_selected = (self.current_filter == key)
            chips.append(
                ft.Chip(
                    label=ft.Text(label),
                    selected=is_selected,
                    on_click=on_filter_click,
                    data=key,
                    check_color=ft.colors.WHITE,
                    leading=ft.Icon(ft.Icons.CHECK) if is_selected else None,
                )
            )

        # 平台筛选下拉框
        platforms = {}
        for recording in self.app.record_manager.recordings:
            if recording.platform and recording.platform_key:
                platforms[recording.platform_key] = recording.platform

        platform_options = [ft.dropdown.Option(key="all", text=self._["filter_all"])]
        for key, name in platforms.items():
            platform_options.append(ft.dropdown.Option(key=key, text=name))

        platform_dropdown = ft.Dropdown(
            options=platform_options,
            value=self.current_platform_filter,
            on_change=self.on_platform_dropdown_change,
            width=160,
            text_size=13,
            content_padding=12,
            border_radius=BorderRadius.SMALL,
            dense=True,
            prefix_icon=ft.Icons.FILTER_LIST,
            hint_text=self._["platform_filter"],
            border_color=Win11Colors.BORDER,
        )

        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Column([
                        ft.Text("筛选", size=12, color=Win11Colors.TEXT_SECONDARY, weight=ft.FontWeight.W_500),
                        ft.Row(chips, spacing=8, wrap=True),
                    ], spacing=Spacing.XS, expand=True),
                    ft.Container(width=Spacing.MD),
                    ft.Column([
                        ft.Text("平台", size=12, color=Win11Colors.TEXT_SECONDARY, weight=ft.FontWeight.W_500),
                        platform_dropdown,
                    ], spacing=Spacing.XS),
                ],
                vertical_alignment=ft.CrossAxisAlignment.START,
                wrap=True,
                run_spacing=Spacing.SM,
            ),
            padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
        )

    def _refresh_filter_chips_area(self):
        self.filter_chips_area = self._create_filter_chips_area()
        if self.layout and len(self.layout.controls) > 2:
            self.layout.controls[2] = self.filter_chips_area
            self.layout.update()

    def refresh_recording_empty_state(self):
        if not self.empty_state:
            return

        controls = getattr(self.recording_card_area.content, "controls", []) or []
        visible_count = sum(1 for control in controls if getattr(control, "visible", True))
        self.empty_state.visible = visible_count == 0
        try:
            self.empty_state.update()
        except Exception:
            pass

    async def apply_filter(self):
        self._refresh_filter_chips_area()

        cards_obj = self.app.record_card_manager.cards_obj
        recordings = self.app.record_manager.recordings

        for recording in recordings:
            card_info = cards_obj.get(recording.rec_id)
            if not card_info:
                continue
            status_visible = RecordingFilters.get_status_filter_result(recording, self.current_filter)
            platform_visible = RecordingFilters.get_platform_filter_result(recording, self.current_platform_filter)
            card_info["card"].visible = status_visible and platform_visible

        self.refresh_recording_empty_state()
        total_cards = len(getattr(self.recording_card_area.content, "controls", []) or [])
        visible_cards = sum(
            1 for card in getattr(self.recording_card_area.content, "controls", []) or []
            if getattr(card, "visible", True)
        )
        logger.info(
            f"Recordings page filter applied: total={total_cards} "
            f"visible={visible_cards} filter={self.current_filter} "
            f"platform={self.current_platform_filter}"
        )
        self.recording_card_area.update()

    def _create_content_area(self):
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Container(
                        content=self.loading_indicator,
                        alignment=ft.alignment.center
                    ),
                    self.empty_state,
                    self.recording_card_area,
                ],
                spacing=Spacing.SM,
                expand=True
            ),
            expand=True,
            padding=ft.padding.all(Spacing.MD)
        )

    # ------------------ 以下逻辑代码保持不变 ------------------

    async def filter_all_on_click(self, _):
        self.current_filter = "all"; await self.apply_filter()
    async def filter_recording_on_click(self, _):
        self.current_filter = "recording"; await self.apply_filter()
    async def filter_living_on_click(self, _):
        self.current_filter = "living"; await self.apply_filter()
    async def filter_error_on_click(self, _):
        self.current_filter = "error"; await self.apply_filter()
    async def filter_offline_on_click(self, _):
        self.current_filter = "offline"; await self.apply_filter()
    async def filter_stopped_on_click(self, _):
        self.current_filter = "stopped"; await self.apply_filter()

    async def reset_cards_visibility(self):
        cards_obj = self.app.record_card_manager.cards_obj
        for card_info in cards_obj.values():
            if not card_info["card"].visible:
                card_info["card"].visible = True; card_info["card"].update()

    async def filter_recordings(self, query):
        recordings = self.app.record_manager.recordings
        cards_obj = self.app.record_card_manager.cards_obj
        if not query.strip():
            await self.apply_filter(); return {}
        else:
            lower_query = query.strip().lower()
            search_ids = {
                rec.rec_id for rec in recordings
                if lower_query in str(rec.to_dict()).lower() or lower_query in rec.display_title
            }
            filtered_ids = set()
            for rec_id in search_ids:
                recording = self.app.record_manager.find_recording_by_id(rec_id)
                if not recording: continue
                if RecordingFilters.should_show_recording(self.current_filter, self.current_platform_filter, recording):
                    filtered_ids.add(rec_id)
            for card_info in cards_obj.values():
                card_info["card"].visible = card_info["card"].key in filtered_ids
                card_info["card"].update()
            self.refresh_recording_empty_state()
            if not filtered_ids:
                await self.app.snack_bar.show_snack_bar(self._["not_search_result"], duration=2000)
            return filtered_ids

    async def add_record_cards(self):
        self.loading_indicator.visible = True; self.loading_indicator.update()
        cards_to_create = []
        existing_cards = []
        for recording in self.app.record_manager.recordings:
            if recording.rec_id not in self.app.record_card_manager.cards_obj:
                cards_to_create.append(recording)
            else:
                existing_card = self.app.record_card_manager.cards_obj[recording.rec_id]["card"]
                existing_card.visible = True; existing_cards.append(existing_card)

        async def create_card_with_time_range(_recording: Recording):
            _card = await self.app.record_card_manager.create_card(_recording)
            _recording.scheduled_time_range = await self.app.record_manager.get_scheduled_time_range(
                _recording.scheduled_start_time, _recording.monitor_hours
            )
            return _card, _recording

        # 先添加现有卡片
        if existing_cards:
            for card in existing_cards:
                self.recording_card_area.content.controls.append(card)

        # 再创建并添加新卡片
        if cards_to_create:
            results = await asyncio.gather(*[create_card_with_time_range(recording) for recording in cards_to_create])
            for card, recording in results:
                self.recording_card_area.content.controls.append(card)
                self.app.record_card_manager.cards_obj[recording.rec_id]["card"] = card

        logger.info(
            f"Recordings page cards prepared: existing={len(existing_cards)} "
            f"new={len(cards_to_create)} "
            f"total={len(getattr(self.recording_card_area.content, 'controls', []) or [])}"
        )
        self.loading_indicator.visible = False; self.loading_indicator.update()
        self.refresh_recording_empty_state()
        self.recording_card_area.update()
        if not RecordingManager.is_periodic_task_running():
            self.page.run_task(self.app.record_manager.setup_periodic_live_check, self.app.record_manager.loop_time_seconds)
        await self.apply_filter()

    async def show_all_cards(self):
        cards_obj = self.app.record_card_manager.cards_obj
        for card in cards_obj.values(): card["card"].visible = True
        self.recording_card_area.update()
        await self.apply_filter()

    async def add_recording(self, recordings_info):
        user_config = self.app.settings.user_config
        logger.info(f"Add items: {len(recordings_info)}")
        new_recordings = []
        for recording_info in recordings_info:
            if recording_info.get("record_format"):
                recording = Recording(
                    rec_id=str(uuid.uuid4()), url=recording_info["url"], streamer_name=recording_info["streamer_name"],
                    quality=recording_info["quality"], record_format=recording_info["record_format"],
                    segment_record=recording_info["segment_record"], segment_time=recording_info["segment_time"],
                    monitor_status=recording_info["monitor_status"], scheduled_recording=recording_info["scheduled_recording"],
                    scheduled_start_time=recording_info["scheduled_start_time"], monitor_hours=recording_info["monitor_hours"],
                    recording_dir=recording_info["recording_dir"], enabled_message_push=recording_info["enabled_message_push"],
                    only_notify_no_record=recording_info["only_notify_no_record"], flv_use_direct_download=recording_info["flv_use_direct_download"],
                    streamer_page_url=recording_info.get("streamer_page_url"),
                )
            else:
                recording = Recording(
                    rec_id=str(uuid.uuid4()), url=recording_info["url"], streamer_name=recording_info["streamer_name"],
                    quality=recording_info["quality"], record_format=user_config.get("video_format", "TS"),
                    segment_record=user_config.get("segmented_recording_enabled", False),
                    segment_time=user_config.get("video_segment_time", "1800"), monitor_status=True,
                    scheduled_recording=user_config.get("scheduled_recording", False), scheduled_start_time=user_config.get("scheduled_start_time"),
                    monitor_hours=user_config.get("monitor_hours"), recording_dir=None, enabled_message_push=False,
                    only_notify_no_record=user_config.get("only_notify_no_record"), flv_use_direct_download=user_config.get("flv_use_direct_download"),
                    streamer_page_url=recording_info.get("streamer_page_url"),
                )
            platform, platform_key = get_platform_info(recording.url)
            if platform and platform_key: recording.platform = platform; recording.platform_key = platform_key
            recording.loop_time_seconds = int(user_config.get("loop_time_seconds", 300))
            recording.update_title(self._[recording.quality])
            await self.app.record_manager.add_recording(recording)
            new_recordings.append(recording)

        if new_recordings:
            async def create_card_with_time_range(rec):
                _card = await self.app.record_card_manager.create_card(rec)
                rec.scheduled_time_range = await self.app.record_manager.get_scheduled_time_range(rec.scheduled_start_time, rec.monitor_hours)
                return _card, rec
            results = await asyncio.gather(*[create_card_with_time_range(rec) for rec in new_recordings])
            for card, recording in results:
                self.recording_card_area.content.controls.append(card)
                self.app.record_card_manager.cards_obj[recording.rec_id]["card"] = card
            self.app.page.pubsub.send_others_on_topic("add", recording)
            self.recording_card_area.update()
            self.refresh_recording_empty_state()
            self._refresh_filter_chips_area()
            await self.app.snack_bar.show_snack_bar(self._["add_recording_success_tip"], bgcolor=Win11Colors.SUCCESS)

    async def search_on_click(self, _e):
        search_dialog = SearchDialog(recordings_page=self)
        search_dialog.open = True; self.app.dialog_area.content = search_dialog; self.app.dialog_area.update()
    async def add_recording_on_click(self, _e):
        if not self.app.ensure_can_record(): return
        await self.add_recording_dialog.show_dialog()
    async def refresh_cards_on_click(self, _e):
        self.loading_indicator.visible = True; self.loading_indicator.update()
        cards_obj = self.app.record_card_manager.cards_obj; recordings = self.app.record_manager.recordings
        selected_cards = self.app.record_card_manager.selected_cards; new_ids = {rec.rec_id for rec in recordings}
        to_remove = []
        for card_id, card in cards_obj.items():
            if card_id not in new_ids: to_remove.append(card); continue
            if card_id in selected_cards: selected_cards[card_id].selected = False; card["card"].content.bgcolor = None; card["card"].update()
        for card in to_remove:
            card_key = card["card"].key
            cards_obj.pop(card_key, None)
            if card["card"] in self.recording_card_area.content.controls:
                self.recording_card_area.content.controls.remove(card["card"])
        await self.show_all_cards();
        self._refresh_filter_chips_area()
        self.loading_indicator.visible = False; self.loading_indicator.update()
        await self.app.snack_bar.show_snack_bar(self._["refresh_success_tip"], bgcolor=Win11Colors.SUCCESS)

    async def start_monitor_recordings_on_click(self, _):
        if not self.app.ensure_can_record(): return
        await self.app.record_manager.check_free_space()
        if self.app.recording_enabled:
            await self.app.snack_bar.show_snack_bar("正在批量启动监控，请稍候...", duration=1200)
            await self.app.record_manager.start_monitor_recordings()
            await self.app.snack_bar.show_snack_bar(self._["start_recording_success_tip"], bgcolor=Win11Colors.SUCCESS)
    async def stop_monitor_recordings_on_click(self, _):
        await self.app.record_manager.stop_monitor_recordings(); await self.app.snack_bar.show_snack_bar(self._["stop_recording_success_tip"])
    async def delete_monitor_recordings_on_click(self, _):
        selected_recordings = await self.app.record_manager.get_selected_recordings()
        tips = self._["batch_delete_confirm_tip"] if selected_recordings else self._["clear_all_confirm_tip"]
        async def confirm_dlg(_):
            if selected_recordings: await self.app.record_manager.stop_monitor_recordings(selected_recordings); await self.app.record_manager.delete_recording_cards(selected_recordings)
            else: await self.app.record_manager.stop_monitor_recordings(self.app.record_manager.recordings); await self.app.record_manager.clear_all_recordings(); await self.delete_all_recording_cards(); self.app.page.pubsub.send_others_on_topic("delete_all", None)
            self._refresh_filter_chips_area()
            self.recording_card_area.update(); await self.app.snack_bar.show_snack_bar(self._["delete_recording_success_tip"], bgcolor=Win11Colors.SUCCESS, duration=2000); await close_dialog(None)
        async def close_dialog(_): batch_delete_alert_dialog.open = False; batch_delete_alert_dialog.update()
        batch_delete_alert_dialog = ft.AlertDialog(title=ft.Text(self._["confirm"]), content=ft.Text(tips), actions=[ft.TextButton(text=self._["cancel"], on_click=close_dialog), ft.TextButton(text=self._["sure"], on_click=confirm_dlg)], actions_alignment=ft.MainAxisAlignment.END, modal=False)
        batch_delete_alert_dialog.open = True; self.app.dialog_area.content = batch_delete_alert_dialog; self.page.update()

    async def delete_all_recording_cards(self):
        self.recording_card_area.content.controls.clear(); self.recording_card_area.update(); self.app.record_card_manager.cards_obj = {}; self.current_platform_filter = "all"
        self.refresh_recording_empty_state()
        self._refresh_filter_chips_area()
    async def subscribe_del_all_cards(self, *_): await self.delete_all_recording_cards()
    async def subscribe_add_cards(self, _, recording: Recording):
        self.loading_indicator.visible = True; self.loading_indicator.update()
        if recording.rec_id not in self.app.record_card_manager.cards_obj:
            card = await self.app.record_card_manager.create_card(recording, subscribe_add_cards=True)
            recording.scheduled_time_range = await self.app.record_manager.get_scheduled_time_range(recording.scheduled_start_time, recording.monitor_hours)
            self.recording_card_area.content.controls.append(card); self.app.record_card_manager.cards_obj[recording.rec_id]["card"] = card
            self.loading_indicator.visible = False; self.loading_indicator.update(); self.recording_card_area.update()
            self.refresh_recording_empty_state()
            self._refresh_filter_chips_area()
    async def update_grid_layout(self, _): self.page.run_task(self.recalculate_grid_columns)
    async def recalculate_grid_columns(self):
        if not self.is_grid_view: return
        runs_count, child_aspect_ratio = self._get_grid_layout_metrics()
        if isinstance(self.recording_card_area.content, ft.GridView):
            grid_view = self.recording_card_area.content; grid_view.runs_count = runs_count; grid_view.child_aspect_ratio = child_aspect_ratio
            if self.app.is_mobile: grid_view.spacing = 5; grid_view.run_spacing = 5
            grid_view.update()
    async def on_keyboard(self, e: ft.KeyboardEvent):
        if e.alt and e.key == "H": self.app.dialog_area.content = HelpDialog(self.app); self.app.dialog_area.content.open = True; self.app.dialog_area.update()
        if self.app.current_page == self:
            if e.ctrl and e.key == "F": self.page.run_task(self.search_on_click, e)
            elif e.ctrl and e.key == "R": self.page.run_task(self.refresh_cards_on_click, e)
            elif e.alt and e.key == "N": self.page.run_task(self.add_recording_on_click, e)
            elif e.alt and e.key == "B": self.page.run_task(self.start_monitor_recordings_on_click, e)
            elif e.alt and e.key == "P": self.page.run_task(self.stop_monitor_recordings_on_click, e)
            elif e.alt and e.key == "D": self.page.run_task(self.delete_monitor_recordings_on_click, e)
    def on_platform_dropdown_change(self, e): self.current_platform_filter = e.control.value; self.page.run_task(self.apply_filter)
