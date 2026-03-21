from ...messages import desktop_notify


class RecordingServiceContext:
    """Narrow service surface shared by recording executors."""

    def __init__(self, app, record_manager):
        self.app = app
        self.record_manager = record_manager
        self.settings = app.settings
        self.runtime = getattr(app, "record_runtime", None)
        self.subprocess_start_info = app.subprocess_start_up_info

    def add_language_observer(self, observer) -> None:
        self.app.language_manager.add_observer(observer)

    def get_language(self) -> dict:
        return self.app.language_manager.language

    def schedule_persist_recordings(self):
        return self.runtime.schedule(self.record_manager.persist_recordings)

    def get_active_recorder(self, rec_id: str):
        return self.record_manager.active_recorders.get(rec_id)

    def set_active_recorder(self, rec_id: str, recorder) -> None:
        self.record_manager.active_recorders[rec_id] = recorder

    def remove_active_recorder(self, rec_id: str):
        return self.record_manager.active_recorders.pop(rec_id, None)

    def stop_recording(self, recording, manually_stopped: bool = True) -> None:
        self.record_manager.stop_recording(recording, manually_stopped=manually_stopped)

    def schedule_check_if_live(self, recording):
        return self.runtime.schedule(self.record_manager.check_if_live, recording)

    def add_process(self, process) -> None:
        self.app.add_ffmpeg_process(process)

    @property
    def recording_enabled(self) -> bool:
        return self.app.recording_enabled

    @property
    def tray_icon_path(self) -> str:
        tray_manager = getattr(self.app, "tray_manager", None)
        return getattr(tray_manager, "icon_path", "") if tray_manager else ""

    def should_push_desktop_notification(self) -> bool:
        return desktop_notify.should_push_notification(self.app)

    def send_desktop_notification(self, title: str, message: str) -> None:
        desktop_notify.send_notification(
            title=title,
            message=message,
            app_icon=self.tray_icon_path
        )
