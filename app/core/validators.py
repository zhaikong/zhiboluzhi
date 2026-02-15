"""
输入验证工具

提供 URL、文件路径等用户输入的安全验证
"""
import os
import re
from typing import Optional, List
from urllib.parse import urlparse


class ValidationError(Exception):
    """验证错误"""
    pass


def validate_url(url: str, allowed_schemes: Optional[List[str]] = None) -> bool:
    """
    验证 URL 格式

    Args:
        url: 要验证的 URL
        allowed_schemes: 允许的协议列表，如 ['http', 'https']

    Returns:
        bool: URL 是否有效

    Raises:
        ValidationError: URL 格式无效时
    """
    if not url or not isinstance(url, str):
        raise ValidationError("URL must be a non-empty string")

    try:
        result = urlparse(url)
        if not result.scheme or not result.netloc:
            raise ValidationError(f"Invalid URL format: {url}")

        if allowed_schemes and result.scheme not in allowed_schemes:
            raise ValidationError(
                f"URL scheme must be one of {allowed_schemes}, got: {result.scheme}"
            )

        return True
    except Exception as e:
        if isinstance(e, ValidationError):
            raise
        raise ValidationError(f"URL validation failed: {e}")


def validate_file_path(
    path: str,
    must_exist: bool = False,
    allowed_extensions: Optional[List[str]] = None,
    check_readable: bool = False,
    check_writable: bool = False
) -> bool:
    """
    验证文件路径

    Args:
        path: 要验证的文件路径
        must_exist: 文件是否必须存在
        allowed_extensions: 允许的文件扩展名列表，如 ['.mp4', '.ts']
        check_readable: 是否检查可读权限
        check_writable: 是否检查可写权限

    Returns:
        bool: 路径是否有效

    Raises:
        ValidationError: 路径无效时
    """
    if not path or not isinstance(path, str):
        raise ValidationError("File path must be a non-empty string")

    # 检查路径遍历攻击
    if '..' in path or path.startswith('/'):
        raise ValidationError(f"Potentially malicious path: {path}")

    # 检查文件扩展名
    if allowed_extensions:
        ext = os.path.splitext(path)[1].lower()
        if ext not in allowed_extensions:
            raise ValidationError(
                f"File extension must be one of {allowed_extensions}, got: {ext}"
            )

    # 检查文件是否存在
    if must_exist and not os.path.exists(path):
        raise ValidationError(f"File does not exist: {path}")

    # 检查可读权限
    if check_readable and os.path.exists(path):
        if not os.access(path, os.R_OK):
            raise ValidationError(f"File is not readable: {path}")

    # 检查可写权限
    if check_writable:
        parent_dir = os.path.dirname(path) or '.'
        if not os.access(parent_dir, os.W_OK):
            raise ValidationError(f"Directory is not writable: {parent_dir}")

    return True


def validate_live_stream_url(url: str) -> bool:
    """
    验证直播流 URL

    Args:
        url: 直播流 URL

    Returns:
        bool: URL 是否是有效的直播流 URL

    Raises:
        ValidationError: URL 无效时
    """
    # 基本URL验证
    validate_url(url, allowed_schemes=['http', 'https', 'rtmp', 'rtmps'])

    # 检查是否包含已知的直播平台域名
    known_platforms = [
        'live.douyin.com', 'live.douyin.cn',
        'live.kuaishou.com', 'live.kuaishou.cn',
        'live.bilibili.com',
        'huya.com',
        'douyu.com',
        'yy.com',
        'tiktok.com',
        'youtube.com',
        'twitch.tv',
        'x.com',  # Twitter
    ]

    url_lower = url.lower()
    for platform in known_platforms:
        if platform in url_lower:
            return True

    # 即使不是已知平台，也允许（通过基本验证即可）
    return True


