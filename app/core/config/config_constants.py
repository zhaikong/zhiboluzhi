"""
配置常量

集中管理硬编码的配置值，便于维护和修改
"""
from typing import Dict, Any


class ConfigConstants:
    """配置常量类"""

    # 录制器相关
    RECORDER_STOP_TIMEOUT_SECONDS = 5.0  # 录制器停止超时时间
    RECORDER_CLEANUP_TIMEOUT_HOURS = 2.0  # 录制器清理超时（小时）

    # 后台任务相关
    BACKGROUND_TASK_TIMEOUT_MINUTES = 5.0  # 后台任务超时（分钟）
    BACKGROUND_TASK_EMPTY_WAIT_SECONDS = 0.5  # 任务队列为空时的等待时间

    # 进程管理相关
    PROCESS_WAIT_TIMEOUT_SECONDS = 10.0  # 进程等待超时
    PROCESS_TERMINATE_TIMEOUT_SECONDS = 5.0  # 进程终止超时
    PROCESS_KILL_TIMEOUT_SECONDS = 15.0  # 进程强制kill超时

    # 录制相关
    MIN_VALID_RECORDING_DURATION_SECONDS = 25  # 最小有效录制时长
    FILE_READY_CHECK_RETRIES = 5  # 文件就绪检查重试次数
    FILE_READY_CHECK_DELAY_SECONDS = 1.0  # 文件就绪检查延迟

    # 配置缓存相关
    CONFIG_CACHE_TTL_SECONDS = 60.0  # 配置缓存生存时间（秒）

    # FFmpeg 相关
    FFMPEG_WAIT_FOR_EXIT_SECONDS = 30.0  # FFmpeg 等待退出时间
    FFMPEG_COMMUNICATION_TIMEOUT_SECONDS = 30.0  # FFmpeg 通信超时

    # 自定义脚本相关
    SCRIPT_EXECUTION_TIMEOUT_SECONDS = 300.0  # 脚本执行超时（5分钟）

    # 视频转换相关
    VIDEO_CONVERSION_TIMEOUT_SECONDS = 1800.0  # 视频转换超时（30分钟）

    # 清理相关
    RESOURCE_CLEANUP_INTERVAL_SECONDS = 1800.0  # 资源清理间隔（30分钟）
    CLEANUP_COUNTER_THRESHOLD = 10  # 清理计数器阈值

    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> 'ConfigConstants':
        """
        从配置字典创建常量对象

        Args:
            config: 配置字典

        Returns:
            ConfigConstants: 配置常量对象
        """
        constants = cls()

        # 录制器相关
        constants.RECORDER_STOP_TIMEOUT_SECONDS = config.get(
            'recorder_stop_timeout',
            constants.RECORDER_STOP_TIMEOUT_SECONDS
        )
        constants.RECORDER_CLEANUP_TIMEOUT_HOURS = config.get(
            'recorder_cleanup_timeout_hours',
            constants.RECORDER_CLEANUP_TIMEOUT_HOURS
        )

        # 后台任务相关
        constants.BACKGROUND_TASK_TIMEOUT_MINUTES = config.get(
            'background_task_timeout_minutes',
            constants.BACKGROUND_TASK_TIMEOUT_MINUTES
        )

        # 进程管理相关
        constants.PROCESS_WAIT_TIMEOUT_SECONDS = config.get(
            'process_wait_timeout_seconds',
            constants.PROCESS_WAIT_TIMEOUT_SECONDS
        )

        # 录制相关
        constants.MIN_VALID_RECORDING_DURATION_SECONDS = config.get(
            'min_valid_recording_duration_seconds',
            constants.MIN_VALID_RECORDING_DURATION_SECONDS
        )
        constants.FILE_READY_CHECK_RETRIES = config.get(
            'file_ready_check_retries',
            constants.FILE_READY_CHECK_RETRIES
        )
        constants.FILE_READY_CHECK_DELAY_SECONDS = config.get(
            'file_ready_check_delay_seconds',
            constants.FILE_READY_CHECK_DELAY_SECONDS
        )

        # 配置缓存相关
        constants.CONFIG_CACHE_TTL_SECONDS = config.get(
            'config_cache_ttl_seconds',
            constants.CONFIG_CACHE_TTL_SECONDS
        )

        return constants


# 默认常量实例
DEFAULT_CONSTANTS = ConfigConstants()
