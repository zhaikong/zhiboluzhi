"""
电源管理模块 - 防止系统休眠
在录制期间阻止 Windows 进入休眠状态，确保长时间录制不会被中断。
"""
import sys
from ..utils.logger import logger

# Windows API 常量
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

_sleep_prevented = False


def prevent_sleep() -> bool:
    """
    防止系统休眠（录制开始时调用）
    仅在 Windows 平台生效
    """
    global _sleep_prevented
    
    if sys.platform != "win32":
        return False
    
    try:
        import ctypes
        # 阻止系统休眠，但允许屏幕关闭
        result = ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        )
        if result:
            _sleep_prevented = True
            logger.debug("System sleep prevented during recording")
            return True
        else:
            logger.warning("Failed to prevent system sleep")
            return False
    except Exception as e:
        logger.error(f"Error preventing sleep: {e}")
        return False


def allow_sleep() -> bool:
    """
    恢复正常电源管理（录制结束时调用）
    """
    global _sleep_prevented
    
    if sys.platform != "win32":
        return False
    
    if not _sleep_prevented:
        return True
    
    try:
        import ctypes
        # 恢复正常电源管理
        result = ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        if result:
            _sleep_prevented = False
            logger.debug("System sleep restored after recording")
            return True
        else:
            logger.warning("Failed to restore system sleep")
            return False
    except Exception as e:
        logger.error(f"Error restoring sleep: {e}")
        return False


def is_sleep_prevented() -> bool:
    """检查当前是否处于防休眠状态"""
    return _sleep_prevented
