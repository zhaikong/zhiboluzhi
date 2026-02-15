"""
录制卡片组件（重构版）

将原本 569 行的单文件拆分为多个可维护的子组件
"""
import flet as ft
from typing import Dict, Any
from .....utils.logger import logger

from .card_container import CardContainer
from .card_header import CardHeader
from .action_buttons import ActionButtons
from .status_display import StatusDisplay


class RecordingCard:
    """
    录制卡片组件（重构版）

    组合多个子组件构建完整的录制卡片
    """

    def __init__(self, app, language_dict: Dict[str, str]):
        """
        初始化卡片组件

        Args:
            app: 应用实例
            language_dict: 语言字典
        """
        self.app = app
        self._ = language_dict

    def create_card(
        self,
        recording,
        on_card_click: callable,
        on_record_click: callable,
        on_edit_click: callable,
        on_preview_click: callable,
        on_monitor_click: callable,
        on_delete_click: callable,
        on_folder_click: callable,
        on_info_click: callable,
    ) -> Dict[str, Any]:
        """
        创建完整的卡片

        Args:
            recording: 录制对象
            on_card_click: 卡片点击事件
            on_record_click: 录制按钮点击事件
            on_edit_click: 编辑按钮点击事件
            on_preview_click: 预览按钮点击事件
            on_monitor_click: 监控按钮点击事件
            on_delete_click: 删除按钮点击事件
            on_folder_click: 文件夹按钮点击事件
            on_info_click: 信息按钮点击事件

        Returns:
            dict: 包含所有控件的字典
        """
        # 1. 获取数据
        display_title = self._get_display_title(recording)
        duration_text = self.app.record_manager.get_duration(recording)
        speed_text = recording.speed

        # 2. 创建状态徽章
        status_config = RecordingCardState.get_status_label_config(recording, self._)
        if status_config:
            status_badge = StatusDisplay.create_status_badge(
                text=status_config["text"],
                bgcolor=status_config["bgcolor"],
                text_color=status_config["text_color"]
            )
            status_label = ft.Container(content=[status_badge])
        else:
            status_label = None

        # 3. 创建头部
        header_row = CardHeader.create(
            display_title=display_title,
            status_config=status_config,
            status_label=status_label
        )

        # 4. 创建状态显示
        duration_label = StatusDisplay.create_duration_label(duration_text)
        speed_label = StatusDisplay.create_speed_label(speed_text)

        # 5. 创建按钮
        record_icon = self.get_icon_for_recording_state(recording)
        record_tip = self.get_tip_for_recording_state(recording)

        monitor_icon = self.get_icon_for_monitor_state(recording)
        monitor_tip = self.get_tip_for_monitor_state(recording)

        record_button = ActionButtons.create_record_button(
            icon=record_icon,
            tooltip=record_tip,
            on_click=lambda e, rec=recording: on_record_click(e, rec)
        )

        folder_button = ActionButtons.create_folder_button(
            tooltip=self._["open_folder"],
            on_click=lambda e, rec=recording: on_folder_click(e, rec)
        )

        info_button = ActionButtons.create_info_button(
            tooltip=self._["recording_info"],
            on_click=lambda e, rec=recording: on_info_click(e, rec)
        )

        preview_button = ActionButtons.create_preview_button(
            tooltip=self._["preview_video"],
            on_click=lambda e, rec=recording: on_preview_click(e, rec)
        )

        edit_button = ActionButtons.create_edit_button(
            tooltip=self._["edit_recording_config"],
            on_click=lambda e, rec=recording: on_edit_click(e, rec)
        )

        monitor_button = ActionButtons.create_monitor_button(
            icon=monitor_icon,
            tooltip=monitor_tip,
            on_click=lambda e, rec=recording: on_monitor_click(e, rec)
        )

        delete_button = ActionButtons.create_delete_button(
            tooltip=self._["delete_monitor"],
            on_click=lambda e, rec=recording: on_delete_click(e, rec)
        )

        # 6. 创建按钮组
        button_row = ActionButtons.create_button_group(
            record_button=record_button,
            folder_button=folder_button,
            info_button=info_button,
            preview_button=preview_button,
            edit_button=edit_button,
            monitor_button=monitor_button,
            delete_button=delete_button
        )

        # 7. 创建卡片内容
        card_content = ft.Column(
            [
                header_row,
                duration_label,
                speed_label,
                button_row
            ],
            spacing=2,
            tight=True
        )

        # 8. 创建卡片容器
        card = CardContainer.create(
            content=card_content,
            on_click=lambda e, rec=recording: on_card_click(e, rec),
            bgcolor=self._get_card_background_color(recording),
            border_color=self._get_card_border_color(recording),
            is_selected=recording.selected
        )

        return {
            "card": card,
            "display_title_label": display_title,
            "duration_label": duration_label,
            "speed_label": speed_label,
            "record_button": record_button,
            "folder_button": folder_button,
            "info_button": info_button,
            "preview_button": preview_button,
            "edit_button": edit_button,
            "monitor_button": monitor_button,
            "delete_button": delete_button,
            "status_label": status_label,
        }

    def _get_display_title(self, recording) -> str:
        """获取显示标题"""
        status_prefix = ""
        if not recording.monitor_status:
            status_prefix = f"[{self._['monitor_stopped']}] "
        return f"{status_prefix}{recording.title}"

    def _get_card_background_color(self, recording):
        """获取卡片背景颜色"""
        is_dark_mode = self.app.page.theme_mode == ft.ThemeMode.DARK
        if recording.selected:
            return ft.Colors.GREY_800 if is_dark_mode else ft.Colors.GREY_400
        return None

    @staticmethod
    def _get_card_border_color(recording):
        """获取卡片边框颜色"""
        return RecordingCardState.get_border_color(recording)

    @staticmethod
    def get_icon_for_recording_state(recording):
        """获取录制状态图标"""
        return RecordingCardState.get_recording_icon(recording)

    @staticmethod
    def get_tip_for_recording_state(recording):
        """获取录制状态提示"""
        return "停止录制" if recording.is_recording else "开始录制"

    @staticmethod
    def get_icon_for_monitor_state(recording):
        """获取监控状态图标"""
        return RecordingCardState.get_monitor_icon(recording)

    def get_tip_for_monitor_state(self, recording):
        """获取监控状态提示"""
        return self._["stop_monitor"] if recording.monitor_status else self._["start_monitor"]
