import flet as ft

from ....messages.message_pusher import MessagePusher
from ....models.recording.recording_status_model import RecordingStatus
from ....models.recording.recording_status_model import RecordingStatus
from ....ui.components.state.recording_card_state import RecordingCardState
from ....core.diagnostics.recording_error_diagnostics import RecordingErrorDiagnostics


class CardDialog(ft.AlertDialog):
    def __init__(self, app, recording):
        self.app = app
        self._ = {}
        self.load()
        super().__init__(
            title=ft.Text(self._["recording_info"]),
            content=self.get_content(recording),
            actions=[
                ft.TextButton(self._["close"], on_click=self.close_panel),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            modal=False,
        )

    def load(self):
        language = self.app.language_manager.language
        for key in ("recording_card", "recording_manager", "base", "video_quality", "recording_dialog"):
            self._.update(language.get(key, {}))

    def get_content(self, recording):
        """Record card information content"""
        anchor_name = recording.streamer_name
        platform_name = recording.platform
        live_link = recording.url
        live_title = recording.live_title or self._["none"]
        record_format = recording.record_format
        quality_info = self._[recording.quality]
        use_proxy = self._["yes"] if recording.use_proxy else self._["no"]
        segment_record_status = self._["enabled"] if recording.segment_record else self._["disabled"]
        segment_time = f"{recording.segment_time}{self._['seconds']}"
        monitor_status = self._["enabled"] if recording.monitor_status else self._["disabled"]
        scheduled_recording_status = self._["enabled"] if recording.scheduled_recording else self._["disabled"]
        scheduled_time_range = recording.scheduled_time_range or self._["none"]
        save_path = recording.recording_dir or self._["no_recording_dir_tip"]
        status_info = RecordingStatus.MONITORING if recording.monitor_status else RecordingStatus.STOPPED_MONITORING
        recording_status_info = self._[recording.status_info or status_info]
        should_push_message = MessagePusher.should_push_message(self.app.settings, recording, message_type='other')
        message_push = self._["enabled"] if should_push_message else self._["disabled"]
        if not should_push_message and recording.enabled_message_push:
            message_push = self._["disabled"] + f' ({self._["not_config_tip"]})'
        only_notify_no_record = self._["enabled"] if recording.only_notify_no_record else self._["disabled"]

        # Build dialog content
        content_items = [
            ft.Text(f"{self._['anchor_name']}: {anchor_name}", size=14, selectable=True),
            ft.Text(f"{self._['platform_name']}: {platform_name}", size=14, selectable=True),
            ft.Text(f"{self._['live_link']}: {live_link}", size=14, selectable=True),
            ft.Text(f"{self._['live_title']}: {live_title}", size=14, selectable=True),
            ft.Text(f"{self._['record_format']}: {record_format}", size=14),
            ft.Text(f"{self._['record_quality']}: {quality_info}", size=14),
            ft.Text(f"{self._['use_proxy']}: {use_proxy}", size=14),
            ft.Text(f"{self._['segment_record']}: {segment_record_status}", size=14),
            ft.Text(f"{self._['segment_time']}: {segment_time}", size=14),
            ft.Text(f"{self._['monitor_status']}: {monitor_status}", size=14),
            ft.Text(f"{self._['scheduled_recording']}: {scheduled_recording_status}", size=14),
            ft.Text(f"{self._['scheduled_time_range']}: {scheduled_time_range}", size=14),
            ft.Text(f"{self._['message_push']}: {message_push}", size=14),
            ft.Text(f"{self._['only_notify_no_record']}: {only_notify_no_record}", size=14),
            ft.Text(f"{self._['save_path']}: {save_path}", size=14, selectable=True),
            ft.Text(f"{self._['recording_status']}: {recording_status_info}", size=14),
        ]

        # Add error details if available
        if recording.status_info in RecordingCardState.ERROR_STATUSES:
            content_items.append(ft.Divider(height=20, color=ft.Colors.RED))
            content_items.append(
                ft.Text(
                    self._.get("recording_error", {}).get("title", "错误详情"),
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.RED
                )
            )

            if recording.error_details:
                error_summary = RecordingErrorDiagnostics.get_error_summary(recording.error_details)
                content_items.append(
                    ft.Text(f"{self._.get('recording_error', {}).get('error_type', '错误类型')}: {error_summary}", size=14)
                )

                if recording.error_details.message:
                    content_items.append(
                        ft.Text(f"{self._.get('recording_error', {}).get('error_details', '错误详情')}: {recording.error_details.message}", size=14)
                    )

                if recording.error_details.technical_details:
                    content_items.append(
                        ft.Text(
                            f"{self._.get('recording_error', {}).get('technical_details', '技术详情')}: {recording.error_details.technical_details}",
                            size=12,
                            color=ft.Colors.GREY,
                            selectable=True
                        )
                    )

                if recording.error_details.troubleshooting_hint:
                    content_items.append(ft.Divider(height=10))
                    content_items.append(
                        ft.Text(
                            f"{self._.get('recording_error', {}).get('troubleshooting', '故障排除')}:",
                            size=14,
                            weight=ft.FontWeight.BOLD
                        )
                    )
                    content_items.append(
                        ft.Text(
                            recording.error_details.troubleshooting_hint,
                            size=13,
                            color=ft.Colors.BLUE
                        )
                    )

        dialog_content = ft.Column(
            content_items,
            spacing=8,
            scroll=ft.ScrollMode.AUTO,
        )
        return dialog_content

    def close_panel(self, _):
        self.open = False
        self.update()
