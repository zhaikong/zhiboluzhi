import asyncio
from collections import defaultdict
from datetime import datetime, timedelta

from ...messages import desktop_notify, message_pusher
from ...models.recording.recording_model import Recording
from ...models.recording.recording_status_model import RecordingStatus
from ...models.recording.recording_error_model import RecordingErrorDetail, RecordingErrorType
from ...utils import utils
from ...utils.logger import logger
from ..platforms.platform_handlers import get_platform_info
from ..runtime.process_manager import BackgroundService
from .recording_runtime import NullRecordingRuntime
from .recording_service_context import RecordingServiceContext
from .stream_manager import LiveStreamRecorder


class GlobalRecordingState:
    recordings = []
    lock = None

    @classmethod
    def get_lock(cls):
        """获取或创建异步锁"""
        if cls.lock is None:
            cls.lock = asyncio.Lock()
        return cls.lock


class RecordingManager:
    def __init__(self, app):
        self.app = app
        self.settings = app.settings
        self.config_manager = app.config_manager
        self.runtime = getattr(app, "record_runtime", None) or NullRecordingRuntime()
        self.service_context = RecordingServiceContext(app, self)
        self.periodic_task_started = False
        self.periodic_task = None
        self.loop_time_seconds = None
        self.last_disk_snapshot = {}
        self.app.language_manager.add_observer(self)
        self.load_recordings()
        self._ = {}
        self.load()
        self.initialize_dynamic_state()
        self.recover_runtime_state()
        max_concurrent = int(self.settings.user_config.get("platform_max_concurrent_requests", 3))
        self.platform_semaphores = defaultdict(lambda: asyncio.Semaphore(max_concurrent))
        self.active_recorders = {}

    @property
    def recordings(self):
        return GlobalRecordingState.recordings

    @recordings.setter
    def recordings(self, value):
        raise AttributeError("Please use add_recording/update_recording methods to modify data")

    def load(self):
        language = self.app.language_manager.language
        for key in ("recording_manager", "video_quality"):
            self._.update(language.get(key, {}))

    def load_recordings(self):
        """Load recordings from a JSON file into objects."""
        recordings_data = self.app.config_manager.load_recordings_config()
        if not GlobalRecordingState.recordings:
            GlobalRecordingState.recordings = [Recording.from_dict(rec) for rec in recordings_data]
        logger.info(f"Live Recordings: Loaded {len(self.recordings)} items")

    def initialize_dynamic_state(self):
        """Initialize dynamic state for all recordings."""
        loop_time_seconds = self.settings.user_config.get("loop_time_seconds")
        self.loop_time_seconds = int(loop_time_seconds or 300)
        for recording in self.recordings:
            recording.loop_time_seconds = self.loop_time_seconds
            recording.update_title(self._[recording.quality])
            recording.showed_checking_status = True

    async def add_recording(self, recording):
        async with GlobalRecordingState.get_lock():
            GlobalRecordingState.recordings.append(recording)
            await self.persist_recordings()

    async def remove_recording(self, recording: Recording):
        async with GlobalRecordingState.get_lock():
            GlobalRecordingState.recordings.remove(recording)
            await self.persist_recordings()

    async def clear_all_recordings(self):
        async with GlobalRecordingState.get_lock():
            GlobalRecordingState.recordings.clear()
            await self.persist_recordings()

    async def persist_recordings(self):
        """Persist recordings to a JSON file."""
        data_to_save = [rec.to_dict() for rec in self.recordings]
        await self.config_manager.save_recordings_config(data_to_save)
        await self.persist_runtime_state()

    async def update_recording_card(self, recording: Recording, updated_info: dict):
        """Update an existing recording object and persist changes to a JSON file."""
        if recording:
            recording.update(updated_info)
            self.runtime.schedule(self.persist_recordings)

    def _visible_recordings(self, recordings: list[Recording]) -> list[Recording]:
        return [recording for recording in recordings if self.runtime.is_recording_visible(recording)]

    async def _sync_recording_ui(self, recording: Recording, publish: bool = True):
        await self.runtime.update_card(recording)
        if publish:
            self.runtime.publish_recording_update(recording)
        await self.persist_runtime_state()

    def recover_runtime_state(self):
        runtime_state = self.config_manager.load_recording_runtime_state_config()
        recordings_state = runtime_state.get("recordings", {})
        recovered_count = 0

        for recording in self.recordings:
            saved_state = recordings_state.get(recording.rec_id, {})
            previous_status = saved_state.get("status_info")
            was_interrupted = (
                saved_state.get("is_recording")
                or saved_state.get("is_checking")
                or previous_status in {
                    RecordingStatus.RECORDING,
                    RecordingStatus.PREPARING_RECORDING,
                    RecordingStatus.STATUS_CHECKING,
                }
            )

            if not was_interrupted:
                continue

            recording.is_recording = False
            recording.is_live = False
            recording.is_checking = False
            recording.showed_checking_status = False
            recording.start_time = None
            recording.force_stop = False
            recording.stop_requested = False
            recording.stopping_in_progress = False
            recording.record_url = None
            recording.status_info = (
                RecordingStatus.MONITORING if recording.monitor_status else RecordingStatus.STOPPED_MONITORING
            )
            recording.error_details = RecordingErrorDetail.create_unknown_error(
                message="检测到上次运行未正常收尾，任务已恢复为监控状态",
                details=f"Recovered from runtime snapshot, previous_status={previous_status}"
            )
            recovered_count += 1

        if recovered_count:
            logger.warning(f"Recovered {recovered_count} recordings from interrupted runtime state")

    def _build_runtime_state(self) -> dict:
        return {
            "updated_at": datetime.now().isoformat(),
            "storage": self.last_disk_snapshot,
            "recordings": {
                recording.rec_id: {
                    "rec_id": recording.rec_id,
                    "url": recording.url,
                    "streamer_name": recording.streamer_name,
                    "status_info": recording.status_info,
                    "is_live": recording.is_live,
                    "is_recording": recording.is_recording,
                    "is_checking": recording.is_checking,
                    "monitor_status": recording.monitor_status,
                    "recording_dir": recording.recording_dir,
                    "last_error": recording.error_details.to_dict() if recording.error_details else None,
                }
                for recording in self.recordings
            }
        }

    async def persist_runtime_state(self):
        await self.config_manager.save_recording_runtime_state_config(self._build_runtime_state())

    @staticmethod
    def _create_stream_error_detail(recording: Recording, platform_key: str | None, stream_error):
        if isinstance(stream_error, utils.StreamFetchError):
            # Douyin "risk control" is usually resolved by providing cookies or waiting for cooldown.
            # Prefer a user-facing hint that points to cookies rather than a generic fetch failure.
            if (platform_key or "").lower() == "douyin":
                msg = (stream_error.error_message or "").lower()
                if "risk control" in msg or "风控" in msg or "captcha" in msg or "安全验证" in msg:
                    return RecordingErrorDetail.create_stream_auth_required("douyin", recording.url)
            if stream_error.error_type == "rate_limited":
                return RecordingErrorDetail.create_stream_rate_limited(platform_key or "unknown")
            if stream_error.error_type == "auth_required":
                return RecordingErrorDetail.create_stream_auth_required(platform_key or "unknown", recording.url)
            if stream_error.error_type == "geo_blocked":
                return RecordingErrorDetail.create_stream_geo_blocked(recording.url)
            if stream_error.error_type == "offline":
                return RecordingErrorDetail.create_stream_offline(recording.url, platform_key)
            return RecordingErrorDetail.create_stream_fetch_failed(
                url=recording.url,
                platform=platform_key,
                details=stream_error.error_message
            )

        return RecordingErrorDetail.create_stream_fetch_failed(
            url=recording.url,
            platform=platform_key,
            details="No stream data returned or anchor name missing"
        )

    @staticmethod
    async def _update_recording(
            recording: Recording, monitor_status: bool, display_title: str, status_info: str, selected: bool
    ):
        attrs_update = {
            "monitor_status": monitor_status,
            "display_title": display_title,
            "status_info": status_info,
            "selected": selected,
        }
        for attr, value in attrs_update.items():
            setattr(recording, attr, value)

    async def start_monitor_recording(self, recording: Recording, auto_save: bool = True):
        """
        Start monitoring a single recording if it is not already being monitored.
        """
        if not recording.monitor_status:
            recording.is_checking = True
            recording.is_live = False
            recording.showed_checking_status = False
            await self._update_recording(
                recording=recording,
                monitor_status=True,
                display_title=recording.title,
                status_info=RecordingStatus.STATUS_CHECKING,
                selected=False,
            )

            self.runtime.publish_recording_update(recording)
            self.runtime.schedule(self.check_if_live, recording)

            if auto_save:
                self.runtime.schedule(self.persist_recordings)

    async def stop_monitor_recording(self, recording: Recording, auto_save: bool = True):
        """
        Stop monitoring a single recording if it is currently being monitored.
        """
        if recording.monitor_status:
            recording.is_checking = False
            recording.is_live = False
            recording.showed_checking_status = False
            await self._update_recording(
                recording=recording,
                monitor_status=False,
                display_title=f"[{self._['monitor_stopped']}] {recording.title}",
                status_info=RecordingStatus.STOPPED_MONITORING,
                selected=False,
            )
            self.stop_recording(recording, manually_stopped=True)
            self.runtime.publish_recording_update(recording)
            if auto_save:
                self.runtime.schedule(self.persist_recordings)

    async def start_monitor_recordings(self):
        """
        Start monitoring multiple recordings based on user selection or all recordings if none are selected.

        使用并发控制提升批量操作性能
        """
        selected_recordings = await self.get_selected_recordings()
        pre_start_monitor_recordings = selected_recordings if selected_recordings else self.recordings
        recordings_to_start = self._visible_recordings(pre_start_monitor_recordings)

        if not recordings_to_start:
            logger.info("No recordings to start")
            return

        # 并发执行启动操作
        start_tasks = []
        for recording in recordings_to_start:
            task = asyncio.create_task(
                self.start_monitor_recording(recording, auto_save=False)
            )
            start_tasks.append(task)

        # 等待所有启动操作完成
        if start_tasks:
            await asyncio.gather(*start_tasks, return_exceptions=True)

        # 批量更新UI
        update_tasks = []
        for recording in recordings_to_start:
            task = asyncio.create_task(
                self.runtime.update_card(recording)
            )
            update_tasks.append(task)

        if update_tasks:
            await asyncio.gather(*update_tasks, return_exceptions=True)

        # 持久化保存
        await self.persist_recordings()

        logger.info(f"Batch Start Monitor Recordings: {[i.rec_id for i in recordings_to_start]}")

    async def stop_monitor_recordings(self, selected_recordings: list[Recording | None] | None = None):
        """
        Stop monitoring multiple recordings based on user selection or all recordings if none are selected.

        使用并发控制提升批量操作性能
        """
        if not selected_recordings:
            selected_recordings = await self.get_selected_recordings()

        pre_stop_monitor_recordings = selected_recordings if selected_recordings else self.recordings
        recordings_to_stop = self._visible_recordings(pre_stop_monitor_recordings)

        if not recordings_to_stop:
            logger.info("No recordings to stop")
            return

        # 并发执行停止操作（使用asyncio.gather）
        stop_tasks = []
        for recording in recordings_to_stop:
            # 创建异步任务，不等待完成
            task = asyncio.create_task(
                self.stop_monitor_recording(recording, auto_save=False)
            )
            stop_tasks.append(task)

        # 等待所有停止操作完成
        if stop_tasks:
            await asyncio.gather(*stop_tasks, return_exceptions=True)

        # 批量更新UI（只更新一次）
        update_tasks = []
        for recording in recordings_to_stop:
            task = asyncio.create_task(
                self.runtime.update_card(recording)
            )
            update_tasks.append(task)

        if update_tasks:
            await asyncio.gather(*update_tasks, return_exceptions=True)

        # 持久化保存（只保存一次）
        await self.persist_recordings()

        logger.info(f"Batch Stop Monitor Recordings: {[i.rec_id for i in recordings_to_stop]}")

    async def get_selected_recordings(self):
        return [recording for recording in self.recordings if recording.selected]

    async def remove_recordings(self, recordings: list[Recording]):
        """Remove a recording from the list and update the JSON file."""
        for recording in recordings:
            if recording in self.recordings:
                await self.remove_recording(recording)
                logger.info(f"Delete Items: {recording.rec_id}-{recording.streamer_name}")

    def find_recording_by_id(self, rec_id: str):
        """Find a recording by its ID (hash of dict representation)."""
        for rec in self.recordings:
            if rec.rec_id == rec_id:
                return rec
        return None

    async def check_all_live_status(self):
        """Check the live status of all recordings and update their display titles."""
        for recording in self.recordings:
            if recording.monitor_status and not recording.is_recording:
                is_exceeded = utils.is_time_interval_exceeded(recording.detection_time, recording.loop_time_seconds)
                if not recording.detection_time or is_exceeded:
                    self.runtime.schedule(self.check_if_live, recording)

    _periodic_task_running = False

    @classmethod
    def is_periodic_task_running(cls):
        return cls._periodic_task_running

    @classmethod
    def set_periodic_task_running(cls, value=True):
        cls._periodic_task_running = value

    async def setup_periodic_live_check(self, interval: int = 180):
        """Set up a periodic task to check live status."""

        async def periodic_check():
            logger.info("Starting periodic live check background task")
            cleanup_counter = 0
            cleanup_interval = 1800 // interval  # 每30分钟清理一次 (1800秒 / interval秒)

            try:
                while RecordingManager.is_periodic_task_running():
                    immediate_check_on_startup = self.app.settings.user_config.get("check_live_on_browser_refresh", True)
                    if immediate_check_on_startup:
                        await asyncio.sleep(interval)
                    await self.check_free_space()
                    if self.app.recording_enabled:
                        await self.check_all_live_status()

                    # 定期资源清理（每30分钟）
                    cleanup_counter += 1
                    if cleanup_counter >= cleanup_interval:
                        await self.cleanup_resources()
                        cleanup_counter = 0

                    if not immediate_check_on_startup:
                        await asyncio.sleep(interval)
            except asyncio.CancelledError:
                logger.info("Periodic live check task cancelled")
                raise
            finally:
                RecordingManager.set_periodic_task_running(False)
                self.periodic_task_started = False
                self.periodic_task = None

        if not RecordingManager.is_periodic_task_running():
            RecordingManager.set_periodic_task_running(True)
            self.periodic_task_started = True
            logger.info(f"Initializing periodic live check task with interval: {interval}s")
            self.periodic_task = asyncio.create_task(periodic_check())
        else:
            logger.info("Periodic live check task already running globally, skipping initialization")

    async def stop_periodic_live_check(self):
        RecordingManager.set_periodic_task_running(False)
        task = self.periodic_task
        self.periodic_task = None
        self.periodic_task_started = False
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def check_if_live(self, recording: Recording):
        """Check if the live stream is available, fetch stream data and update is_live status."""

        recording.manually_stopped = False

        # Clear previous error details when starting a new check
        # This ensures we don't get stuck in error state and can retry
        if recording.error_details is not None:
            recording.error_details = None
            logger.debug(f"Cleared previous error details for: {recording.url}")

        if recording.is_recording or recording.stopping_in_progress:
            logger.debug(f"Skip check_if_live because recording is busy: {recording.url}")
            return

        if recording.rec_id in self.active_recorders:
            logger.debug(f"Skip check_if_live because recorder is active: {recording.url}")
            return

        if not recording.monitor_status:
            recording.display_title = f"[{self._['monitor_stopped']}] {recording.title}"
            recording.status_info = RecordingStatus.STOPPED_MONITORING
            recording.is_checking = False
            self.runtime.schedule_update_card(recording)
            return

        recording.detection_time = datetime.now()
        recording.is_checking = True

        if not recording.showed_checking_status:
            recording.status_info = RecordingStatus.STATUS_CHECKING
            recording.showed_checking_status = True
            self.runtime.schedule_update_card(recording)

        if recording.scheduled_recording:
            scheduled_time_range_list = await self.get_scheduled_time_range(
                recording.scheduled_start_time, recording.monitor_hours)
            recording.scheduled_time_range = scheduled_time_range_list
            in_scheduled = False
            for scheduled_time_range in scheduled_time_range_list:
                in_scheduled = utils.is_current_time_within_range(scheduled_time_range)
                if in_scheduled:
                    break

            if not in_scheduled:
                recording.status_info = RecordingStatus.NOT_IN_SCHEDULED_CHECK
                recording.is_live = False
                recording.is_checking = False
                logger.info(f"Skip Detection: {recording.url} not in scheduled check range {scheduled_time_range_list}")
                self.runtime.schedule_update_card(recording)
                return

        recording.status_info = RecordingStatus.STATUS_CHECKING
        platform, platform_key = get_platform_info(recording.url)

        if platform and platform_key and (recording.platform is None or recording.platform_key is None):
            recording.platform = platform
            recording.platform_key = platform_key
            self.runtime.schedule(self.persist_recordings)

        if self.settings.user_config.get("language", "zh_CN") != "zh_CN":
            platform = platform_key

        output_dir = self.settings.get_video_save_path()
        await self.check_free_space(output_dir)
        if not self.app.recording_enabled:
            recording.is_checking = False
            recording.status_info = RecordingStatus.NOT_RECORDING_SPACE
            return
        recording_info = {
            "platform": platform,
            "platform_key": platform_key,
            "live_url": recording.url,
            "output_dir": output_dir,
            "segment_record": recording.segment_record,
            "segment_time": recording.segment_time,
            "save_format": recording.record_format,
            "quality": recording.quality,
        }

        semaphore = self.platform_semaphores[platform_key]
        recorder = LiveStreamRecorder(self.app, recording, recording_info, service_context=self.service_context)
        async with semaphore:
            stream_info = await recorder.fetch_stream()
            logger.info(f"Stream Data: {stream_info}")
        if not stream_info or not stream_info.anchor_name:
            recording.is_checking = False
            if isinstance(stream_info, utils.StreamFetchError) and stream_info.error_type == "offline":
                recording.status_info = RecordingStatus.MONITORING
                recording.error_details = None
                logger.info(f"Stream offline during check, keep monitoring: {recording.url}")
            else:
                logger.error(f"Fetch stream data failed: {recording.url}")
                recording.status_info = RecordingStatus.LIVE_STATUS_CHECK_ERROR
                if not platform:
                    recording.error_details = RecordingErrorDetail.create_stream_not_supported(
                        url=recording.url,
                        platform=platform_key
                    )
                else:
                    recording.error_details = self._create_stream_error_detail(recording, platform_key, stream_info)

            if recording.monitor_status:
                await self._sync_recording_ui(recording)
            return
        if self.settings.user_config.get("remove_emojis"):
            stream_info.anchor_name = utils.clean_name(stream_info.anchor_name, self._["live_room"])

        if stream_info.is_live:
            recording.live_title = stream_info.title
            if recording.streamer_name.strip() == self._["live_room"]:
                recording.streamer_name = stream_info.anchor_name
            recording.title = f"{recording.streamer_name} - {self._[recording.quality]}"
            recording.display_title = f"[{self._['is_live']}] {recording.title}"

            if not recording.is_live:
                recording.is_live = stream_info.is_live
                recording.notified_live_start = False
                recording.notified_live_end = False

                if desktop_notify.should_push_notification(self.app):
                    desktop_notify.send_notification(
                        title=self._["notify"],
                        message=recording.streamer_name + ' | ' + self._["live_recording_started_message"],
                        app_icon=self.app.tray_manager.icon_path
                    )

            msg_manager = message_pusher.MessagePusher(self.settings)
            user_config = self.settings.user_config
            if (msg_manager.should_push_message(self.settings, recording, message_type='start')
                    and not recording.notified_live_start):
                push_content = self._["push_content"]
                begin_push_message_text = user_config.get("custom_stream_start_content")
                if begin_push_message_text:
                    push_content = begin_push_message_text

                push_at = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
                push_content = push_content.replace("[room_name]", recording.streamer_name).replace(
                    "[time]", push_at).replace("[title]", recording.live_title or "None")
                msg_title = user_config.get("custom_notification_title").strip()
                msg_title = msg_title or self._["status_notify"]

                BackgroundService.get_instance().add_task(
                    msg_manager.push_messages_sync, msg_title, push_content
                )
                recording.notified_live_start = True

            if not recording.only_notify_no_record:
                recording.status_info = RecordingStatus.PREPARING_RECORDING
                recording.loop_time_seconds = self.loop_time_seconds
                self.start_update(recording)
                self.runtime.schedule(recorder.start_recording, stream_info)
            else:
                if recording.notified_live_start:
                    notify_loop_time = user_config.get("notify_loop_time")
                    recording.loop_time_seconds = int(notify_loop_time or 600)
                else:
                    recording.loop_time_seconds = self.loop_time_seconds

                recording.cumulative_duration = timedelta()
                recording.last_duration = timedelta()
                recording.status_info = RecordingStatus.LIVE_BROADCASTING

        else:
            recording.is_recording = False
            if recording.is_live:
                recording.is_live = False
                self.runtime.schedule(recorder.end_message_push)

            recording.status_info = RecordingStatus.MONITORING
            title = f"{stream_info.anchor_name or recording.streamer_name} - {self._[recording.quality]}"
            if recording.streamer_name == self._["live_room"] or \
                    f"[{self._['is_live']}]" in recording.display_title:
                recording.update(
                    {
                        "streamer_name": stream_info.anchor_name,
                        "title": title,
                        "display_title": title,
                    }
                )
                self.runtime.schedule(self.persist_recordings)

        recording.is_checking = False
        self.runtime.schedule_update_card(recording)
        self.runtime.publish_recording_update(recording)
        self.runtime.schedule(self.persist_runtime_state)
        return

    @staticmethod
    def start_update(recording: Recording):
        """Start the recording process."""
        if recording.is_live and not recording.is_recording:
            # Reset cumulative and last durations for a fresh start
            recording.update(
                {
                    "cumulative_duration": timedelta(),
                    "last_duration": timedelta(),
                    "start_time": datetime.now(),
                    "is_recording": True,
                }
            )
            logger.info(f"Started recording for {recording.title}")

    def stop_recording(self, recording: Recording, manually_stopped: bool = True):
        """Stop the recording process."""
        recording.is_live = False
        if recording.is_recording:

            recording.stopping_in_progress = True

            logger.info(f"Trying to stop recorder for {recording.rec_id}, title: {recording.title}")
            logger.debug(f"Active recorders: {list(self.active_recorders.keys())}")

            if recording.rec_id in self.active_recorders:
                recorder = self.active_recorders[recording.rec_id]
                logger.debug(f"Found recorder instance - id: {id(recorder)}")
                recorder.request_stop()
                logger.info(f"Requested stop for recorder: {recording.rec_id}")
            else:
                logger.warning(f"No active recorder found for {recording.rec_id}, cannot request stop")
                recording.force_stop = True
                logger.info(f"Set force_stop=True for recording: {recording.rec_id}")

            if recording.start_time is not None:
                elapsed = datetime.now() - recording.start_time
                # Add the elapsed time to the cumulative duration.
                recording.cumulative_duration += elapsed
                # Update the last recorded duration.
                recording.last_duration = recording.cumulative_duration
            recording.start_time = None
            recording.is_recording = False
            recording.manually_stopped = manually_stopped

            # 根据monitor_status决定最终状态
            if recording.monitor_status:
                # 如果还在监控，状态改为MONITORING
                recording.status_info = RecordingStatus.MONITORING
            else:
                # 如果停止监控，状态改为STOPPED_MONITORING
                recording.status_info = RecordingStatus.STOPPED_MONITORING

            logger.info(f"Stopped recording for {recording.title}")

            self.runtime.schedule(self._reset_stopping_flag, recording)
            self.runtime.schedule(self.persist_runtime_state)

    def get_duration(self, recording: Recording):
        """Get the duration of the current recording session in a formatted string."""
        if recording.is_recording and recording.start_time is not None:
            elapsed = datetime.now() - recording.start_time
            # If recording, add the current session time.
            total_duration = recording.cumulative_duration + elapsed
            return self._["recorded"] + " " + str(total_duration).split(".")[0]
        else:
            # If stopped, show the last recorded total duration.
            total_duration = recording.last_duration
            return str(total_duration).split(".")[0]

    async def delete_recording_cards(self, recordings: list[Recording]):
        self.runtime.schedule_remove_recording_cards(recordings)
        self.runtime.publish_recording_delete(recordings)
        await self.remove_recordings(recordings)
        await self.runtime.refresh_recording_filters()

    async def check_free_space(self, output_dir: str | None = None):
        disk_space_limit = float(self.settings.user_config.get("recording_space_threshold") or 0)
        output_dir = output_dir or self.settings.get_video_save_path()
        remaining_gb = utils.check_disk_capacity(output_dir)
        self.last_disk_snapshot = {
            "output_dir": output_dir,
            "remaining_gb": remaining_gb,
            "threshold_gb": disk_space_limit,
            "recording_enabled": self.app.recording_enabled,
            "checked_at": datetime.now().isoformat(),
        }
        if remaining_gb < disk_space_limit:
            self.app.disk_recording_enabled = False
            self.app.update_recording_enabled()
            logger.error(
                f"Disk space remaining is below {disk_space_limit} GB. Recording function disabled"
            )
            self.runtime.schedule_show_snack_bar(
                self._["not_disk_space_tip"],
                duration=86400,
                show_close_icon=True
            )

        else:
            self.app.disk_recording_enabled = True
            self.app.update_recording_enabled()
        self.last_disk_snapshot["recording_enabled"] = self.app.recording_enabled
        self.runtime.schedule(self.persist_runtime_state)

    @staticmethod
    async def get_scheduled_time_range(scheduled_start_time, monitor_hours) -> list | None:
        scheduled_time_range_list = []
        for index, start_time in enumerate(scheduled_start_time.split(',')):
            try:
                hours = str(monitor_hours).split(',')[index]
                if start_time and hours:
                    end_time = utils.add_hours_to_time(start_time, float(hours or 5))
                    scheduled_time_range = f"{start_time}~{end_time}"
                    scheduled_time_range_list.append(scheduled_time_range)
            except Exception:
                pass
        return scheduled_time_range_list

    @staticmethod
    async def _reset_stopping_flag(recording: Recording):
        recording.stopping_in_progress = False
        logger.debug(f"Reset stopping_in_progress flag for recording: {recording.rec_id}")

    async def cleanup_resources(self):
        """
        定期清理资源，防止内存泄漏。
        清理已结束的录制器并触发垃圾回收。
        """
        import gc

        try:
            # 清理已结束的录制器
            finished_recorders = []
            for rec_id, recorder in list(self.active_recorders.items()):
                # 检查进程是否已结束
                if hasattr(recorder, 'process') and recorder.process:
                    if recorder.process.returncode is not None:
                        finished_recorders.append(rec_id)
                        logger.debug(f"Cleaning up finished recorder: {rec_id}")
                elif not getattr(recorder, 'is_recording', False):
                    # 录制器已不在录制状态，也进行清理
                    finished_recorders.append(rec_id)

            # 删除已完成的录制器
            for rec_id in finished_recorders:
                if rec_id in self.active_recorders:
                    del self.active_recorders[rec_id]

            # 触发垃圾回收
            collected = gc.collect()
            if finished_recorders or collected > 0:
                logger.info(f"Resource cleanup: removed {len(finished_recorders)} recorders, GC collected {collected} objects")

        except Exception as e:
            logger.error(f"Error during resource cleanup: {e}")

    async def prepare_shutdown(self):
        """在应用退出前尽量停止后台检测和活跃录制器。"""
        await self.stop_periodic_live_check()

        for recorder in list(self.active_recorders.values()):
            try:
                recorder.request_stop()
            except Exception as e:
                logger.warning(f"Failed to request recorder stop during shutdown: {e}")

        if self.active_recorders:
            await asyncio.sleep(0.3)
