"""
Recording Error Model

This module defines error types and details for recording failures,
providing structured information about what went wrong during recording.
"""
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class RecordingErrorType(Enum):
    """Types of recording errors that can occur."""

    # Stream detection errors (100-199)
    STREAM_FETCH_FAILED = "STREAM_FETCH_FAILED"  # Cannot fetch stream info
    STREAM_OFFLINE = "STREAM_OFFLINE"  # Stream is not live
    STREAM_URL_INVALID = "STREAM_URL_INVALID"  # Invalid URL format
    STREAM_NOT_SUPPORTED = "STREAM_NOT_SUPPORTED"  # Platform not supported
    STREAM_API_ERROR = "STREAM_API_ERROR"  # Platform API error
    STREAM_RATE_LIMITED = "STREAM_RATE_LIMITED"  # API rate limit exceeded
    STREAM_AUTH_REQUIRED = "STREAM_AUTH_REQUIRED"  # Authentication required
    STREAM_GEO_BLOCKED = "STREAM_GEO_BLOCKED"  # Geo-restriction

    # FFmpeg errors (200-299)
    FFMPEG_NOT_INSTALLED = "FFMPEG_NOT_INSTALLED"  # FFmpeg not found
    FFMPEG_START_FAILED = "FFMPEG_START_FAILED"  # Failed to start FFmpeg
    FFMPEG_PROCESS_ERROR = "FFMPEG_PROCESS_ERROR"  # FFmpeg process error
    FFMPEG_INVALID_PARAMS = "FFMPEG_INVALID_PARAMS"  # Invalid FFmpeg parameters
    FFMPEG_CODEC_ERROR = "FFMPEG_CODEC_ERROR"  # Codec not supported
    FFMPEG_NETWORK_ERROR = "FFMPEG_NETWORK_ERROR"  # Network error during recording

    # Direct download errors (300-399)
    DIRECT_DOWNLOAD_FAILED = "DIRECT_DOWNLOAD_FAILED"  # Direct FLV download failed
    DIRECT_DOWNLOAD_HTTP_ERROR = "DIRECT_DOWNLOAD_HTTP_ERROR"  # HTTP error during download
    DIRECT_DOWNLOAD_TIMEOUT = "DIRECT_DOWNLOAD_TIMEOUT"  # Download timeout

    # Quick recording errors (400-499)
    QUICK_RECORDING_FAILED = "QUICK_RECORDING_FAILED"  # Recording failed within 25 seconds
    QUICK_RECORDING_INTERRUPTED = "QUICK_RECORDING_INTERRUPTED"  # Interrupted during start

    # System errors (500-599)
    DISK_SPACE_INSUFFICIENT = "DISK_SPACE_INSUFFICIENT"  # Not enough disk space
    OUTPUT_DIRECTORY_ERROR = "OUTPUT_DIRECTORY_ERROR"  # Output directory issue
    PERMISSION_DENIED = "PERMISSION_DENIED"  # Permission denied
    NETWORK_CONNECTION_ERROR = "NETWORK_CONNECTION_ERROR"  # Network connection issue
    PROXY_ERROR = "PROXY_ERROR"  # Proxy configuration error

    # Unknown errors
    UNKNOWN_ERROR = "UNKNOWN_ERROR"  # Unknown error type


