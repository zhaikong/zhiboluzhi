"""
统一错误处理

提供结构化的错误处理策略，确保错误处理的一致性
"""
import asyncio
import logging
from typing import Optional, Callable, Any, Type, Tuple
from functools import wraps


logger = logging.getLogger(__name__)


class ErrorCode:
    """错误代码枚举"""
    # 配置错误 (1000-1099)
    CONFIG_LOAD_FAILED = 1001
    CONFIG_SAVE_FAILED = 1002
    CONFIG_VALIDATION_FAILED = 1003

    # 进程错误 (1100-1199)
    PROCESS_START_FAILED = 1101
    PROCESS_STOP_FAILED = 1102
    PROCESS_TIMEOUT = 1103
    PROCESS_ZOMBIE = 1104

    # 录制错误 (1200-1299)
    RECORDING_START_FAILED = 1201
    RECORDING_STOP_FAILED = 1202
    RECORDING_STREAM_OFFLINE = 1203
    RECORDING_FETCH_FAILED = 1204

    # 文件 I/O 错误 (1300-1399)
    FILE_NOT_FOUND = 1301
    FILE_PERMISSION_DENIED = 1302
    FILE_WRITE_FAILED = 1303
    FILE_READ_FAILED = 1304

    # 网络错误 (1400-1499)
    NETWORK_CONNECTION_FAILED = 1401
    NETWORK_TIMEOUT = 1402
    NETWORK_RATE_LIMITED = 1403

    # 资源错误 (1500-1599)
    RESOURCE_LEAK_DETECTED = 1501
    RESOURCE_CLEANUP_FAILED = 1502
    RESOURCE_EXHAUSTED = 1503


class HandledError(Exception):
    """
    已处理的错误基类

    所有被系统捕获并处理的异常应该继承此类
    """

    def __init__(
        self,
        message: str,
        code: int,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.technical_details = technical_details
        self.troubleshooting_hint = troubleshooting_hint


class ConfigurationError(HandledError):
    """配置相关错误"""

    def __init__(
        self,
        message: str,
        code: int = ErrorCode.CONFIG_LOAD_FAILED,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message, code, technical_details, troubleshooting_hint)


class ProcessError(HandledError):
    """进程相关错误"""

    def __init__(
        self,
        message: str,
        code: int = ErrorCode.PROCESS_START_FAILED,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message, code, technical_details, troubleshooting_hint)


class RecordingError(HandledError):
    """录制相关错误"""

    def __init__(
        self,
        message: str,
        code: int = ErrorCode.RECORDING_START_FAILED,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message, code, technical_details, troubleshooting_hint)


class FileIOError(HandledError):
    """文件 I/O 相关错误"""

    def __init__(
        self,
        message: str,
        code: int = ErrorCode.FILE_NOT_FOUND,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message, code, technical_details, troubleshooting_hint)


class NetworkError(HandledError):
    """网络相关错误"""

    def __init__(
        self,
        message: str,
        code: int = ErrorCode.NETWORK_CONNECTION_FAILED,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message, code, technical_details, troubleshooting_hint)


class ResourceError(HandledError):
    """资源相关错误"""

    def __init__(
        self,
        message: str,
        code: int = ErrorCode.RESOURCE_LEAK_DETECTED,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None
    ):
        super().__init__(message, code, technical_details, troubleshooting_hint)


def safe_execute(
    error_code: int = None,
    default_return: Any = None,
    raise_on_error: bool = False,
    log_error: bool = True
):
    """
    安全执行装饰器

    统一处理函数中的异常，确保错误处理的一致性

    Args:
        error_code: 自定义错误代码
        default_return: 发生错误时的默认返回值
        raise_on_error: 是否重新抛出异常
        log_error: 是否记录错误

    Returns:
        装饰器函数

    Example:
        @safe_execute(error_code=ErrorCode.FILE_READ_FAILED, default_return=None)
        def read_file(path):
            with open(path) as f:
                return f.read()
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except HandledError as e:
                # 已经是已处理的错误，直接传递
                if log_error:
                    logger.error(
                        f"Handled error in {func.__name__}: {e.message}",
                        extra={
                            'code': e.code,
                            'technical_details': e.technical_details,
                            'troubleshooting_hint': e.troubleshooting_hint
                        },
                        exc_info=True
                    )
                if raise_on_error:
                    raise
                return default_return
            except Exception as e:
                # 未处理的异常，包装为 HandledError
                if log_error:
                    logger.error(
                        f"Unhandled error in {func.__name__}: {str(e)}",
                        exc_info=True
                    )
                if raise_on_error:
                    if error_code:
                        raise HandledError(
                            message=str(e),
                            code=error_code,
                            technical_details=repr(e)
                        ) from e
                    else:
                        raise
                return default_return

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except HandledError as e:
                if log_error:
                    logger.error(
                        f"Handled error in {func.__name__}: {e.message}",
                        extra={
                            'code': e.code,
                            'technical_details': e.technical_details,
                            'troubleshooting_hint': e.troubleshooting_hint
                        },
                        exc_info=True
                    )
                if raise_on_error:
                    raise
                return default_return
            except Exception as e:
                if log_error:
                    logger.error(
                        f"Unhandled error in {func.__name__}: {str(e)}",
                        exc_info=True
                    )
                if raise_on_error:
                    if error_code:
                        raise HandledError(
                            message=str(e),
                            code=error_code,
                            technical_details=repr(e)
                        ) from e
                    else:
                        raise
                return default_return

        # 根据函数类型返回对应的包装器
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


def validate_input(
    *validators: Callable[[Any], Tuple[bool, Optional[str]]]
):
    """
    输入验证装饰器

    在函数执行前验证输入参数

    Args:
        validators: 验证函数列表，每个接收参数并返回 (is_valid, error_message)

    Returns:
        装饰器函数

    Example:
        @validate_input(
            lambda url: (url.startswith('http'), "URL must start with http/https"),
            lambda path: (os.path.exists(path), "File does not exist")
        )
        def process_file(url, path):
            # ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 获取参数位置映射
            import inspect
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()

            # 执行所有验证器
            for validator in validators:
                is_valid, error_msg = validator(bound_args.arguments)
                if not is_valid:
                    logger.error(f"Input validation failed for {func.__name__}: {error_msg}")
                    raise ValueError(error_msg)

            return func(*args, **kwargs)

        return wrapper

    return decorator


async def safe_await(
    coro,
    error_code: int = None,
    default_return: Any = None,
    log_error: bool = True
) -> Any:
    """
    安全等待协程

    统一处理协程中的异常

    Args:
        coro: 要等待的协程
        error_code: 自定义错误代码
        default_return: 发生错误时的默认返回值
        log_error: 是否记录错误

    Returns:
        协程的返回值或默认值
    """
    try:
        return await coro
    except HandledError as e:
        if log_error:
            logger.error(
                f"Handled error in coroutine: {e.message}",
                extra={
                    'code': e.code,
                    'technical_details': e.technical_details,
                    'troubleshooting_hint': e.troubleshooting_hint
                },
                exc_info=True
            )
        return default_return
    except Exception as e:
        if log_error:
            logger.error(
                f"Unhandled error in coroutine: {str(e)}",
                exc_info=True
            )
        return default_return
