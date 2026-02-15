"""
性能监控和时间追踪

提供渲染时间追踪和性能分析工具
"""
import time
import asyncio
from typing import Dict, List, Callable, Optional, Any
from functools import wraps
from dataclasses import dataclass, field
from ...utils.logger import logger


@dataclass
class PerformanceMetric:
    """性能指标数据类"""

    name: str
    start_time: float
    end_time: Optional[float] = None
    duration_ms: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def complete(self):
        """完成指标记录"""
        if self.end_time is None:
            self.end_time = time.time()
            self.duration_ms = (self.end_time - self.start_time) * 1000

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'name': self.name,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'duration_ms': self.duration_ms,
            'metadata': self.metadata,
        }


class PerformanceMonitor:
    """
    性能监控器

    追踪和分析应用性能
    """

    def __init__(self, max_metrics: int = 1000):
        """
        初始化性能监控器

        Args:
            max_metrics: 保存的最大指标数量
        """
        self.metrics: List[PerformanceMetric] = []
        self.max_metrics = max_metrics
        self.categories: Dict[str, List[PerformanceMetric]] = {}

    def start_metric(self, name: str, **metadata) -> PerformanceMetric:
        """
        开始性能指标记录

        Args:
            name: 指标名称
            **metadata: 元数据

        Returns:
            PerformanceMetric: 性能指标对象
        """
        metric = PerformanceMetric(name=name, start_time=time.time(), metadata=metadata)
        self.metrics.append(metric)
        return metric

    def end_metric(self, metric: PerformanceMetric):
        """
        结束性能指标记录

        Args:
            metric: 性能指标对象
        """
        metric.complete()

        # 分类存储
        category = metric.metadata.get('category', 'general')
        if category not in self.categories:
            self.categories[category] = []
        self.categories[category].append(metric)

        # 限制指标数量
        if len(self.metrics) > self.max_metrics:
            self.metrics.pop(0)

        logger.debug(f"Metric completed: {metric.name} - {metric.duration_ms:.2f}ms")

    def get_statistics(self, category: str = None) -> Dict[str, Any]:
        """
        获取性能统计

        Args:
            category: 指标分类（可选）

        Returns:
            dict: 统计数据
        """
        metrics = self.categories.get(category, self.metrics) if category else self.metrics

        if not metrics:
            return {}

        durations = [m.duration_ms for m in metrics if m.duration_ms is not None]

        if not durations:
            return {}

        return {
            'count': len(metrics),
            'total_duration_ms': sum(durations),
            'avg_duration_ms': sum(durations) / len(durations),
            'min_duration_ms': min(durations),
            'max_duration_ms': max(durations),
            'p95_duration_ms': sorted(durations)[int(len(durations) * 0.95)] if len(durations) > 20 else None,
            'p99_duration_ms': sorted(durations)[int(len(durations) * 0.99)] if len(durations) > 100 else None,
        }

    def get_slowest_metrics(self, category: str = None, limit: int = 10) -> List[Dict[str, Any]]:
        """
        获取最慢的指标

        Args:
            category: 指标分类
            limit: 返回数量

        Returns:
            list: 最慢的指标列表
        """
        metrics = self.categories.get(category, self.metrics) if category else self.metrics

        completed = [m for m in metrics if m.duration_ms is not None]
        sorted_metrics = sorted(completed, key=lambda m: m.duration_ms, reverse=True)

        return [m.to_dict() for m in sorted_metrics[:limit]]

    def clear(self):
        """清除所有指标"""
        self.metrics.clear()
        self.categories.clear()


