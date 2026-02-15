"""
虚拟化列表组件

使用 ft.ListView 实现虚拟化滚动，支持大量数据的高性能渲染
"""
import flet as ft
from typing import List, Callable, Any, Optional
from ...utils.logger import logger


class VirtualizedList:
    """
    虚拟化列表组件

    只渲染可见项，大幅提升大数据集的滚动性能
    """

    def __init__(
        self,
        items: List[Any],
        item_builder: Callable[[Any], ft.Control],
        item_height: float = 100.0,
        visible_count: int = 20,
        spacing: float = 10.0,
    ):
        """
        初始化虚拟化列表

        Args:
            items: 完整的数据列表
            item_builder: 项目构建函数，接收数据返回控件
            item_height: 单个项目高度（用于计算可见数量）
            visible_count: 可见项目数量
            spacing: 项目间距
        """
        self.items = items
        self.item_builder = item_builder
        self.item_height = item_height
        self.visible_count = visible_count
        self.spacing = spacing
        self.start_index = 0
        self.page_height = 0
        self._list_view = None
        self._update_lock = False

    def get_component(self) -> ft.ListView:
        """
        获取 ListView 组件

        Returns:
            ft.ListView: ListView 组件
        """
        self._list_view = ft.ListView(
            expand=True,
            spacing=self.spacing,
            on_scroll=self._on_scroll,
            controls=self._get_initial_controls(),
        )

        return self._list_view

    def _get_initial_controls(self) -> List[ft.Control]:
        """
        获取初始控件列表

        Returns:
            list[ft.Control]: 初始可见的控件
        """
        # 计算初始可见范围
        end_index = min(self.start_index + self.visible_count, len(self.items))

        # 创建顶部占位符
        top_spacer = ft.Container(height=self.start_index * self.item_height)

        # 创建可见项
        visible_items = [
            self.item_builder(self.items[i])
            for i in range(self.start_index, end_index)
        ]

        # 创建底部占位符
        remaining_count = len(self.items) - end_index
        bottom_spacer = ft.Container(height=remaining_count * self.item_height)

        return [top_spacer, ft.Column(visible_items), bottom_spacer]

    async def _on_scroll(self, e: ft.OnScrollEvent):
        """
        滚动事件处理

        Args:
            e: 滚动事件
        """
        # 防止重复更新
        if self._update_lock:
            return

        if e.event_type == "scroll":
            try:
                # 计算新的起始索引
                scroll_offset = e.pixels
                new_start_index = int(scroll_offset / (self.item_height + self.spacing))

                # 确保索引在有效范围内
                new_start_index = max(0, min(new_start_index, len(self.items) - self.visible_count))

                if new_start_index != self.start_index:
                    self.start_index = new_start_index
                    await self._update_visible_items()
            except Exception as ex:
                logger.error(f"Error handling scroll: {ex}", exc_info=True)

    async def _update_visible_items(self):
        """更新可见项"""
        if not self._list_view:
            return

        self._update_lock = True
        try:
            # 计算新的可见范围
            end_index = min(self.start_index + self.visible_count, len(self.items))

            # 更新控件列表
            new_controls = []

            top_spacer = ft.Container(height=self.start_index * self.item_height)
            visible_items = [
                self.item_builder(self.items[i])
                for i in range(self.start_index, end_index)
            ]
            remaining_count = len(self.items) - end_index
            bottom_spacer = ft.Container(height=remaining_count * self.item_height)

            new_controls.extend([top_spacer, ft.Column(visible_items), bottom_spacer])

            self._list_view.controls = new_controls
            self._list_view.update()

            logger.debug(f"Updated visible items: {self.start_index} to {end_index}")

        except Exception as e:
            logger.error(f"Error updating visible items: {e}", exc_info=True)
        finally:
            self._update_lock = False

    def update_items(self, items: List[Any]):
        """
        更新数据列表

        Args:
            items: 新的数据列表
        """
        self.items = items
        self.start_index = 0

    def get_visible_range(self) -> tuple:
        """
        获取当前可见范围

        Returns:
            tuple: (start_index, end_index)
        """
        end_index = min(self.start_index + self.visible_count, len(self.items))
        return (self.start_index, end_index)

    def scroll_to_index(self, index: int):
        """
        滚动到指定索引

        Args:
            index: 目标索引
        """
        if 0 <= index < len(self.items):
            self.start_index = max(0, index - self.visible_count // 2)
            logger.debug(f"Scrolling to index: {index}")


class LazyLoadingList(VirtualizedList):
    """
    懒加载列表

    在虚拟化列表基础上，支持分页加载更多数据
    """

    def __init__(
        self,
        item_builder: Callable[[Any], ft.Control],
        load_more_callback: Callable[[int], List[Any]],
        item_height: float = 100.0,
        page_size: int = 20,
        initial_items: List[Any] = None,
    ):
        """
        初始化懒加载列表

        Args:
            item_builder: 项目构建函数
            load_more_callback: 加载更多数据的回调函数，接收页码返回数据列表
            item_height: 单个项目高度
            page_size: 每页数据量
            initial_items: 初始数据列表
        """
        items = initial_items if initial_items is not None else []
        super().__init__(
            items=items,
            item_builder=item_builder,
            item_height=item_height,
            visible_count=page_size,
        )

        self.load_more_callback = load_more_callback
        self.page_size = page_size
        self.current_page = 0
        self.has_more = True
        self.loading = False

    async def load_next_page(self):
        """
        加载下一页数据

        Returns:
            bool: 是否成功加载
        """
        if self.loading or not self.has_more:
            return False

        self.loading = True

        try:
            self.current_page += 1
            new_items = await self.load_more_callback(self.current_page)

            if new_items:
                self.items.extend(new_items)
                logger.info(f"Loaded page {self.current_page}: {len(new_items)} items")

                if len(new_items) < self.page_size:
                    self.has_more = False

                return True
            else:
                self.has_more = False
                return False

        except Exception as e:
            logger.error(f"Error loading page {self.current_page}: {e}", exc_info=True)
            return False
        finally:
            self.loading = False

    async def _on_scroll(self, e: ft.OnScrollEvent):
        """
        滚动事件处理（支持懒加载）

        Args:
            e: 滚动事件
        """
        # 先处理基础滚动
        await super()._on_scroll(e)

        # 检查是否需要加载更多
        start, end = self.get_visible_range()
        if end >= len(self.items) - self.visible_count // 2:
            if self.has_more and not self.loading:
                await self.load_next_page()