def validate_file_name(filename: str, max_length: int = 255) -> bool:
    """
    验证文件名

    Args:
        filename: 文件名
        max_length: 最大长度

    Returns:
        bool: 文件名是否有效

    Raises:
        ValidationError: 文件名无效时
    """
    if not filename or not isinstance(filename, str):
        raise ValidationError("Filename must be a non-empty string")

    # 检查长度
    if len(filename) > max_length:
        raise ValidationError(
            f"Filename too long: {len(filename)} > {max_length}"
        )

    # 检查非法字符（Windows）
    illegal_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    for char in illegal_chars:
        if char in filename:
            raise ValidationError(
                f"Filename contains illegal character: {char}"
            )

    # 检查保留名称
    reserved_names = [
        'CON', 'PRN', 'AUX', 'NUL',
        'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
        'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
    ]
    name_without_ext = os.path.splitext(filename)[0].upper()
    if name_without_ext in reserved_names:
        raise ValidationError(f"Filename is a reserved name: {name_without_ext}")

    return True


def validate_directory_path(
    path: str,
    must_exist: bool = False,
    create_if_missing: bool = False
) -> bool:
    """
    验证目录路径

    Args:
        path: 要验证的目录路径
        must_exist: 目录是否必须存在
        create_if_missing: 如果目录不存在是否创建

    Returns:
        bool: 路径是否有效

    Raises:
        ValidationError: 路径无效时
    """
    if not path or not isinstance(path, str):
        raise ValidationError("Directory path must be a non-empty string")

    # 检查路径遍历攻击
    if '..' in path:
        raise ValidationError(f"Potentially malicious path: {path}")

    if must_exist or create_if_missing:
        if not os.path.exists(path):
            if create_if_missing:
                try:
                    os.makedirs(path, exist_ok=True)
                except OSError as e:
                    raise ValidationError(f"Failed to create directory: {e}")
            else:
                raise ValidationError(f"Directory does not exist: {path}")

    # 如果存在，检查是否是目录
    if os.path.exists(path) and not os.path.isdir(path):
        raise ValidationError(f"Path is not a directory: {path}")

    return True


def validate_command(command: str) -> bool:
    """
    验证命令字符串安全性

    Args:
        command: 要验证的命令

    Returns:
        bool: 命令是否安全

    Raises:
        ValidationError: 命令不安全时
    """
    if not command or not isinstance(command, str):
        raise ValidationError("Command must be a non-empty string")

    # 检查危险的命令注入字符
    dangerous_patterns = [
        r'[;&|`$]',  # 命令分隔符和替换
        r'\$\([^)]*\)',  # 命令替换
        r'`[^`]*`',  # 命令替换
        r'\|.*\|',  # 管道
    ]

    for pattern in dangerous_patterns:
        if re.search(pattern, command):
            raise ValidationError(
                f"Command contains potentially dangerous pattern: {pattern}"
            )

    # 检查是否尝试访问环境变量
    if re.search(r'\$\{?\w+\}?', command):
        raise ValidationError("Command contains variable reference")

    return True


def sanitize_path(path: str) -> str:
    """
    清理路径，移除危险字符

    Args:
        path: 要清理的路径

    Returns:
        清理后的安全路径
    """
    # 移除路径遍历
    clean_path = path.replace('..', '').replace('./', '').replace('.\\', '')

    # 限制路径长度
    if len(clean_path) > 260:  # Windows MAX_PATH
        clean_path = clean_path[:260]

    return clean_path


def validate_proxy_address(proxy: str) -> bool:
    """
    验证代理地址

    Args:
        proxy: 代理地址

    Returns:
        bool: 代理地址是否有效

    Raises:
        ValidationError: 代理地址无效时
    """
    if not proxy or not isinstance(proxy, str):
        raise ValidationError("Proxy address must be a non-empty string")

    # 支持的格式：http://host:port, socks5://host:port
    try:
        result = urlparse(proxy)
        if result.scheme not in ['http', 'https', 'socks4', 'socks5']:
            raise ValidationError(
                f"Proxy scheme must be one of http, https, socks4, socks5, got: {result.scheme}"
            )

        # 检查端口号
        if result.port is None or not (1 <= result.port <= 65535):
            raise ValidationError(f"Invalid port number in proxy address: {proxy}")

        return True
    except ValidationError:
        raise
    except Exception as e:
        raise ValidationError(f"Proxy validation failed: {e}")
