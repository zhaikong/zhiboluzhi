import asyncio
import os
import threading
import time

import flet as ft
import psutil

from ..core.runtime.process_manager import BackgroundService
from ..utils.logger import logger
from .tray_manager import TrayManager


def _safe_destroy_window(page):
    try:
        page.window.prevent_close = False
        page.update()
        current_task = None
        try:
            current_task = asyncio.current_task()
        except RuntimeError:
            current_task = None
        to_cancel = [task for task in asyncio.all_tasks() if task is not current_task]
        for task in to_cancel:
            task.cancel()
    except Exception as ex:
        logger.error(f"close window error: {ex}")
    finally:
        page.window.destroy()


def _force_exit_process_tree_after_delay(delay_seconds: float = 1.0) -> None:
    def _worker():
        time.sleep(delay_seconds)
        current_pid = os.getpid()

        try:
            current_process = psutil.Process(current_pid)
            children = current_process.children(recursive=True)
            for child in children:
                try:
                    child.terminate()
                except psutil.Error:
                    continue

            _, alive = psutil.wait_procs(children, timeout=2.0)
            for child in alive:
                try:
                    child.kill()
                except psutil.Error:
                    continue
        except Exception as ex:
            logger.warning(f"Force-exit cleanup skipped: {ex}")
        finally:
            os._exit(0)

    threading.Thread(target=_worker, daemon=True).start()


async def handle_app_close(page: ft.Page, app, save_progress_overlay) -> None:
    if getattr(app, "close_dialog_open", False) or getattr(app, "shutdown_in_progress", False):
        return

    _ = {}
    language = app.language_manager.language
    for key in ("app_close_handler", "base"):
        _.update(language.get(key, {}))

    app.close_dialog_open = True

    if not getattr(app, "is_web_mode", False) and not hasattr(app, "tray_manager"):
        app.tray_manager = TrayManager(app)

    async def minimize_to_tray(e):
        page.window.visible = False
        page.update()
        await close_dialog(e)

    async def _perform_shutdown(active_recordings_count: int):
        app.recording_enabled = False

        app.settings.user_config["last_route"] = page.route
        await app.config_manager.save_user_config(app.settings.user_config)
        logger.info(f"Saved last route: {page.route}")

        if active_recordings_count > 0:
            save_progress_overlay.show(
                _["saving_recordings"].format(active_recordings_count=active_recordings_count),
                cancellable=False
            )
            page.update()

        try:
            try:
                await asyncio.wait_for(app.cleanup(), timeout=8.0)
            except asyncio.TimeoutError:
                logger.warning("App cleanup timed out, forcing shutdown")

            await asyncio.to_thread(BackgroundService.get_instance().stop, True, 2.0)
            if not getattr(app, "is_web_mode", False) and hasattr(app, "tray_manager"):
                app.tray_manager.stop()
            _safe_destroy_window(page)
            if not getattr(app, "is_web_mode", False):
                _force_exit_process_tree_after_delay()
        except Exception as ex:
            logger.error(f"close window error: {ex}")
            save_progress_overlay.hide()
            app.shutdown_in_progress = False
            app.close_dialog_open = False
            await app.snack_bar.show_snack_bar(f"关闭失败: {ex}", duration=2500)

    async def close_dialog_dismissed(e):
        active_recordings = [p for p in app.process_manager.ffmpeg_processes if p.returncode is None]
        active_recordings_count = len(active_recordings)

        await close_dialog(e)
        await _perform_shutdown(active_recordings_count)

    async def close_dialog(_):
        close_confirm_dialog.open = False
        app.close_dialog_open = False
        page.update()

    close_confirm_controls = [
        ft.Text(
            _["confirm_exit_content"],
            size=14,
            text_align=ft.TextAlign.CENTER,
        ),
        ft.Container(height=10)
    ]

    if page.platform.value != 'macos':
        close_confirm_controls.append(
            ft.Container(
                content=ft.Text(
                    _["minimize_to_tray_tip"],
                    size=12,
                    color=ft.colors.GREY_500,
                    text_align=ft.TextAlign.CENTER,
                ),
                padding=ft.padding.all(8),
                border_radius=5,
                bgcolor=ft.colors.with_opacity(0.1, ft.colors.BLUE_GREY),
            )
        )

    close_confirm_actions = [
        ft.TextButton(
            content=ft.Text(_["cancel"], size=14),
            on_click=close_dialog,
            style=ft.ButtonStyle(
                color=ft.colors.PRIMARY,
            ),
        ),
        ft.OutlinedButton(
            content=ft.Text(_["exit_program"], size=14),
            on_click=close_dialog_dismissed,
            style=ft.ButtonStyle(
                color=ft.colors.ERROR,
            ),
        ),
    ]
    if page.platform.value != 'macos':
        close_confirm_actions.insert(
            1, ft.TextButton(
                content=ft.Text(_["minimize_to_tray"], size=14),
                on_click=minimize_to_tray,
                style=ft.ButtonStyle(
                    color=ft.colors.PRIMARY,
                ),
            ))

    close_confirm_dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(
            _["confirm_exit"],
            size=18,
            weight=ft.FontWeight.BOLD,
            text_align=ft.TextAlign.CENTER,
        ),
        content=ft.Container(
            content=ft.Column(
                controls=close_confirm_controls,
                spacing=5,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.padding.symmetric(horizontal=20, vertical=10),
            width=400 if page.platform.value != 'macos' else None,
        ),
        actions=close_confirm_actions,
        actions_alignment=ft.MainAxisAlignment.END,
        shape=ft.RoundedRectangleBorder(radius=10),
    )

    close_confirm_dialog.open = True
    app.dialog_area.content = close_confirm_dialog
    app.close_confirm_dialog = close_confirm_dialog
    page.update()
