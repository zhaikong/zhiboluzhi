import asyncio
import inspect

from ...utils.logger import logger


class NullRecordingRuntime:
    """Headless-safe runtime adapter for recording workflows."""

    def schedule(self, callback, *args):
        if callback is None:
            return None

        if inspect.iscoroutinefunction(callback):
            return asyncio.create_task(callback(*args))

        result = callback(*args)
        if inspect.isawaitable(result):
            return asyncio.create_task(result)
        return result

    def publish_recording_update(self, recording):
        return None

    def publish_recording_delete(self, recordings):
        return None

    async def update_card(self, recording):
        return None

    def schedule_update_card(self, recording):
        return self.schedule(self.update_card, recording)

    async def remove_recording_cards(self, recordings):
        return None

    def schedule_remove_recording_cards(self, recordings):
        return self.schedule(self.remove_recording_cards, recordings)

    async def show_snack_bar(self, *args, **kwargs):
        return None

    def schedule_show_snack_bar(self, *args, **kwargs):
        return self.schedule(self.show_snack_bar, *args, **kwargs)

    async def show_permission_dialog(self, blocked_path: str):
        return None

    def schedule_show_permission_dialog(self, blocked_path: str):
        return self.schedule(self.show_permission_dialog, blocked_path)

    async def refresh_recording_filters(self):
        return None

    def schedule_refresh_recording_filters(self):
        return self.schedule(self.refresh_recording_filters)

    def is_recording_visible(self, recording) -> bool:
        return True


class FletRecordingRuntime(NullRecordingRuntime):
    """Runtime adapter that bridges recording core actions to the Flet UI shell."""

    def __init__(self, app):
        self.app = app

    def schedule(self, callback, *args):
        page = getattr(self.app, "page", None)
        if page and hasattr(page, "run_task") and inspect.iscoroutinefunction(callback):
            try:
                return page.run_task(callback, *args)
            except Exception as exc:
                logger.debug(f"Flet runtime schedule fallback for {callback}: {exc}")
        return super().schedule(callback, *args)

    def publish_recording_update(self, recording):
        page = getattr(self.app, "page", None)
        pubsub = getattr(page, "pubsub", None) if page else None
        if pubsub:
            pubsub.send_others_on_topic("update", recording)

    def publish_recording_delete(self, recordings):
        page = getattr(self.app, "page", None)
        pubsub = getattr(page, "pubsub", None) if page else None
        if pubsub:
            pubsub.send_others_on_topic("delete", recordings)

    async def update_card(self, recording):
        manager = getattr(self.app, "record_card_manager", None)
        if manager:
            await manager.update_card(recording)

    async def remove_recording_cards(self, recordings):
        manager = getattr(self.app, "record_card_manager", None)
        if manager:
            await manager.remove_recording_card(recordings)

    async def show_snack_bar(self, *args, **kwargs):
        snack_bar = getattr(self.app, "snack_bar", None)
        if snack_bar:
            await snack_bar.show_snack_bar(*args, **kwargs)

    async def show_permission_dialog(self, blocked_path: str):
        if hasattr(self.app, "show_permission_dialog"):
            await self.app.show_permission_dialog(blocked_path)

    async def refresh_recording_filters(self):
        current_page = getattr(self.app, "current_page", None)
        content_area = getattr(current_page, "content_area", None)
        if not current_page or not content_area or len(content_area.controls) <= 1:
            return

        if hasattr(current_page, "create_filter_area"):
            content_area.controls[1] = current_page.create_filter_area()
            content_area.update()

    def is_recording_visible(self, recording) -> bool:
        manager = getattr(self.app, "record_card_manager", None)
        cards_obj = getattr(manager, "cards_obj", None)
        if not cards_obj:
            return True

        card_info = cards_obj.get(recording.rec_id)
        if not card_info:
            return True

        card = card_info.get("card")
        return bool(card is None or getattr(card, "visible", True))
