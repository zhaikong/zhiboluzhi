"""
短视频下载页面

提供短视频下载功能，支持抖音、快手、TikTok 等平台。
"""

import os
import flet as ft
from typing import Optional

from ..base_page import PageBase
from ..design import (
    Win11Colors, Win11DarkColors, Spacing, BorderRadius,
    AnimationDuration, AnimationCurve
)
from ...core.download.video_downloader import VideoDownloader
from ...models.download.download_task_model import DownloadTask, DownloadStatus
from ...utils.app_paths import get_default_download_dir
from ...utils.logger import logger


class DownloadsPage(PageBase):
    """
    短视频下载页面

    功能：
    - 添加下载任务（输入 URL）
    - 显示下载进度
    - 管理下载任务（暂停、取消、删除）
    - 打开文件位置
    """

    def __init__(self, app):
        super().__init__(app)
        self.page_name = "downloads"
        self.app.language_manager.add_observer(self)
        self.load_language()
        self.init()

        # 下载管理器
        self.downloader = VideoDownloader(
            max_concurrent=self.app.settings.user_config.get("max_concurrent_downloads", 3)
        )

        # UI 组件
        self.url_input: Optional[ft.TextField] = None
        self.quality_dropdown: Optional[ft.Dropdown] = None
        self.download_list: Optional[ft.ListView] = None
        self.filter_chips: Optional[ft.Row] = None

        # 当前筛选状态
        self.current_filter = "all"

    def load_language(self):
        language = self.app.language_manager.language
        for key in ("downloads_page", "base"):
            self._.update(language.get(key, {}))

    def init(self):
        pass

    async def load(self):
        """加载下载管理页面"""
        self.content_area.controls.clear()

        is_dark = self.app.page.theme_mode == ft.ThemeMode.DARK

        main_content = ft.Column(
            controls=[
                self._create_header(),
                ft.Container(height=Spacing.LG),
                self._create_url_input_area(),
                ft.Container(height=Spacing.SM),
                ft.Container(
                    content=ft.Text(
                        "默认匿名下载抖音/快手分享链接；抖音解析失败时会自动尝试本机浏览器上下文，不需要手工填写 Cookie。",
                        size=11,
                        color=Win11Colors.TEXT_TERTIARY,
                    ),
                    padding=ft.padding.symmetric(horizontal=Spacing.XL),
                ),
                ft.Container(height=Spacing.SM),
                self._create_filter_area(),
                ft.Container(height=Spacing.SM),
                self._create_download_list_area(),
            ],
            spacing=0,
            expand=True,
        )

        self.content_area.controls.append(main_content)
        self.app.page.update()

        # 刷新任务列表
        await self._refresh_task_list()

    def _create_header(self) -> ft.Container:
        """创建页面标题"""
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(
                        ft.Icons.DOWNLOAD_ROUNDED,
                        size=32,
                        color=Win11Colors.PRIMARY,
                    ),
                    ft.Container(width=Spacing.SM),
                    ft.Column(
                        controls=[
                            ft.Text(
                                "短视频下载",
                                size=24,
                                weight=ft.FontWeight.BOLD,
                                color=Win11Colors.TEXT_PRIMARY,
                            ),
                            ft.Text(
                                "支持输入抖音、快手短视频链接或分享文本进行下载",
                                size=12,
                                color=Win11Colors.TEXT_SECONDARY,
                            ),
                        ],
                        spacing=Spacing.XS,
                    ),
                    ft.Container(expand=True),
                    # 统计信息
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Text(
                                    "进行中",
                                    size=11,
                                    color=Win11Colors.TEXT_SECONDARY,
                                ),
                                ft.Text(
                                    str(self.downloader.get_active_count()),
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=Win11Colors.PRIMARY,
                                ),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ),
                ],
            ),
            padding=ft.padding.symmetric(horizontal=Spacing.XL, vertical=Spacing.MD),
        )

    def _create_url_input_area(self) -> ft.Container:
        """创建 URL 输入区域"""
        self.url_input = ft.TextField(
            hint_text="输入抖音/快手/TikTok 视频链接，或直接粘贴分享文案（默认匿名下载）",
            expand=True,
            border_radius=BorderRadius.MEDIUM,
            height=48,
            text_style=ft.TextStyle(size=14),
            on_submit=self._add_download_on_submit,
        )

        self.quality_dropdown = ft.Dropdown(
            options=[
                ft.dropdown.Option("best", "最佳质量"),
                ft.dropdown.Option("1080p", "1080P"),
                ft.dropdown.Option("720p", "720P"),
                ft.dropdown.Option("480p", "480P"),
            ],
            value="best",
            width=120,
            border_radius=BorderRadius.MEDIUM,
            text_style=ft.TextStyle(size=13),
        )

        return ft.Container(
            content=ft.Row(
                controls=[
                    self.url_input,
                    ft.Container(width=Spacing.SM),
                    self.quality_dropdown,
                    ft.Container(width=Spacing.SM),
                    ft.ElevatedButton(
                        content=ft.Row(
                            controls=[
                                ft.Icon(ft.Icons.ADD_ROUNDED, size=18),
                                ft.Text("添加", size=14),
                            ],
                            spacing=Spacing.XS,
                        ),
                        style=ft.ButtonStyle(
                            bgcolor=Win11Colors.PRIMARY,
                            color=ft.colors.WHITE,
                            padding=ft.padding.symmetric(horizontal=Spacing.LG, vertical=Spacing.SM),
                            shape=ft.RoundedRectangleBorder(radius=BorderRadius.MEDIUM),
                        ),
                        on_click=self._add_download_on_click,
                        height=48,
                    ),
                ],
                spacing=0,
            ),
            padding=ft.padding.symmetric(horizontal=Spacing.XL),
        )

    def _create_filter_area(self) -> ft.Container:
        """创建筛选区域"""
        self.filter_chips = ft.Row(
            controls=[
                ft.Chip(
                    label=ft.Text("全部"),
                    selected=True,
                    on_click=lambda e: self._filter_tasks("all"),
                    bgcolor=ft.colors.with_opacity(0.05, Win11Colors.DIVIDER),
                    selected_color=Win11Colors.PRIMARY,
                    label_style=ft.TextStyle(size=13),
                ),
                ft.Chip(
                    label=ft.Text("下载中"),
                    selected=False,
                    on_click=lambda e: self._filter_tasks("downloading"),
                    bgcolor=ft.colors.with_opacity(0.05, Win11Colors.DIVIDER),
                    selected_color=Win11Colors.PRIMARY,
                    label_style=ft.TextStyle(size=13),
                ),
                ft.Chip(
                    label=ft.Text("已完成"),
                    selected=False,
                    on_click=lambda e: self._filter_tasks("completed"),
                    bgcolor=ft.colors.with_opacity(0.05, Win11Colors.DIVIDER),
                    selected_color=Win11Colors.PRIMARY,
                    label_style=ft.TextStyle(size=13),
                ),
                ft.Chip(
                    label=ft.Text("失败"),
                    selected=False,
                    on_click=lambda e: self._filter_tasks("failed"),
                    bgcolor=ft.colors.with_opacity(0.05, Win11Colors.DIVIDER),
                    selected_color=Win11Colors.PRIMARY,
                    label_style=ft.TextStyle(size=13),
                ),
            ],
            spacing=Spacing.SM,
        )

        return ft.Container(
            content=ft.Row(
                controls=[
                    self.filter_chips,
                    ft.Container(expand=True),
                    ft.TextButton(
                        "清空已完成",
                        icon=ft.Icons.CLEAR_ALL,
                        on_click=self._clear_completed_on_click,
                        style=ft.ButtonStyle(
                            text_style=ft.TextStyle(size=13, color=Win11Colors.TEXT_SECONDARY),
                        ),
                    ),
                ],
            ),
            padding=ft.padding.symmetric(horizontal=Spacing.XL),
        )

    def _create_download_list_area(self) -> ft.Container:
        """创建下载列表区域"""
        self.download_list = ft.ListView(
            expand=True,
            spacing=Spacing.SM,
            first_item_prototype=True,
        )

        empty_state = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Icon(
                        ft.Icons.DOWNLOAD_FOR_OFFLINE_ROUNDED,
                        size=64,
                        color=Win11Colors.TEXT_TERTIARY,
                    ),
                    ft.Container(height=Spacing.MD),
                    ft.Text(
                        "暂无下载任务",
                        size=16,
                        color=Win11Colors.TEXT_SECONDARY,
                    ),
                    ft.Text(
                        "输入视频链接开始下载",
                        size=13,
                        color=Win11Colors.TEXT_TERTIARY,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            expand=True,
        )

        return ft.Container(
            content=ft.Stack(
                controls=[
                    self.download_list,
                    empty_state,
                ],
                expand=True,
            ),
            padding=ft.padding.symmetric(horizontal=Spacing.XL),
            expand=True,
        )

    async def _add_download_on_click(self, e):
        """添加下载任务（按钮点击）"""
        await self._add_download()

    async def _add_download_on_submit(self, e):
        """添加下载任务（回车）"""
        await self._add_download()

    async def _add_download(self):
        """添加下载任务"""
        url = self._extract_url_from_input(self.url_input.value)
        if not url:
            await self.app.snack_bar.show_snack_bar("请输入有效的视频链接", duration=2000)
            return

        quality = self.quality_dropdown.value
        output_dir = (self.app.settings.user_config.get("download_dir") or "").strip() or get_default_download_dir()

        try:
            # 添加下载任务
            task = await self.downloader.add_download(
                url=url,
                output_dir=output_dir,
                quality=quality,
                progress_callback=self._on_task_progress,
            )

            # 清空输入框
            self.url_input.value = ""
            self.url_input.update()

            # 显示成功提示
            await self.app.snack_bar.show_snack_bar(f"已添加下载任务：{task.platform}", duration=2000)

            # 刷新任务列表
            await self._refresh_task_list()

        except Exception as e:
            logger.error(f"Failed to add download: {e}")
            await self.app.snack_bar.show_snack_bar(f"添加失败: {str(e)}", duration=3000)

    def _extract_url_from_input(self, input_text: str) -> str | None:
        """从输入文本中提取 URL（支持从分享文本中提取）"""
        import re

        if not input_text:
            return None

        input_text = input_text.strip()

        # 先过滤掉明显不可下载的推荐页/首页链接
        invalid_patterns = [
            'douyin.com/?',
            'douyin.com/recommend',
            'kuaishou.com/?',
            'kuaishou.com/hot',
        ]
        for pattern in invalid_patterns:
            if pattern in input_text.lower():
                return None

        # 如果输入本身就是有效 URL，直接返回
        url_pattern = re.compile(
            r'^(https?://)?(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}'
            r'\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)$'
        )
        if url_pattern.match(input_text):
            # 补全 https:// 前缀
            if not input_text.startswith('http'):
                input_text = 'https://' + input_text
            return input_text

        # 尝试从分享文本中提取 URL
        url_extract_pattern = re.compile(
            r'(https?://[^\s，,]+|(?:v|vm|vt)\.[a-z0-9.-]+\.[a-z]+/[^\s，,]+)'
        )
        matches = url_extract_pattern.findall(input_text)
        if matches:
            url = matches[0]
            if not url.startswith('http'):
                url = 'https://' + url
            return url

        return None

    def _on_task_progress(self, task: DownloadTask):
        """任务进度回调"""
        # 更新 UI（在主线程中执行）
        if self.app.page and self.download_list:
            # 查找对应的任务卡片并更新
            for card in self.download_list.controls:
                if hasattr(card, 'data') and card.data == task.task_id:
                    # 更新进度
                    self._update_task_card(card, task)
                    break

            # 如果任务状态改变，刷新列表
            if task.status in [DownloadStatus.COMPLETED, DownloadStatus.FAILED]:
                self.app.page.run_task(self._refresh_task_list)

    def _async_handler(self, callback, *args):
        def handler(_):
            self.app.page.run_task(callback, *args)
        return handler

    async def _refresh_task_list(self):
        """刷新任务列表"""
        if not self.download_list:
            return

        # 获取所有任务
        tasks = self.downloader.get_all_tasks()

        # 根据当前筛选过滤
        filtered_tasks = self._filter_tasks_by_status(tasks, self.current_filter)

        # 清空列表
        self.download_list.controls.clear()

        if not filtered_tasks:
            # 显示空状态
            self.download_list.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(
                                ft.Icons.DOWNLOAD_FOR_OFFLINE_ROUNDED,
                                size=64,
                                color=Win11Colors.TEXT_TERTIARY,
                            ),
                            ft.Container(height=Spacing.MD),
                            ft.Text(
                                "暂无下载任务",
                                size=16,
                                color=Win11Colors.TEXT_SECONDARY,
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    expand=True,
                )
            )
        else:
            # 添加任务卡片
            for task_data in filtered_tasks:
                task = self._dict_to_task(task_data)
                self.download_list.controls.append(self._create_task_card(task))

        self.download_list.update()

    def _dict_to_task(self, task_data: dict) -> DownloadTask:
        """将字典转换为 DownloadTask 对象"""
        task = DownloadTask(
            task_id=task_data.get('task_id'),
            url=task_data.get('url'),
            output_dir=task_data.get('output_dir'),
            quality=task_data.get('quality', 'best'),
            platform=task_data.get('platform'),
            title=task_data.get('title'),
            thumbnail=task_data.get('thumbnail'),
        )

        # 恢复状态
        status_str = task_data.get('status', 'pending')
        task.status = DownloadStatus(status_str)
        task.progress = task_data.get('progress', 0)
        task.downloaded_bytes = task_data.get('downloaded_bytes', 0)
        task.total_bytes = task_data.get('total_bytes', 0)
        task.speed = task_data.get('speed', 0)
        task.eta = task_data.get('eta', 0)
        task.filepath = task_data.get('filepath')
        task.error = task_data.get('error')

        return task

    def _create_task_card(self, task: DownloadTask) -> ft.Container:
        """创建任务卡片"""
        # 根据状态确定颜色
        status_colors = {
            DownloadStatus.PENDING: Win11Colors.TEXT_SECONDARY,
            DownloadStatus.DOWNLOADING: Win11Colors.PRIMARY,
            DownloadStatus.PAUSED: ft.colors.ORANGE,
            DownloadStatus.COMPLETED: Win11Colors.SUCCESS,
            DownloadStatus.FAILED: Win11Colors.ERROR,
        }

        status_color = status_colors.get(task.status, Win11Colors.TEXT_PRIMARY)

        # 状态文本
        status_texts = {
            DownloadStatus.PENDING: "等待中",
            DownloadStatus.DOWNLOADING: "下载中",
            DownloadStatus.PAUSED: "已暂停",
            DownloadStatus.COMPLETED: "已完成",
            DownloadStatus.FAILED: "失败",
        }

        status_text = status_texts.get(task.status, "未知")

        return ft.Container(
            content=ft.Column(
                controls=[
                    # 第一行：标题和状态
                    ft.Row(
                        controls=[
                            ft.Icon(
                                ft.Icons.VIDEO_LIBRARY_ROUNDED,
                                size=18,
                                color=status_color,
                            ),
                            ft.Container(width=Spacing.SM),
                            ft.Text(
                                task.title or task.url,
                                size=14,
                                weight=ft.FontWeight.W_500,
                                color=Win11Colors.TEXT_PRIMARY,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                                expand=True,
                            ),
                            ft.Text(
                                f"{task.progress:.1f}%",
                                size=13,
                                weight=ft.FontWeight.BOLD,
                                color=status_color,
                            ),
                        ],
                    ),
                    # 第二行：进度条
                    ft.ProgressBar(
                        value=task.progress / 100,
                        bgcolor=ft.colors.with_opacity(0.1, status_color),
                        color=status_color,
                    ),
                    # 第三行：信息和操作按钮
                    ft.Row(
                        controls=[
                            ft.Text(
                                f"{task.size_str} · {task.speed_str}",
                                size=11,
                                color=Win11Colors.TEXT_SECONDARY,
                            ),
                            ft.Container(expand=True),
                            # 根据状态显示不同的操作按钮
                            self._create_task_actions(task),
                        ],
                    ),
                ],
                spacing=Spacing.XS,
            ),
            padding=Spacing.MD,
            border_radius=BorderRadius.MEDIUM,
            bgcolor=ft.colors.with_opacity(0.03, ft.colors.BLACK),
            data=task.task_id,  # 使用 data 参数存储 task_id
        )

    def _create_task_actions(self, task: DownloadTask) -> ft.Row:
        """创建任务操作按钮"""
        if task.status == DownloadStatus.DOWNLOADING:
            return ft.Row(
                controls=[
                    ft.Text(
                        task.eta_str,
                        size=11,
                        color=Win11Colors.TEXT_SECONDARY,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE_ROUNDED,
                        tooltip="取消",
                        icon_size=16,
                        on_click=self._async_handler(self._cancel_task, task.task_id),
                    ),
                ],
            )
        elif task.status == DownloadStatus.COMPLETED:
            return ft.Row(
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.PLAY_CIRCLE_OUTLINE_ROUNDED,
                        tooltip="打开文件",
                        icon_size=16,
                        on_click=lambda e: self._open_file(task.filepath),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.FOLDER_OPEN_ROUNDED,
                        tooltip="打开目录",
                        icon_size=16,
                        on_click=lambda e: self._open_file_location(task.filepath),
                    ),
                ],
            )
        elif task.status == DownloadStatus.FAILED:
            return ft.Row(
                controls=[
                    ft.Text(
                        task.error or "下载失败",
                        size=11,
                        color=Win11Colors.ERROR,
                        max_lines=1,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.REFRESH_ROUNDED,
                        tooltip="重试",
                        icon_size=16,
                        on_click=self._async_handler(self._retry_task, task),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_ROUNDED,
                        tooltip="删除",
                        icon_size=16,
                        on_click=self._async_handler(self._delete_task, task.task_id),
                    ),
                ],
            )
        else:
            return ft.Row(
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.CLOSE_ROUNDED,
                        tooltip="取消",
                        icon_size=16,
                        on_click=self._async_handler(self._cancel_task, task.task_id),
                    ),
                ],
            )

    def _update_task_card(self, card: ft.Container, task: DownloadTask):
        """更新任务卡片"""
        # 找到进度条并更新
        for control in card.content.controls:
            if isinstance(control, ft.ProgressBar):
                control.value = task.progress / 100
                control.update()
                break

    def _filter_tasks(self, filter_type: str):
        """筛选任务"""
        self.current_filter = filter_type

        # 更新 chip 选中状态
        for chip in self.filter_chips.controls:
            chip.selected = (chip.label.value == self._get_filter_label(filter_type))

        self.filter_chips.update()

        # 刷新任务列表
        if self.app.page:
            self.app.page.run_task(self._refresh_task_list)

    def _get_filter_label(self, filter_type: str) -> str:
        """获取筛选标签"""
        labels = {
            "all": "全部",
            "downloading": "下载中",
            "completed": "已完成",
            "failed": "失败",
        }
        return labels.get(filter_type, "全部")

    def _filter_tasks_by_status(self, tasks: list, filter_type: str) -> list:
        """根据状态筛选任务"""
        if filter_type == "all":
            return tasks

        status_map = {
            "downloading": [DownloadStatus.DOWNLOADING.value, DownloadStatus.PENDING.value],
            "completed": [DownloadStatus.COMPLETED.value],
            "failed": [DownloadStatus.FAILED.value],
        }

        valid_statuses = status_map.get(filter_type, [])
        return [t for t in tasks if t.get('status') in valid_statuses]

    async def _cancel_task(self, task_id: str):
        """取消任务"""
        success = await self.downloader.cancel_download(task_id)
        if success:
            await self.app.snack_bar.show_snack_bar("任务已取消", duration=2000)
            await self._refresh_task_list()
        else:
            await self.app.snack_bar.show_snack_bar("取消失败", duration=2000)

    async def _retry_task(self, task: DownloadTask):
        """重试任务"""
        try:
            # 重新添加任务
            await self.downloader.add_download(
                url=task.url,
                output_dir=task.output_dir,
                quality=task.quality,
                platform=task.platform,
                title=task.title,
                thumbnail=task.thumbnail,
            )
            await self.app.snack_bar.show_snack_bar("已重新添加任务", duration=2000)
            await self._refresh_task_list()
        except Exception as e:
            await self.app.snack_bar.show_snack_bar(f"重试失败: {str(e)}", duration=2000)

    async def _delete_task(self, task_id: str):
        """删除任务"""
        # 从失败列表中移除
        self.downloader.failed_downloads = [
            t for t in self.downloader.failed_downloads if t.task_id != task_id
        ]
        await self._refresh_task_list()

    def _open_file_location(self, filepath: str):
        """打开文件位置"""
        if not filepath or not os.path.exists(filepath):
            self.app.page.run_task(self.app.snack_bar.show_snack_bar, "文件不存在", None, 2000)
            return

        try:
            if os.name == "nt":  # Windows
                os.startfile(os.path.dirname(filepath))
            else:  # macOS/Linux
                import subprocess
                subprocess.run(["open", os.path.dirname(filepath)])
        except Exception as e:
            logger.error(f"Failed to open file location: {e}")
            self.app.page.run_task(self.app.snack_bar.show_snack_bar, "打开失败", None, 2000)

    def _open_file(self, filepath: str):
        """直接打开下载完成的文件。"""
        if not filepath or not os.path.exists(filepath):
            self.app.page.run_task(self.app.snack_bar.show_snack_bar, "下载完成但文件未找到", None, 2000)
            return

        try:
            if os.name == "nt":
                os.startfile(filepath)
            else:
                import subprocess
                subprocess.run(["open", filepath], check=False)
        except Exception as e:
            logger.error(f"Failed to open file: {e}")
            self.app.page.run_task(self.app.snack_bar.show_snack_bar, "文件打开失败", None, 2000)

    async def _clear_completed_on_click(self, e):
        """清空已完成的任务"""
        count = self.downloader.clear_completed()
        if count > 0:
            await self.app.snack_bar.show_snack_bar(f"已清除 {count} 个已完成任务", duration=2000)
            await self._refresh_task_list()
        else:
            await self.app.snack_bar.show_snack_bar("没有可清除的任务", duration=2000)
