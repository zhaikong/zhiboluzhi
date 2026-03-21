"""
Transcripts Page - Speech to Text Management

Professional Win11-style UI with Fluent Design principles.
Features elevated cards, refined spacing, and modern interactions.
"""

import asyncio
import os
import flet as ft
from datetime import datetime
from typing import Optional

from ...models.transcript.transcript_model import Transcript, TranscriptManager
from ...core.transcription.whisper_service import WhisperService
from ..base_page import PageBase
from ..design import (
    Win11Colors, Spacing, BorderRadius
)
from ...utils.logger import logger


class TranscriptsPage(PageBase):
    """
    Speech-to-text transcription management page.

    Designed with Fluent Design System principles:
    - Material: Depth, light, shadow
    - Elevation: Card hierarchy with subtle shadows
    - Motion: Smooth hover transitions
    - Spacing: Generous whitespace for breathing room
    - Typography: Clear visual hierarchy
    """

    def __init__(self, app):
        super().__init__(app)
        self.page_name = "transcripts"
        self.transcript_manager = TranscriptManager(app.config_manager.config_path)
        self.transcription_service = WhisperService(app.config_manager)
        self.search_query = ""
        self.current_filter = "all"
        self.load_language()

        # UI components
        self.search_field = None
        self.filter_chips = None
        self.transcript_list = None
        self.transcription_dialog = None
        self.stats_text = None
        self.pending_transcription_request = None

        # Track filter chips by value
        self.filter_chip_map = {}

    def load_language(self):
        """Load translations."""
        language = self.app.language_manager.language
        self._.update(language.get("transcripts_page", {}))
        self._.update(language.get("base", {}))

    def _async_handler(self, callback, *args):
        def handler(_):
            self.page.run_task(callback, *args)
        return handler

    async def load(self):
        """Load page content with modern layout."""
        self.content_area.controls = [
            self.create_header(),
            ft.Container(height=Spacing.LG),
            self.create_stats_bar(),
            ft.Container(height=Spacing.MD),
            self.create_search_area(),
            ft.Container(height=Spacing.MD),
            self.create_filter_chips(),
            ft.Container(height=Spacing.MD),
            self.create_view_hint(),
            ft.Container(height=Spacing.MD),
            self.create_transcripts_list()
        ]
        self.content_area.update()

        await self.load_transcripts()
        await self._consume_pending_transcription_request()

    def create_header(self):
        """
        Create modern page header with gradient accent.

        Win11 style: Large title, clear actions, breathing room.
        """
        return ft.Container(
            content=ft.Row([
                # Icon with gradient background
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.SUBTITLES,
                        size=32,
                        color=Win11Colors.TEXT_ON_PRIMARY
                    ),
                    width=56,
                    height=56,
                    bgcolor=Win11Colors.PRIMARY,
                    border_radius=BorderRadius.LARGE,
                    alignment=ft.alignment.center,
                ),
                ft.Container(width=Spacing.MD),
                # Title column
                ft.Column([
                    ft.Text(
                        self._get("page_title", "语音转文字"),
                        size=28,
                        weight=ft.FontWeight.BOLD,
                        color=Win11Colors.TEXT_PRIMARY
                    ),
                    ft.Text(
                        self._get("page_subtitle", "使用 AI 将语音转换为可搜索的文字"),
                        size=13,
                        color=Win11Colors.TEXT_SECONDARY
                    ),
                ], spacing=2, alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(expand=True),
                # Modern action buttons
                ft.Row([
                    self._create_action_button(
                        ft.Icons.REFRESH,
                        self._get("refresh", "刷新"),
                        self.refresh_on_click,
                        Win11Colors.SECONDARY_CONTAINER
                    ),
                    ft.Container(width=Spacing.SM),
                    self._create_action_button(
                        ft.Icons.VIDEO_LIBRARY,
                        self._get("import_video", "导入视频"),
                        self.import_video_on_click,
                        Win11Colors.PRIMARY
                    ),
                    ft.Container(width=Spacing.XS),
                    self._create_action_button(
                        ft.Icons.AUDIO_FILE,
                        self._get("import_audio", "导入音频"),
                        self.import_audio_on_click,
                        Win11Colors.SECONDARY_CONTAINER
                    ),
                ], spacing=Spacing.SM)
            ], alignment=ft.MainAxisAlignment.START, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        )

    def _create_action_button(self, icon, tooltip, on_click, bgcolor):
        """Create modern elevated button with hover effect."""
        return ft.Container(
            content=ft.IconButton(
                icon=icon,
                tooltip=tooltip,
                icon_size=22,
                icon_color=Win11Colors.TEXT_ON_PRIMARY if bgcolor == Win11Colors.PRIMARY else Win11Colors.TEXT_PRIMARY,
                on_click=on_click,
            ),
            width=48,
            height=48,
            bgcolor=bgcolor,
            border_radius=BorderRadius.MEDIUM,
            alignment=ft.alignment.center,
        )

    def create_stats_bar(self):
        """
        Create statistics bar with quick metrics.

        Shows: Total count, Today's count, Total duration
        """
        transcripts = self.transcript_manager.transcripts

        # Calculate stats
        total_count = len(transcripts)
        today_count = sum(1 for t in transcripts if self._is_today(t.created_at))
        total_duration = sum(t.duration for t in transcripts)

        self.stats_text = ft.Text(
            f"共 {total_count} 条记录",
            size=13,
            color=Win11Colors.TEXT_SECONDARY
        )

        return ft.Container(
            content=ft.Row([
                ft.Icon(ft.Icons.ANALYTICS, size=18, color=Win11Colors.TEXT_TERTIARY),
                ft.Container(width=Spacing.XS),
                self.stats_text,
                ft.Container(width=Spacing.MD),
                ft.Container(
                    content=ft.Text(f"今天 {today_count} 条", size=12),
                    padding=ft.padding.symmetric(horizontal=12, vertical=4),
                    bgcolor=Win11Colors.SUCCESS_CONTAINER,
                    border_radius=BorderRadius.SMALL,
                ),
                ft.Container(width=Spacing.SM),
                ft.Text(
                    f"总时长 {self._format_duration(total_duration)}",
                    size=12,
                    color=Win11Colors.TEXT_TERTIARY
                ),
            ], spacing=0),
            padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
            bgcolor=Win11Colors.SURFACE_VARIANT,
            border_radius=BorderRadius.MEDIUM,
        )

    def _is_today(self, created_at: str) -> bool:
        """Check if transcript was created today."""
        try:
            created = datetime.fromisoformat(created_at)
            now = datetime.now()
            return created.date() == now.date()
        except Exception as e:
            logger.error(f"Error parsing date: {e}")
            return False

    def _format_duration(self, seconds: float) -> str:
        """Format duration in human-readable format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        if hours > 0:
            return f"{hours}h {minutes}m"
        return f"{minutes}m"

    def create_search_area(self):
        """
        Create modern search bar with icon and clear action.

        Win11 style: Subtle border, focus ring, rounded corners.
        """
        self.search_field = ft.TextField(
            hint_text=self._get("search_hint", "搜索转写内容、文件名..."),
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            suffix=ft.IconButton(
                icon=ft.Icons.CLEAR,
                on_click=lambda e: self._clear_search(e),
            ),
            expand=True,
            border_color=Win11Colors.BORDER,
            focused_border_color=Win11Colors.PRIMARY,
            border_radius=BorderRadius.MEDIUM,
            filled=True,
            bgcolor=Win11Colors.SURFACE_VARIANT,
            content_padding=ft.padding.symmetric(
                horizontal=Spacing.MD, vertical=Spacing.SM + 4
            ),
            on_submit=self.search_on_submit,
            text_size=14,
        )

        return ft.Container(
            content=self.search_field,
            expand=True,
        )

    def _clear_search(self, e):
        """Clear search input."""
        self.search_field.value = ""
        self.search_query = ""
        self.search_field.update()
        self.page.run_task(self.load_transcripts)

    def create_filter_chips(self):
        """
        Create modern filter chips with active state.

        Win11 style: Pill-shaped buttons with smooth transitions.
        """
        self.filter_chips = ft.Row([
            self._create_filter_chip("all", "全部", ft.Icons.VIEW_LIST),
            self._create_filter_chip("today", "今天", ft.Icons.TODAY),
            self._create_filter_chip("week", "本周", ft.Icons.DATE_RANGE),
            self._create_filter_chip("month", "本月", ft.Icons.CALENDAR_MONTH),
        ], spacing=Spacing.SM)

        return self.filter_chips

    def create_view_hint(self):
        return ft.Container(
            content=ft.Row([
                ft.Icon(ft.Icons.TIPS_AND_UPDATES_OUTLINED, size=16, color=Win11Colors.PRIMARY),
                ft.Container(width=Spacing.XS),
                ft.Text(
                    "默认按最新录制排序；详情页支持按关键词定位到对应时间戳片段。",
                    size=12,
                    color=Win11Colors.TEXT_SECONDARY,
                ),
            ], spacing=0),
            padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
            bgcolor=Win11Colors.INFO_CONTAINER,
            border_radius=BorderRadius.MEDIUM,
        )

    def _create_filter_chip(self, value: str, label: str, icon):
        """Create a single filter chip."""
        chip = ft.Container(
            content=ft.Row([
                ft.Icon(icon, size=16, color=Win11Colors.TEXT_PRIMARY),
                ft.Container(width=4),
                ft.Text(label, size=13, weight=ft.FontWeight.W_500),
            ], spacing=0),
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            bgcolor=Win11Colors.PRIMARY_CONTAINER if value == "all" else Win11Colors.SURFACE_VARIANT,
            border_radius=BorderRadius.LARGE,
            on_click=lambda _, v=value: self._on_filter_click(v),
        )
        # Store chip reference with its value
        self.filter_chip_map[value] = chip
        return chip

    def _on_filter_click(self, value: str):
        """Handle filter chip click."""
        self.current_filter = value

        # Update chip styles using the map
        for filter_value, chip in self.filter_chip_map.items():
            chip.bgcolor = Win11Colors.PRIMARY_CONTAINER if filter_value == value else Win11Colors.SURFACE_VARIANT
            chip.update()

        self.page.run_task(self.load_transcripts)

    def create_transcripts_list(self):
        """
        Create transcripts list with elevation and spacing.

        Win11 style: Elevated cards with subtle shadows, generous spacing.
        """
        self.transcript_list = ft.Column(
            [ft.Column([], spacing=Spacing.MD, scroll=ft.ScrollMode.AUTO, expand=True)],
            expand=True
        )

        return ft.Container(
            content=self.transcript_list,
            expand=True,
        )

    async def load_transcripts(self):
        """Load and display transcripts with modern cards."""
        transcripts = self.transcript_manager.transcripts

        # Apply filters
        if self.search_query:
            transcripts = self.transcript_manager.search(self.search_query)
        transcripts = self._apply_time_filter(transcripts)
        transcripts = sorted(
            transcripts,
            key=self._get_transcript_sort_key,
            reverse=True,
        )

        # Update stats
        if self.stats_text:
            self.stats_text.value = f"共 {len(transcripts)} 条记录"
            self.stats_text.update()

        list_content = self.transcript_list.controls[0]
        list_content.controls.clear()

        if not transcripts:
            list_content.controls.append(self._create_empty_state())
        else:
            for transcript in transcripts:
                list_content.controls.append(self.create_transcript_card(transcript))

        self.transcript_list.update()

    def _get_transcript_sort_key(self, transcript: Transcript) -> float:
        candidates = [self._safe_mtime(transcript.video_file_path), self._safe_mtime(transcript.audio_file_path)]
        created_at = transcript.created_at or ""
        try:
            candidates.append(datetime.fromisoformat(created_at).timestamp())
        except Exception:
            pass
        return max(candidates) if candidates else 0.0

    @staticmethod
    def _safe_mtime(path: str) -> float:
        if path and os.path.exists(path):
            try:
                return os.path.getmtime(path)
            except OSError:
                return 0.0
        return 0.0

    async def start_transcription_for_media(
        self,
        video_path: str,
        audio_path: Optional[str] = None,
        source_name: str = "",
    ):
        """Open the transcription dialog with prefilled media from another page."""
        if not video_path or not os.path.exists(video_path):
            await self.app.snack_bar.show_snack_bar(
                self._get("no_matching_video", "未找到匹配的视频文件")
            )
            return

        request = {
            "video_path": video_path,
            "audio_path": audio_path if audio_path and os.path.exists(audio_path) else None,
            "source_name": source_name,
        }

        if self.app.current_page == self:
            await self.show_transcription_dialog(**request)
            return

        self.pending_transcription_request = request
        self.page.go("/transcripts")

    async def _consume_pending_transcription_request(self):
        request = self.pending_transcription_request
        if not request:
            return

        self.pending_transcription_request = None
        await self.show_transcription_dialog(**request)

    def _create_empty_state(self):
        """
        Create attractive empty state with illustration.

        Win11 style: Friendly illustration, clear CTA, subtle colors.
        """
        return ft.Container(
            content=ft.Column([
                # Illustrated icon
                ft.Container(
                    content=ft.Column([
                        ft.Icon(
                            ft.Icons.AUDIO_FILE,
                            size=64,
                            color=Win11Colors.TEXT_TERTIARY
                        ),
                        ft.Container(
                            content=ft.Icon(
                                ft.Icons.SUBTITLES_OFF,
                                size=32,
                                color=Win11Colors.TEXT_DISABLED
                            ),
                            margin=ft.margin.only(top=-40, left=40),
                        ),
                    ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    margin=ft.margin.only(bottom=Spacing.LG)
                ),
                # Message
                ft.Text(
                    self._get("no_transcripts", "暂无转写记录"),
                    size=18,
                    weight=ft.FontWeight.W_500,
                    color=Win11Colors.TEXT_PRIMARY
                ),
                ft.Container(height=Spacing.XS),
                ft.Text(
                    self._get("no_transcripts_hint", "导入音频文件开始使用 AI 语音转文字功能"),
                    size=13,
                    color=Win11Colors.TEXT_SECONDARY
                ),
                ft.Container(height=Spacing.XL),
                # Modern CTA button
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.ADD, size=20, color=Win11Colors.TEXT_ON_PRIMARY),
                        ft.Container(width=Spacing.SM),
                        ft.Text(
                            self._get("import_audio_first", "导入音频文件"),
                            size=14,
                            weight=ft.FontWeight.W_500,
                            color=Win11Colors.TEXT_ON_PRIMARY
                        ),
                    ], spacing=0),
                    padding=ft.padding.symmetric(horizontal=24, vertical=14),
                    bgcolor=Win11Colors.PRIMARY,
                    border_radius=BorderRadius.MEDIUM,
                    on_click=self.import_audio_on_click
                )
            ], spacing=0),
            expand=True,
            alignment=ft.alignment.center
        )

    def create_transcript_card(self, transcript: Transcript):
        """
        Create elevated transcript card with modern design.

        Win11 style: Elevation, clear hierarchy, smooth interactions.
        """
        # Extract data
        filename = os.path.basename(transcript.video_file_path)
        preview_source = WhisperService.render_transcript_text(transcript)
        preview = preview_source[:80]
        if len(preview_source) > 80:
            preview += "..."

        file_size_gb = transcript.file_size / (1024 * 1024 * 1024)
        size_str = f"{file_size_gb:.1f} GB" if file_size_gb >= 1 else f"{file_size_gb * 1024:.0f} MB"
        duration_str = WhisperService.format_duration(transcript.duration)
        time_str = self._format_time(datetime.fromisoformat(transcript.created_at))

        # Status color
        status_color = Win11Colors.SUCCESS

        return ft.Container(
            content=ft.Container(
                content=ft.Column([
                    # Header row with icon and actions
                    ft.Row([
                        # File icon with accent
                        ft.Container(
                            content=ft.Icon(
                                ft.Icons.VIDEO_FILE,
                                size=24,
                                color=Win11Colors.PRIMARY
                            ),
                            width=40,
                            height=40,
                            bgcolor=Win11Colors.PRIMARY_CONTAINER,
                            border_radius=BorderRadius.MEDIUM,
                            alignment=ft.alignment.center,
                        ),
                        ft.Container(width=Spacing.MD),
                        # Filename and time
                        ft.Column([
                            ft.Text(
                                filename,
                                size=14,
                                weight=ft.FontWeight.W_500,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                                color=Win11Colors.TEXT_PRIMARY
                            ),
                            ft.Container(height=2),
                            ft.Row([
                                ft.Icon(ft.Icons.ACCESS_TIME, size=12, color=Win11Colors.TEXT_TERTIARY),
                                ft.Container(width=4),
                                ft.Text(time_str, size=12, color=Win11Colors.TEXT_TERTIARY),
                            ], spacing=0),
                        ], spacing=0, expand=True),
                        # Action buttons
                        ft.Row([
                            ft.TextButton(
                                text=self._get("view_full", "查看全文"),
                                icon=ft.Icons.VISIBILITY,
                                on_click=self._async_handler(self.view_transcript, transcript)
                            ),
                            ft.IconButton(
                                icon=ft.Icons.CONTENT_COPY,
                                icon_size=18,
                                tooltip=self._get("copy", "复制"),
                                on_click=self._async_handler(self.copy_transcript, transcript)
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE,
                                icon_size=18,
                                tooltip=self._get("delete", "删除"),
                                on_click=self._async_handler(self.delete_transcript, transcript)
                            ),
                        ], spacing=0)
                    ], spacing=0),
                    ft.Container(height=Spacing.MD),
                    # Metadata badges
                    ft.Row([
                        # Model badge
                        ft.Container(
                            content=ft.Row([
                                ft.Icon(ft.Icons.PSYCHOLOGY, size=12, color=Win11Colors.PRIMARY),
                                ft.Container(width=4),
                                ft.Text(
                                    transcript.model_used.upper(),
                                    size=11,
                                    weight=ft.FontWeight.W_500,
                                    color=Win11Colors.PRIMARY
                                ),
                            ], spacing=0),
                            padding=ft.padding.symmetric(horizontal=10, vertical=6),
                            bgcolor=Win11Colors.PRIMARY_CONTAINER,
                            border_radius=BorderRadius.SMALL,
                        ),
                        ft.Container(width=Spacing.SM),
                        # Duration badge
                        ft.Container(
                            content=ft.Row([
                                ft.Icon(ft.Icons.SCHEDULE, size=12, color=Win11Colors.TEXT_SECONDARY),
                                ft.Container(width=4),
                                ft.Text(duration_str, size=11, color=Win11Colors.TEXT_SECONDARY),
                            ], spacing=0),
                            padding=ft.padding.symmetric(horizontal=10, vertical=6),
                            bgcolor=Win11Colors.SURFACE_VARIANT,
                            border_radius=BorderRadius.SMALL,
                        ),
                        ft.Container(width=Spacing.SM),
                        # Size badge
                        ft.Container(
                            content=ft.Row([
                                ft.Icon(ft.Icons.STORAGE, size=12, color=Win11Colors.TEXT_SECONDARY),
                                ft.Container(width=4),
                                ft.Text(size_str, size=11, color=Win11Colors.TEXT_SECONDARY),
                            ], spacing=0),
                            padding=ft.padding.symmetric(horizontal=10, vertical=6),
                            bgcolor=Win11Colors.SURFACE_VARIANT,
                            border_radius=BorderRadius.SMALL,
                        ),
                        ft.Container(width=Spacing.SM),
                        # Status badge
                        ft.Container(
                            content=ft.Row([
                                ft.Icon(ft.Icons.CHECK_CIRCLE, size=12, color=status_color),
                                ft.Container(width=4),
                                ft.Text(
                                    self._get("transcribed", "已转写"),
                                    size=11,
                                    color=status_color
                                ),
                            ], spacing=0),
                            padding=ft.padding.symmetric(horizontal=10, vertical=6),
                            bgcolor=Win11Colors.SUCCESS_CONTAINER,
                            border_radius=BorderRadius.SMALL,
                        ),
                    ], spacing=0, wrap=True),
                    ft.Container(height=Spacing.SM),
                    # Preview text with visual separation
                    ft.Container(
                        content=ft.Column([
                            ft.Container(height=1, bgcolor=Win11Colors.DIVIDER),
                            ft.Container(height=Spacing.SM),
                            ft.Text(
                                f'"{preview}"',
                                size=13,
                                color=Win11Colors.TEXT_SECONDARY,
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS,
                                italic=True
                            ),
                        ], spacing=0),
                        padding=ft.padding.only(top=Spacing.SM),
                    )
                ], spacing=0),
                padding=Spacing.MD
            ),
            # Card elevation and styling
            margin=ft.margin.only(bottom=Spacing.SM),
            bgcolor=Win11Colors.CARD_BG,
            border=ft.border.all(1, Win11Colors.BORDER),
            border_radius=BorderRadius.LARGE,
            on_click=self._async_handler(self.view_transcript, transcript)
        )

    def _apply_time_filter(self, transcripts):
        """Apply time-based filtering."""
        if self.current_filter == "all":
            return transcripts

        now = datetime.now()
        filtered = []

        for t in transcripts:
            created_at = datetime.fromisoformat(t.created_at)
            delta = now - created_at

            if self.current_filter == "today" and delta.days == 0:
                filtered.append(t)
            elif self.current_filter == "week" and delta.days < 7:
                filtered.append(t)
            elif self.current_filter == "month" and delta.days < 30:
                filtered.append(t)

        return filtered

    def _format_time(self, dt: datetime) -> str:
        """Format datetime to relative time string."""
        now = datetime.now()
        diff = now - dt

        if diff.days == 0:
            if diff.seconds < 3600:
                return self._get("just_now", "刚刚")
            return self._get("today", "今天")
        elif diff.days == 1:
            return self._get("yesterday", "昨天")
        elif diff.days < 7:
            return self._get("this_week", "本周")
        elif diff.days < 30:
            return self._get("this_month", "本月")
        else:
            return dt.strftime("%Y-%m-%d")

    async def import_audio_on_click(self, e):
        """Handle audio file import."""
        async def on_file_selected(result: ft.FilePickerResultEvent):
            if result.files:
                audio_path = result.files[0].path
                video_path = await self._find_matching_video(audio_path)

                if video_path:
                    await self.show_transcription_dialog(audio_path, video_path)
                else:
                    await self.app.snack_bar.show_snack_bar(
                        self._get("no_matching_video", "未找到匹配的视频文件")
                    )

        try:
            file_picker = ft.FilePicker(on_result=on_file_selected)
            await self.page.overlay_async(file_picker)
        except Exception as ex:
            logger.error(f"File picker error: {ex}")
            await self._show_import_instructions()

    async def import_video_on_click(self, e):
        """Handle video file import - automatically extract audio."""
        async def on_file_selected(result: ft.FilePickerResultEvent):
            if result.files:
                video_path = result.files[0].path
                # 直接传入视频路径，audio_path 为 None 让系统自动提取
                await self.show_transcription_dialog(None, video_path)

        try:
            # 设置文件过滤器，只显示视频文件
            file_picker = ft.FilePicker(
                on_result=on_file_selected
            )
            await self.page.overlay_async(file_picker)
        except Exception as ex:
            logger.error(f"File picker error: {ex}")

    async def _find_matching_video(self, audio_path: str) -> Optional[str]:
        """Find matching video file for audio."""
        audio_dir = os.path.dirname(audio_path)
        audio_name = os.path.splitext(os.path.basename(audio_path))[0]

        import glob
        for ext in ['.mp4', '.ts', '.flv', '.mkv']:
            pattern = os.path.join(audio_dir, f"{audio_name}*{ext}")
            matches = glob.glob(pattern)
            if matches:
                return matches[0]

        return None

    async def _show_import_instructions(self):
        """Show import instructions dialog."""
        dialog = ft.AlertDialog(
            title=ft.Row([
                ft.Icon(ft.Icons.HELP_OUTLINE, color=Win11Colors.PRIMARY),
                ft.Container(width=Spacing.SM),
                ft.Text(self._get("import_title", "导入音频")),
            ]),
            content=ft.Column([
                ft.Text(self._get("import_instructions",
                    "请将音频文件放到录制目录，系统会自动检测匹配的视频文件。")),
                ft.Container(height=Spacing.SM),
                ft.Container(
                    content=ft.Text(
                        self._get("import_note", "支持格式: WAV, MP3, M4A, AAC, FLAC"),
                        size=12,
                    ),
                    padding=ft.padding.symmetric(horizontal=12, vertical=8),
                    bgcolor=Win11Colors.INFO_CONTAINER,
                    border_radius=BorderRadius.SMALL,
                )
            ], spacing=0),
            actions=[
                ft.TextButton(
                    self._get("ok", "确定"),
                    on_click=lambda _: dialog.close()
                )
            ]
        )
        self.app.dialog_area.content = dialog
        dialog.open = True
        self.app.dialog_area.update()

    async def show_transcription_dialog(
        self,
        audio_path: Optional[str],
        video_path: str,
        source_name: str = "",
    ):
        """
        Show modern transcription dialog with progress.

        Args:
            audio_path: 音频文件路径（None 时自动从视频提取）
            video_path: 视频文件路径
        """

        # Model selection with descriptions
        model_options = [
            ft.dropdown.Option("funasr_nano_2512", "Fun-ASR-Nano-2512 (中文/宁夏口音推荐)"),
        ]

        model_dropdown = ft.Dropdown(
            options=model_options,
            value=WhisperService.normalize_model_name(
                self.app.settings.user_config.get("transcription_model")
                or self.app.settings.user_config.get("whisper_model")
                or WhisperService.DEFAULT_MODEL
            ),
            width=360,
            border_radius=BorderRadius.MEDIUM,
            filled=True,
        )

        # Progress section
        progress_container = ft.Container(
            content=ft.Column([
                ft.ProgressRing(width=24, height=24, stroke_width=3, visible=False),
                ft.Container(height=Spacing.SM),
                ft.Text("", visible=False, size=13),
            ], spacing=Spacing.SM, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            padding=Spacing.MD,
            bgcolor=Win11Colors.SURFACE_VARIANT,
            border_radius=BorderRadius.MEDIUM,
            visible=False,
        )

        result_container = ft.Container(
            content=ft.Text("", size=13),
            padding=Spacing.SM,
            border_radius=BorderRadius.SMALL,
            visible=False,
        )

        async def start_transcription(_):
            """Start transcription with modern progress UI."""
            model = model_dropdown.value

            # Show progress
            progress_container.visible = True
            progress_container.content.controls[0].visible = True
            progress_container.content.controls[2].visible = True
            progress_container.content.controls[2].value = self._get("preparing", "正在初始化 Fun-ASR...")
            progress_container.content.controls[2].color = Win11Colors.TEXT_PRIMARY
            dialog.update()

            def on_progress(stage, percent, message):
                if stage == "start":
                    progress_container.content.controls[2].value = message
                elif stage == "progress":
                    progress_container.content.controls[2].value = message
                elif stage == "complete":
                    progress_container.content.controls[2].value = message
                elif stage == "error":
                    progress_container.content.controls[2].value = message
                    progress_container.content.controls[2].color = Win11Colors.ERROR

            # Run transcription
            result = await self.transcription_service.transcribe(
                audio_path=audio_path,
                video_path=video_path,
                model=model,
                language="zh",
                progress_callback=on_progress
            )

            if result:
                # Show success
                result_container.visible = True
                result_container.bgcolor = Win11Colors.SUCCESS_CONTAINER
                result_container.content = ft.Row([
                    ft.Icon(ft.Icons.CHECK_CIRCLE, color=Win11Colors.SUCCESS, size=18),
                    ft.Container(width=Spacing.SM),
                    ft.Text(
                        f"{self._get('success', '转写完成')}: {len(result.transcription_text)} 字符，可在列表点“查看全文”查看内容",
                        color=Win11Colors.SUCCESS,
                        size=13,
                        weight=ft.FontWeight.W_500
                    ),
                ], spacing=0)

                await asyncio.sleep(2)
                await self.load_transcripts()
                await self.close_dialog()
            else:
                result_container.visible = True
                result_container.bgcolor = Win11Colors.ERROR_CONTAINER
                result_container.content = ft.Row([
                    ft.Icon(ft.Icons.ERROR, color=Win11Colors.ERROR, size=18),
                    ft.Container(width=Spacing.SM),
                    ft.Text(
                        self._get('failed', '转写失败'),
                        color=Win11Colors.ERROR,
                        size=13
                    ),
                ], spacing=0)

            progress_container.visible = False
            dialog.update()

        # 文件信息提示
        file_info = []
        if audio_path is None:
            file_info.append(
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.INFO, color=Win11Colors.PRIMARY, size=16),
                        ft.Container(width=Spacing.XS),
                        ft.Text(
                            "将从视频自动提取音频，并使用 Fun-ASR-Nano-2512 本地转写",
                            size=12,
                            color=Win11Colors.TEXT_SECONDARY
                        ),
                    ], spacing=0),
                    padding=ft.padding.symmetric(horizontal=12, vertical=8),
                    bgcolor=Win11Colors.INFO_CONTAINER,
                    border_radius=BorderRadius.SMALL,
                )
            )

        video_name = os.path.basename(video_path)
        if source_name:
            file_info.append(
                ft.Text(
                    f"来源: {source_name}",
                    size=11,
                    color=Win11Colors.TEXT_TERTIARY,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS
                )
            )
        file_info.append(
            ft.Text(
                f"视频: {video_name}",
                size=11,
                color=Win11Colors.TEXT_TERTIARY,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS
            )
        )
        if audio_path and os.path.exists(audio_path):
            file_info.append(
                ft.Text(
                    f"音频: {os.path.basename(audio_path)}",
                    size=11,
                    color=Win11Colors.TEXT_TERTIARY,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS
                )
            )

        dialog = ft.AlertDialog(
            title=ft.Row([
                ft.Icon(ft.Icons.VIDEO_LIBRARY if audio_path is None else ft.Icons.AUDIO_FILE,
                       color=Win11Colors.PRIMARY, size=24),
                ft.Container(width=Spacing.SM),
                ft.Text(
                    self._get("transcribe_title", "视频转写" if audio_path is None else "音频转写"),
                    size=18,
                    weight=ft.FontWeight.W_500
                ),
            ]),
            title_padding=Spacing.MD,
            content=ft.Container(
                content=ft.Column([
                    ft.Column(file_info, spacing=Spacing.XS),
                    ft.Container(height=Spacing.MD),
                    ft.Column([
                        ft.Text(
                            self._get("select_model", "选择本地转写模型"),
                            size=13,
                            weight=ft.FontWeight.W_500,
                            color=Win11Colors.TEXT_SECONDARY
                        ),
                        ft.Container(height=Spacing.SM),
                        model_dropdown,
                    ], spacing=Spacing.SM),
                    ft.Container(height=Spacing.MD),
                    progress_container,
                    result_container,
                ], spacing=Spacing.SM),
                width=400,
            ),
            actions=[
                ft.TextButton(
                    self._get("cancel", "取消"),
                    on_click=self._async_handler(self.close_dialog)
                ),
                ft.ElevatedButton(
                    self._get("start", "开始转写"),
                    icon=ft.Icons.PLAY_ARROW,
                    bgcolor=Win11Colors.PRIMARY,
                    style=ft.ButtonStyle(
                        bgcolor=Win11Colors.PRIMARY,
                        color=Win11Colors.TEXT_ON_PRIMARY
                    ),
                    on_click=start_transcription
                ),
            ],
            actions_padding=Spacing.MD,
        )

        self.transcription_dialog = dialog
        self.app.dialog_area.content = dialog
        dialog.open = True
        self.app.dialog_area.update()

    async def close_dialog(self):
        """Close the current dialog."""
        if self.transcription_dialog:
            self.transcription_dialog.open = False
            self.transcription_dialog.update()

    async def _close_open_dialog(self, dialog):
        dialog.open = False
        dialog.update()

    async def refresh_on_click(self, e):
        """Refresh the transcripts list."""
        await self.load_transcripts()

    async def search_on_submit(self, e):
        """Handle search submission."""
        self.search_query = self.search_field.value
        await self.load_transcripts()

    async def filter_on_change(self, e):
        """Handle filter change."""
        self.current_filter = e.control.value
        await self.load_transcripts()

    def _create_segment_row(self, segment, is_match: bool = False, is_active: bool = False):
        time_str = (
            f"{WhisperService.format_duration(segment.start)}"
            f" - {WhisperService.format_duration(segment.end)}"
        )
        bg_color = Win11Colors.PRIMARY_CONTAINER if is_active else (
            Win11Colors.WARNING_CONTAINER if is_match else Win11Colors.CARD_BG
        )
        border_color = Win11Colors.PRIMARY if is_active else Win11Colors.BORDER

        badges = []
        if is_active:
            badges.append(
                ft.Container(
                    content=ft.Text("当前定位", size=10, color=Win11Colors.PRIMARY, weight=ft.FontWeight.W_500),
                    padding=ft.padding.symmetric(horizontal=8, vertical=4),
                    bgcolor=Win11Colors.CARD_BG,
                    border_radius=BorderRadius.SMALL,
                )
            )
        elif is_match:
            badges.append(
                ft.Container(
                    content=ft.Text("命中", size=10, color=Win11Colors.WARNING, weight=ft.FontWeight.W_500),
                    padding=ft.padding.symmetric(horizontal=8, vertical=4),
                    bgcolor=Win11Colors.CARD_BG,
                    border_radius=BorderRadius.SMALL,
                )
            )

        text_column_controls = [
            ft.Text(segment.text.strip(), size=13, color=Win11Colors.TEXT_PRIMARY, selectable=True),
        ]
        if badges:
            text_column_controls.append(
                ft.Row(badges, spacing=Spacing.XS, wrap=True)
            )

        return ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Text(time_str, size=11, color=Win11Colors.PRIMARY),
                    padding=ft.padding.symmetric(horizontal=8, vertical=4),
                    bgcolor=Win11Colors.CARD_BG,
                    border_radius=BorderRadius.SMALL,
                ),
                ft.Container(width=Spacing.SM),
                ft.Column(
                    text_column_controls,
                    spacing=Spacing.XS,
                    expand=True,
                ),
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.START),
            margin=ft.margin.only(bottom=Spacing.SM),
            padding=Spacing.SM,
            bgcolor=bg_color,
            border=ft.border.all(1, border_color),
            border_radius=BorderRadius.MEDIUM,
        )

    def _create_plaintext_row(self, text: str):
        return ft.Container(
            content=ft.Text(text.strip(), size=13, color=Win11Colors.TEXT_PRIMARY, selectable=True),
            margin=ft.margin.only(bottom=Spacing.SM),
            padding=Spacing.SM,
            bgcolor=Win11Colors.CARD_BG,
            border=ft.border.all(1, Win11Colors.BORDER),
            border_radius=BorderRadius.MEDIUM,
        )

    def _build_detail_rows(self, transcript: Transcript, query: str, active_match_index: int):
        normalized_query = (query or "").strip().lower()

        if transcript.segments:
            if not normalized_query:
                rows = [self._create_segment_row(segment) for segment in transcript.segments]
                return rows, [], None

            matched_segments = [
                segment for segment in transcript.segments
                if normalized_query in segment.text.lower()
            ]
            if not matched_segments:
                return [], [], None

            bounded_index = min(max(active_match_index, 0), len(matched_segments) - 1)
            rows = [
                self._create_segment_row(
                    segment,
                    is_match=True,
                    is_active=(index == bounded_index),
                )
                for index, segment in enumerate(matched_segments)
            ]
            return rows, matched_segments, matched_segments[bounded_index]

        if normalized_query and normalized_query not in transcript.transcription_text.lower():
            return [], [], None

        paragraphs = [
            para.strip() for para in transcript.transcription_text.split('\n\n')
            if para.strip()
        ]
        rows = [self._create_plaintext_row(para) for para in paragraphs]
        return rows, [], None

    async def view_transcript(self, transcript: Transcript):
        """Show full transcript in modern dialog with timestamp search."""

        search_field = ft.TextField(
            hint_text="输入关键词，快速定位到对应时间戳片段",
            prefix_icon=ft.Icons.SEARCH,
            border_radius=BorderRadius.MEDIUM,
            filled=True,
            bgcolor=Win11Colors.CARD_BG,
            content_padding=ft.padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
        )
        summary_text = ft.Text(
            "默认显示完整时间戳全文",
            size=12,
            color=Win11Colors.TEXT_SECONDARY,
        )
        results_column = ft.Column(
            [],
            scroll=ft.ScrollMode.AUTO,
            height=450,
            spacing=Spacing.XS,
        )
        prev_button = ft.IconButton(icon=ft.Icons.KEYBOARD_ARROW_UP, tooltip="上一条命中", disabled=True)
        next_button = ft.IconButton(icon=ft.Icons.KEYBOARD_ARROW_DOWN, tooltip="下一条命中", disabled=True)
        state = {"active_match_index": 0, "matches": []}

        async def refresh_detail_rows():
            query = (search_field.value or "").strip()
            rows, matches, current_segment = self._build_detail_rows(
                transcript,
                query,
                state["active_match_index"],
            )
            state["matches"] = matches

            if query:
                if matches:
                    state["active_match_index"] = min(state["active_match_index"], len(matches) - 1)
                    current_segment = matches[state["active_match_index"]]
                    summary_text.value = (
                        f"关键词“{query}”命中 {len(matches)} 条，当前定位 "
                        f"{WhisperService.format_duration(current_segment.start)} - "
                        f"{WhisperService.format_duration(current_segment.end)}"
                    )
                else:
                    state["active_match_index"] = 0
                    summary_text.value = f"未找到关键词“{query}”"
            else:
                state["active_match_index"] = 0
                summary_text.value = "默认显示完整时间戳全文"

            prev_button.disabled = not matches
            next_button.disabled = not matches
            results_column.controls = rows or [
                ft.Container(
                    content=ft.Text("没有可显示的转写内容", size=13, color=Win11Colors.TEXT_SECONDARY),
                    padding=Spacing.SM,
                    bgcolor=Win11Colors.SURFACE_VARIANT,
                    border_radius=BorderRadius.MEDIUM,
                )
            ]
            dialog.update()

        async def jump_to_match(step: int):
            if not state["matches"]:
                return
            state["active_match_index"] = (
                state["active_match_index"] + step
            ) % len(state["matches"])
            await refresh_detail_rows()

        search_field.on_submit = self._async_handler(refresh_detail_rows)
        search_field.on_change = self._async_handler(refresh_detail_rows)
        prev_button.on_click = self._async_handler(jump_to_match, -1)
        next_button.on_click = self._async_handler(jump_to_match, 1)

        dialog = ft.AlertDialog(
            title=ft.Row([
                ft.Icon(ft.Icons.SUBTITLES, color=Win11Colors.PRIMARY),
                ft.Container(width=Spacing.SM),
                ft.Text(
                    self._get("transcript_detail", "转写详情"),
                    size=18,
                    weight=ft.FontWeight.W_500
                ),
                ft.Container(expand=True),
                ft.IconButton(
                    icon=ft.Icons.CONTENT_COPY,
                    icon_size=20,
                    tooltip=self._get("copy_all", "复制全部"),
                    on_click=lambda _: self._copy_to_clipboard(
                        WhisperService.render_transcript_text(transcript)
                    )
                ),
            ]),
            title_padding=Spacing.MD,
            content=ft.Container(
                content=ft.Column([
                    ft.Container(
                        content=ft.Column([
                            search_field,
                            ft.Container(height=Spacing.SM),
                            ft.Row([
                                summary_text,
                                prev_button,
                                next_button,
                            ], spacing=Spacing.XS, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        ], spacing=0),
                        padding=Spacing.SM,
                        bgcolor=Win11Colors.INFO_CONTAINER,
                        border_radius=BorderRadius.MEDIUM,
                    ),
                    ft.Container(height=Spacing.MD),
                    results_column,
                ], spacing=0),
                width=650,
                padding=Spacing.MD,
                bgcolor=Win11Colors.SURFACE_VARIANT,
                border_radius=BorderRadius.MEDIUM,
            ),
            actions=[
                ft.TextButton(
                    self._get("close", "关闭"),
                    on_click=self._async_handler(self._close_open_dialog, dialog)
                )
            ],
            actions_padding=Spacing.MD,
        )

        self.app.dialog_area.content = dialog
        dialog.open = True
        self.app.dialog_area.update()
        await refresh_detail_rows()

    async def copy_transcript(self, transcript: Transcript):
        """Copy transcript to clipboard."""
        self.page.set_clipboard(WhisperService.render_transcript_text(transcript))
        await self.app.snack_bar.show_snack_bar(
            self._get("copied", "已复制到剪贴板")
        )

    def _copy_to_clipboard(self, text: str):
        """Copy text to clipboard."""
        self.page.set_clipboard(text)

    async def delete_transcript(self, transcript: Transcript):
        """Delete a transcript with confirmation."""
        async def confirm_delete(_):
            if self.transcript_manager.delete(transcript.transcript_id):
                await self.load_transcripts()
                await self.app.snack_bar.show_snack_bar(
                    self._get("deleted", "已删除"),
                    bgcolor=Win11Colors.SUCCESS
                )
            else:
                await self.app.snack_bar.show_snack_bar(
                    self._get("delete_failed", "删除失败")
                )
            await self.close_dialog()

        dialog = ft.AlertDialog(
            title=ft.Row([
                ft.Icon(ft.Icons.WARNING, color=Win11Colors.WARNING),
                ft.Container(width=Spacing.SM),
                ft.Text(
                    self._get("confirm_delete", "确认删除"),
                    size=18,
                    weight=ft.FontWeight.W_500
                ),
            ]),
            title_padding=Spacing.MD,
            content=ft.Column([
                ft.Text(
                    self._get("delete_confirm_msg", "确定要删除这条转写记录吗？"),
                    size=14
                ),
                ft.Container(height=Spacing.SM),
                ft.Text(
                    os.path.basename(transcript.video_file_path),
                    size=12,
                    color=Win11Colors.TEXT_SECONDARY,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS
                ),
            ], spacing=0),
            actions=[
                ft.TextButton(
                    self._get("cancel", "取消"),
                    on_click=self._async_handler(self._close_open_dialog, dialog)
                ),
                ft.ElevatedButton(
                    self._get("confirm", "确定删除"),
                    icon=ft.Icons.DELETE,
                    bgcolor=Win11Colors.ERROR,
                    style=ft.ButtonStyle(
                        bgcolor=Win11Colors.ERROR,
                        color=Win11Colors.TEXT_ON_PRIMARY
                    ),
                    on_click=confirm_delete
                ),
            ],
            actions_padding=Spacing.MD,
        )

        self.app.dialog_area.content = dialog
        dialog.open = True
        self.app.dialog_area.update()

    def _get(self, key: str, default: str = "") -> str:
        """Get translated text with fallback."""
        return self._.get(key, default)
