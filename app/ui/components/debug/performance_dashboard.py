"""
性能监控面板

显示实时性能数据和分析结果
"""
import flet as ft
from typing import Dict, List
from ...utils.logger import logger
from ..utils.performance_monitor import get_performance_monitor, get_performance_profiler


class PerformanceDashboard:
    """性能监控面板"""

    def __init__(self, page: ft.Page):
        """
        初始化性能面板

        Args:
            page: Flet 页面对象
        """
        self.page = page
        self.monitor = get_performance_monitor()
        self.profiler = get_performance_profiler()
        self.visible = False

        self._create_ui()

    def _create_ui(self):
        """创建 UI 组件"""
        self.stats_text = ft.Text("性能统计", size=16, weight=ft.FontWeight.BOLD)
        self.metrics_list = ft.ListView(expand=True, spacing=5)

        self.refresh_button = ft.ElevatedButton(
            text="刷新",
            icon=ft.Icons.REFRESH,
            on_click=self._on_refresh,
        )

        self.clear_button = ft.OutlinedButton(
            text="清除数据",
            icon=ft.Icons.DELETE,
            on_click=self._on_clear,
        )

        self.content = ft.Container(
            content=ft.Column(
                [
                    ft.Row([self.stats_text], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Container(height=20),
                    ft.Row([self.refresh_button, self.clear_button], spacing=10),
                    ft.Container(height=20),
                    ft.Text("性能指标", size=14, weight=ft.FontWeight.BOLD),
                    ft.Container(height=10),
                    self.metrics_list,
                ],
                spacing=0,
            ),
            padding=20,
            width=600,
            height=500,
        )

    def _on_refresh(self, e):
        """刷新按钮点击事件"""
        self.page.run_task(self._update_display)

    def _on_clear(self, e):
        """清除按钮点击事件"""
        self.monitor.clear()
        self.page.run_task(self._update_display)

    async def _update_display(self):
        """更新显示内容"""
        try:
            # 生成报告
            report = self.profiler.generate_report()

            # 更新统计文本
            stats = self.monitor.get_statistics()
            if stats:
                self.stats_text.value = (
                    f"性能统计 ({stats['count']} 次, "
                    f"平均 {stats['avg_duration_ms']:.1f}ms)"
                )

            # 更新指标列表
            slowest = self.monitor.get_slowest_metrics(limit=20)
            items = []
            for metric in slowest:
                item = ft.ListTile(
                    leading=ft.Icon(ft.Icons.TIMER),
                    title=ft.Text(metric['name'], size=12),
                    trailing=ft.Text(f"{metric['duration_ms']:.1f}ms", size=12),
                )
                items.append(item)

            self.metrics_list.controls.clear()
            self.metrics_list.controls.extend(items)
            self.metrics_list.update()

        except Exception as e:
            logger.error(f"Error updating performance display: {e}", exc_info=True)

    def show(self):
        """显示性能面板"""
        if not self.visible:
            self.visible = True
            self.page.dialog.content = self.content
            self.page.dialog.open = True
            self.page.update()
            self.page.run_task(self._update_display)

    def hide(self):
        """隐藏性能面板"""
        if self.visible:
            self.visible = False
            self.page.dialog.open = False
            self.page.update()

    def toggle(self):
        """切换显示/隐藏"""
        if self.visible:
            self.hide()
        else:
            self.show()