class RecordingErrorDetail:
    """
    Detailed information about a recording error.

    This class captures structured error information including:
    - Error type (categorized)
    - Error message (human-readable)
    - Technical details (for debugging)
    - Timestamp
    - Troubleshooting suggestions
    """

    def __init__(
        self,
        error_type: RecordingErrorType,
        message: str,
        technical_details: Optional[str] = None,
        troubleshooting_hint: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize error detail.

        Args:
            error_type: The type of error that occurred
            message: Human-readable error message
            technical_details: Technical details for debugging
            troubleshooting_hint: Suggestion for fixing the error
            context: Additional context information (e.g., URL, platform)
        """
        self.error_type = error_type
        self.message = message
        self.technical_details = technical_details
        self.troubleshooting_hint = troubleshooting_hint
        self.context = context or {}
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        """Convert error detail to dictionary for serialization."""
        return {
            "error_type": self.error_type.value if isinstance(self.error_type, RecordingErrorType) else self.error_type,
            "message": self.message,
            "technical_details": self.technical_details,
            "troubleshooting_hint": self.troubleshooting_hint,
            "context": self.context,
            "timestamp": self.timestamp
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RecordingErrorDetail":
        """Create error detail from dictionary."""
        error_type_value = data.get("error_type", RecordingErrorType.UNKNOWN_ERROR.value)
        try:
            error_type = RecordingErrorType(error_type_value)
        except ValueError:
            error_type = RecordingErrorType.UNKNOWN_ERROR

        return cls(
            error_type=error_type,
            message=data.get("message", ""),
            technical_details=data.get("technical_details"),
            troubleshooting_hint=data.get("troubleshooting_hint"),
            context=data.get("context", {})
        )

    @classmethod
    def create_stream_fetch_failed(
        cls,
        url: str,
        platform: Optional[str] = None,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for failed stream fetch."""
        context = {"url": url}
        if platform:
            context["platform"] = platform

        return cls(
            error_type=RecordingErrorType.STREAM_FETCH_FAILED,
            message="无法获取直播流信息",
            technical_details=details or f"Failed to fetch stream data from: {url}",
            troubleshooting_hint="请检查直播间地址是否正确，确认主播是否正在开播",
            context=context
        )

    @classmethod
    def create_stream_offline(
        cls,
        url: str,
        platform: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for offline stream."""
        context = {"url": url}
        if platform:
            context["platform"] = platform

        return cls(
            error_type=RecordingErrorType.STREAM_OFFLINE,
            message="主播未开播或直播已结束",
            technical_details=f"Stream is not available: {url}",
            troubleshooting_hint="请确认主播是否正在直播，可稍后重试",
            context=context
        )

    @classmethod
    def create_stream_url_invalid(
        cls,
        url: str
    ) -> "RecordingErrorDetail":
        """Create error for invalid stream URL."""
        return cls(
            error_type=RecordingErrorType.STREAM_URL_INVALID,
            message="直播间地址格式无效",
            technical_details=f"Invalid URL format: {url}",
            troubleshooting_hint="请检查直播间地址格式是否正确，确保链接完整",
            context={"url": url}
        )

    @classmethod
    def create_stream_not_supported(
        cls,
        url: str,
        platform: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for unsupported platform."""
        context = {"url": url}
        if platform:
            context["platform"] = platform

        return cls(
            error_type=RecordingErrorType.STREAM_NOT_SUPPORTED,
            message="暂不支持该平台录制",
            technical_details=f"Platform not supported for URL: {url}",
            troubleshooting_hint="请联系开发者添加对该平台的支持",
            context=context
        )

    @classmethod
    def create_stream_api_error(
        cls,
        url: str,
        platform: str,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for platform API error."""
        return cls(
            error_type=RecordingErrorType.STREAM_API_ERROR,
            message="平台接口错误，无法获取直播信息",
            technical_details=details or f"Platform API error for {platform}: {url}",
            troubleshooting_hint="可能是平台API限流或维护，请稍后重试",
            context={"url": url, "platform": platform}
        )

    @classmethod
    def create_stream_rate_limited(
        cls,
        platform: str
    ) -> "RecordingErrorDetail":
        """Create error for rate limiting."""
        return cls(
            error_type=RecordingErrorType.STREAM_RATE_LIMITED,
            message="请求过于频繁，已被平台限流",
            technical_details=f"Rate limit exceeded for platform: {platform}",
            troubleshooting_hint="请减少检测频率或稍后重试",
            context={"platform": platform}
        )

    @classmethod
    def create_stream_auth_required(
        cls,
        platform: str,
        url: str
    ) -> "RecordingErrorDetail":
        """Create error for authentication requirement."""
        platform_norm = (platform or "unknown").lower()
        if platform_norm == "douyin":
            # Douyin commonly shows "risk control" or captcha when missing cookies.
            # Present a direct next-step so users can resolve quickly.
            message = "需要 Cookie/请稍后重试"
            hint = "到 设置 -> Cookies -> Douyin 粘贴浏览器 Cookie；如刚触发风控，请等待一段时间后再试"
        else:
            message = "该直播间需要登录或Cookie认证"
            hint = "请在设置中配置对应平台的Cookie"
        return cls(
            error_type=RecordingErrorType.STREAM_AUTH_REQUIRED,
            message=message,
            technical_details=f"Authentication required for {platform}: {url}",
            troubleshooting_hint=hint,
            context={"platform": platform, "url": url}
        )

    @classmethod
    def create_stream_geo_blocked(
        cls,
        url: str
    ) -> "RecordingErrorDetail":
        """Create error for geo-restriction."""
        return cls(
            error_type=RecordingErrorType.STREAM_GEO_BLOCKED,
            message="该直播间存在地区限制",
            technical_details=f"Geo-restricted stream: {url}",
            troubleshooting_hint="该直播间可能在您的地区无法访问，请尝试使用代理",
            context={"url": url}
        )

    @classmethod
    def create_ffmpeg_not_installed(cls) -> "RecordingErrorDetail":
        """Create error for FFmpeg not installed."""
        return cls(
            error_type=RecordingErrorType.FFMPEG_NOT_INSTALLED,
            message="未安装FFmpeg",
            technical_details="FFmpeg executable not found in PATH",
            troubleshooting_hint="请先安装FFmpeg并确保其在系统PATH中",
            context={}
        )

    @classmethod
    def create_ffmpeg_start_failed(
        cls,
        command: str,
        error_message: str
    ) -> "RecordingErrorDetail":
        """Create error for FFmpeg start failure."""
        return cls(
            error_type=RecordingErrorType.FFMPEG_START_FAILED,
            message="FFmpeg启动失败",
            technical_details=f"Failed to start FFmpeg: {error_message}\nCommand: {command}",
            troubleshooting_hint="请检查FFmpeg是否正确安装，命令参数是否有效",
            context={"command": command, "error": error_message}
        )

    @classmethod
    def create_ffmpeg_process_error(
        cls,
        return_code: int,
        stderr: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for FFmpeg process error."""
        # Extract first line of stderr for summary
        stderr_summary = None
        if stderr:
            lines = stderr.decode() if isinstance(stderr, bytes) else stderr
            stderr_summary = lines.split('\n')[0] if lines else None

        return cls(
            error_type=RecordingErrorType.FFMPEG_PROCESS_ERROR,
            message="FFmpeg录制过程出错",
            technical_details=f"FFmpeg exited with code {return_code}" + (f": {stderr_summary}" if stderr_summary else ""),
            troubleshooting_hint="可能是流地址失效或网络断开，请检查直播状态和网络连接",
            context={"return_code": return_code, "stderr": stderr_summary}
        )

    @classmethod
    def create_ffmpeg_network_error(
        cls,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for FFmpeg network error."""
        return cls(
            error_type=RecordingErrorType.FFMPEG_NETWORK_ERROR,
            message="网络连接错误，无法获取直播流",
            technical_details=details or "Network error while fetching stream",
            troubleshooting_hint="请检查网络连接和代理设置",
            context={}
        )

    @classmethod
    def create_direct_download_failed(
        cls,
        url: str,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for direct download failure."""
        return cls(
            error_type=RecordingErrorType.DIRECT_DOWNLOAD_FAILED,
            message="直接下载直播流失败",
            technical_details=details or f"Failed to download stream from: {url}",
            troubleshooting_hint="请检查流地址是否有效，网络连接是否正常",
            context={"url": url}
        )

    @classmethod
    def create_quick_recording_failed(
        cls,
        duration: float,
        url: str
    ) -> "RecordingErrorDetail":
        """Create error for quick recording failure."""
        return cls(
            error_type=RecordingErrorType.QUICK_RECORDING_FAILED,
            message=f"录制在{duration:.1f}秒内失败",
            technical_details=f"Recording failed within {duration:.1f} seconds for: {url}",
            troubleshooting_hint="可能是流地址在检测后很快失效，或网络不稳定",
            context={"duration": duration, "url": url}
        )

    @classmethod
    def create_disk_space_insufficient(
        cls,
        required_space: Optional[str] = None,
        available_space: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for insufficient disk space."""
        message = "磁盘空间不足，无法录制"
        if available_space:
            message += f" (剩余: {available_space})"

        return cls(
            error_type=RecordingErrorType.DISK_SPACE_INSUFFICIENT,
            message=message,
            technical_details=f"Insufficient disk space" + (f" (available: {available_space})" if available_space else ""),
            troubleshooting_hint="请清理磁盘空间或更改录制保存路径",
            context={"available_space": available_space, "required_space": required_space}
        )

    @classmethod
    def create_output_directory_error(
        cls,
        path: str,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for output directory issue."""
        return cls(
            error_type=RecordingErrorType.OUTPUT_DIRECTORY_ERROR,
            message="输出目录错误，无法保存录制",
            technical_details=details or f"Cannot write to output directory: {path}",
            troubleshooting_hint="请检查输出目录是否存在且有写入权限",
            context={"path": path}
        )

    @classmethod
    def create_permission_denied(
        cls,
        resource: str,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for permission denied."""
        return cls(
            error_type=RecordingErrorType.PERMISSION_DENIED,
            message=f"权限不足: {resource}",
            technical_details=details or f"Permission denied for resource: {resource}",
            troubleshooting_hint="请检查文件/目录权限，或以管理员身份运行程序",
            context={"resource": resource}
        )

    @classmethod
    def create_network_connection_error(
        cls,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for network connection issue."""
        return cls(
            error_type=RecordingErrorType.NETWORK_CONNECTION_ERROR,
            message="网络连接错误",
            technical_details=details or "Failed to establish network connection",
            troubleshooting_hint="请检查网络连接和防火墙设置",
            context={}
        )

    @classmethod
    def create_proxy_error(
        cls,
        proxy_address: str,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for proxy configuration issue."""
        return cls(
            error_type=RecordingErrorType.PROXY_ERROR,
            message="代理配置错误",
            technical_details=details or f"Proxy error: {proxy_address}",
            troubleshooting_hint="请检查代理地址是否正确，或尝试关闭代理",
            context={"proxy_address": proxy_address}
        )

    @classmethod
    def create_unknown_error(
        cls,
        message: str,
        details: Optional[str] = None
    ) -> "RecordingErrorDetail":
        """Create error for unknown error type."""
        return cls(
            error_type=RecordingErrorType.UNKNOWN_ERROR,
            message=message or "未知错误",
            technical_details=details or "An unknown error occurred",
            troubleshooting_hint="请查看日志获取更多信息",
            context={}
        )