def track_performance(name: str = None, category: str = "general"):
    """
    性能追踪装饰器

    Args:
        name: 指标名称（默认使用函数名）
        category: 指标分类

    Example:
        @track_performance(name="load_recordings", category="data_loading")
        async def load_recordings():
            # ...
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            monitor = get_performance_monitor()

            # 开始追踪
            metric_name = name or func.__name__
            metric = monitor.start_metric(
                metric_name,
                category=category,
                function=func.__name__
            )

            try:
                # 执行函数
                result = await func(*args, **kwargs)
                return result
            finally:
                # 结束追踪
                monitor.end_metric(metric)

        return wrapper
    return decorator


class RenderTimer:
    """
    UI 渲染时间追踪器

    测量 UI 组件的渲染时间
    """

    def __init__(self, name: str, category: str = "rendering"):
        """
        初始化渲染计时器

        Args:
            name: 计时器名称
            category: 指标分类
        """
        self.name = name
        self.category = category
        self.monitor = get_performance_monitor()
        self.metric: Optional[PerformanceMetric] = None

    def __enter__(self):
        """开始计时"""
        self.metric = self.monitor.start_metric(
            f"{self.name}_render",
            category=self.category,
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """结束计时"""
        if self.metric:
            self.monitor.end_metric(self.metric)
        return False


class PerformanceProfiler:
    """
    性能分析器

    提供详细的性能分析功能
    """

    def __init__(self, monitor: PerformanceMonitor):
        """
        初始化性能分析器

        Args:
            monitor: 性能监控器实例
        """
        self.monitor = monitor

    def generate_report(self, category: str = None) -> str:
        """
        生成性能报告

        Args:
            category: 指标分类

        Returns:
            str: 性能报告文本
        """
        stats = self.monitor.get_statistics(category)
        slowest = self.monitor.get_slowest_metrics(category, limit=5)

        report = []
        report.append(f"=== 性能报告 ({category or 'all'}) ===")
        report.append("")

        if stats:
            report.append("总体统计:")
            report.append(f"  总计: {stats['count']} 次")
            report.append(f"  平均耗时: {stats['avg_duration_ms']:.2f}ms")
            report.append(f"  最小耗时: {stats['min_duration_ms']:.2f}ms")
            report.append(f"  最大耗时: {stats['max_duration_ms']:.2f}ms")

            if stats.get('p95_duration_ms'):
                report.append(f"  P95 耗时: {stats['p95_duration_ms']:.2f}ms")
            if stats.get('p99_duration_ms'):
                report.append(f"  P99 耗时: {stats['p99_duration_ms']:.2f}ms")

            report.append("")

        if slowest:
            report.append("最慢的 5 个操作:")
            for i, metric in enumerate(slowest, 1):
                report.append(f"  {i}. {metric['name']}: {metric['duration_ms']:.2f}ms")

        return "\n".join(report)

    def identify_bottlenecks(self, threshold_ms: float = 500.0) -> List[Dict[str, Any]]:
        """
        识别性能瓶颈

        Args:
            threshold_ms: 耗时阈值（毫秒）

        Returns:
            list: 超过阈值的指标列表
        """
        bottlenecks = []

        for category in self.monitor.categories:
            for metric in self.monitor.categories[category]:
                if metric.duration_ms and metric.duration_ms > threshold_ms:
                    bottlenecks.append(metric.to_dict())

        # 按耗时排序
        bottlenecks.sort(key=lambda m: m['duration_ms'], reverse=True)

        return bottlenecks


# 全局单例
_global_performance_monitor = None


def get_performance_monitor(max_metrics: int = 1000) -> PerformanceMonitor:
    """
    获取全局性能监控器实例

    Args:
        max_metrics: 最大保存指标数量

    Returns:
        PerformanceMonitor: 性能监控器实例
    """
    global _global_performance_monitor
    if _global_performance_monitor is None:
        _global_performance_monitor = PerformanceMonitor(max_metrics)
    return _global_performance_monitor


def get_performance_profiler() -> PerformanceProfiler:
    """
    获取性能分析器实例

    Returns:
        PerformanceProfiler: 性能分析器实例
    """
    monitor = get_performance_monitor()
    return PerformanceProfiler(monitor)


async def log_performance_summary():
    """定期输出性能摘要"""
    import asyncio
    from ...utils.logger import logger

    profiler = get_performance_profiler()
    monitor = get_performance_monitor()

    while True:
        await asyncio.sleep(60)  # 每分钟输出一次

        if monitor.metrics:
            logger.info("=== 性能摘要 ===")
            logger.info(profiler.generate_report())

            # 识别瓶颈
            bottlenecks = profiler.identify_bottlenecks(threshold_ms=500)
            if bottlenecks:
                logger.warning(f"发现 {len(bottlenecks)} 个性能瓶颈:")
                for i, metric in enumerate(bottlenecks[:3], 1):
                    logger.warning(
                        f"  {i}. {metric['name']}: {metric['duration_ms']:.2f}ms"
                    )
