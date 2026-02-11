"""
Recording Error Diagnostics

This module provides diagnostic and troubleshooting capabilities
for recording errors, helping users understand and resolve issues.
"""
import shutil
import subprocess
from typing import Optional, Dict, Any, List
from ...models.recording.recording_error_model import RecordingErrorDetail, RecordingErrorType
from ...utils.logger import logger


class RecordingErrorDiagnostics:
    """
    Diagnostic helper for recording errors.

    Provides methods to:
    - Analyze error details
    - Generate diagnostic reports
    - Provide troubleshooting suggestions
    - Check system requirements
    """

    # Error category mappings
    ERROR_CATEGORIES = {
        # Stream detection errors
        RecordingErrorType.STREAM_FETCH_FAILED: "stream_detection",
        RecordingErrorType.STREAM_OFFLINE: "stream_detection",
        RecordingErrorType.STREAM_URL_INVALID: "stream_detection",
        RecordingErrorType.STREAM_NOT_SUPPORTED: "stream_detection",
        RecordingErrorType.STREAM_API_ERROR: "stream_detection",
        RecordingErrorType.STREAM_RATE_LIMITED: "stream_detection",
        RecordingErrorType.STREAM_AUTH_REQUIRED: "stream_detection",
        RecordingErrorType.STREAM_GEO_BLOCKED: "stream_detection",

        # FFmpeg errors
        RecordingErrorType.FFMPEG_NOT_INSTALLED: "ffmpeg",
        RecordingErrorType.FFMPEG_START_FAILED: "ffmpeg",
        RecordingErrorType.FFMPEG_PROCESS_ERROR: "ffmpeg",
        RecordingErrorType.FFMPEG_INVALID_PARAMS: "ffmpeg",
        RecordingErrorType.FFMPEG_CODEC_ERROR: "ffmpeg",
        RecordingErrorType.FFMPEG_NETWORK_ERROR: "ffmpeg",

        # Direct download errors
        RecordingErrorType.DIRECT_DOWNLOAD_FAILED: "network",
        RecordingErrorType.DIRECT_DOWNLOAD_HTTP_ERROR: "network",
        RecordingErrorType.DIRECT_DOWNLOAD_TIMEOUT: "network",

        # Quick recording errors
        RecordingErrorType.QUICK_RECORDING_FAILED: "recording",
        RecordingErrorType.QUICK_RECORDING_INTERRUPTED: "recording",

        # System errors
        RecordingErrorType.DISK_SPACE_INSUFFICIENT: "system",
        RecordingErrorType.OUTPUT_DIRECTORY_ERROR: "system",
        RecordingErrorType.PERMISSION_DENIED: "system",
        RecordingErrorType.NETWORK_CONNECTION_ERROR: "network",
        RecordingErrorType.PROXY_ERROR: "network",

        # Unknown
        RecordingErrorType.UNKNOWN_ERROR: "unknown",
    }

    # Troubleshooting suggestions by error type
    TROUBLESHOOTING_SUGGESTIONS = {
        RecordingErrorType.STREAM_FETCH_FAILED: [
            "检查直播间地址是否正确",
            "确认主播是否正在开播",
            "尝试在浏览器中打开直播间链接",
            "检查网络连接是否正常"
        ],
        RecordingErrorType.STREAM_OFFLINE: [
            "确认主播是否正在直播",
            "可稍后重试",
            "关注主播以获取开播通知"
        ],
        RecordingErrorType.STREAM_URL_INVALID: [
            "检查直播间地址格式是否正确",
            "确保链接完整（包含协议头如 https://）",
            "尝试从直播间页面复制链接"
        ],
        RecordingErrorType.STREAM_NOT_SUPPORTED: [
            "该平台暂不支持录制",
            "联系开发者添加对该平台的支持",
            "查看支持的平台列表"
        ],
        RecordingErrorType.STREAM_API_ERROR: [
            "可能是平台API限流或维护中",
            "请稍后重试",
            "如果持续出现，请检查平台是否有访问限制"
        ],
        RecordingErrorType.STREAM_RATE_LIMITED: [
            "请求过于频繁，已被平台限流",
            "减少检测频率",
            "增加循环时间间隔",
            "稍后重试"
        ],
        RecordingErrorType.STREAM_AUTH_REQUIRED: [
            "该直播间需要登录或Cookie认证",
            "在设置中配置对应平台的Cookie",
            "确保Cookie有效且未过期"
        ],
        RecordingErrorType.STREAM_GEO_BLOCKED: [
            "该直播间存在地区限制",
            "尝试使用代理",
            "配置代理服务器地址"
        ],
        RecordingErrorType.FFMPEG_NOT_INSTALLED: [
            "未安装FFmpeg",
            "下载并安装FFmpeg",
            "确保FFmpeg在系统PATH中",
            "运行 'ffmpeg -version' 验证安装"
        ],
        RecordingErrorType.FFMPEG_START_FAILED: [
            "检查FFmpeg是否正确安装",
            "验证FFmpeg命令参数是否有效",
            "检查输出目录是否有写入权限",
            "查看日志获取详细错误信息"
        ],
        RecordingErrorType.FFMPEG_PROCESS_ERROR: [
            "可能是流地址失效",
            "检查网络连接是否稳定",
            "流服务器可能返回错误",
            "尝试重新开始录制"
        ],
        RecordingErrorType.FFMPEG_NETWORK_ERROR: [
            "检查网络连接",
            "验证代理配置是否正确",
            "检查防火墙设置",
            "尝试关闭代理后重试"
        ],
        RecordingErrorType.DIRECT_DOWNLOAD_FAILED: [
            "检查流地址是否有效",
            "验证网络连接",
            "尝试使用FFmpeg方式录制",
            "关闭FLV直接下载选项"
        ],
        RecordingErrorType.QUICK_RECORDING_FAILED: [
            "录制在启动后很快失败",
            "可能是流地址在检测后失效",
            "检查网络稳定性",
            "尝试增加检测间隔"
        ],
        RecordingErrorType.DISK_SPACE_INSUFFICIENT: [
            "清理磁盘空间",
            "更改录制保存路径",
            "删除不需要的录制文件",
            "检查磁盘剩余空间"
        ],
        RecordingErrorType.OUTPUT_DIRECTORY_ERROR: [
            "检查输出目录是否存在",
            "验证目录写入权限",
            "确保路径格式正确",
            "尝试使用默认路径"
        ],
        RecordingErrorType.PERMISSION_DENIED: [
            "检查文件/目录权限",
            "以管理员身份运行程序",
            "更改保存路径到用户目录",
            "检查防病毒软件是否阻止"
        ],
        RecordingErrorType.NETWORK_CONNECTION_ERROR: [
            "检查网络连接",
            "验证代理设置",
            "检查防火墙配置",
            "尝试使用其他网络"
        ],
        RecordingErrorType.PROXY_ERROR: [
            "检查代理地址是否正确",
            "验证代理服务器可用",
            "尝试关闭代理",
            "检查代理认证配置"
        ],
        RecordingErrorType.UNKNOWN_ERROR: [
            "查看日志获取详细信息",
            "重启程序后重试",
            "检查系统资源",
            "联系技术支持"
        ],
    }

    @staticmethod
    def check_ffmpeg_installed() -> Dict[str, Any]:
        """
        Check if FFmpeg is installed and accessible.

        Returns:
            Dict with keys:
            - installed: bool
            - version: str or None
            - path: str or None
            - error: str or None
        """
        result = {
            "installed": False,
            "version": None,
            "path": None,
            "error": None
        }

        try:
            # Check if ffmpeg is in PATH
            ffmpeg_path = shutil.which("ffmpeg")
            if not ffmpeg_path:
                result["error"] = "FFmpeg not found in PATH"
                return result

            result["path"] = ffmpeg_path

            # Get version
            process = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )

            if process.returncode == 0:
                # Extract version from first line
                first_line = process.stdout.split('\n')[0]
                result["version"] = first_line
                result["installed"] = True
            else:
                result["error"] = f"FFmpeg returned error code: {process.returncode}"

        except subprocess.TimeoutExpired:
            result["error"] = "FFmpeg command timed out"
        except FileNotFoundError:
            result["error"] = "FFmpeg executable not found"
        except Exception as e:
            result["error"] = f"Error checking FFmpeg: {str(e)}"

        return result

    @staticmethod
    def check_disk_space(path: str) -> Dict[str, Any]:
        """
        Check available disk space for a given path.

        Returns:
            Dict with keys:
            - path: str
            - available_gb: float
            - total_gb: float
            - sufficient: bool
            - error: str or None
        """
        result = {
            "path": path,
            "available_gb": 0,
            "total_gb": 0,
            "sufficient": True,
            "error": None
        }

        try:
            usage = shutil.disk_usage(path)
            result["available_gb"] = usage.free / (1024 ** 3)
            result["total_gb"] = usage.total / (1024 ** 3)
            result["sufficient"] = usage.free > (1024 ** 3)  # At least 1 GB

        except Exception as e:
            result["error"] = f"Error checking disk space: {str(e)}"

        return result

    @staticmethod
    def get_error_category(error_type: RecordingErrorType) -> str:
        """
        Get the category for an error type.

        Args:
            error_type: The error type to categorize

        Returns:
            Category string: stream_detection, ffmpeg, network, recording, system, or unknown
        """
        return RecordingErrorDiagnostics.ERROR_CATEGORIES.get(
            error_type,
            "unknown"
        )

    @staticmethod
    def get_troubleshooting_suggestions(error_type: RecordingErrorType) -> List[str]:
        """
        Get troubleshooting suggestions for an error type.

        Args:
            error_type: The error type to get suggestions for

        Returns:
            List of suggestion strings
        """
        return RecordingErrorDiagnostics.TROUBLESHOOTING_SUGGESTIONS.get(
            error_type,
            RecordingErrorDiagnostics.TROUBLESHOOTING_SUGGESTIONS[RecordingErrorType.UNKNOWN_ERROR]
        )

    @classmethod
    def analyze_error(cls, error_detail: Optional[RecordingErrorDetail]) -> Dict[str, Any]:
        """
        Analyze an error detail and provide comprehensive diagnostics.

        Args:
            error_detail: The error detail to analyze

        Returns:
            Dict with analysis results including:
            - error_type: str
            - category: str
            - severity: str
            - suggestions: List[str]
            - system_checks: Dict
        """
        if not error_detail:
            return {
                "error_type": "None",
                "category": "unknown",
                "severity": "info",
                "suggestions": ["没有可用的错误详情"],
                "system_checks": {}
            }

        error_type = error_detail.error_type
        category = cls.get_error_category(error_type)

        # Determine severity based on category
        severity_map = {
            "stream_detection": "warning",
            "ffmpeg": "error",
            "network": "warning",
            "recording": "error",
            "system": "error",
            "unknown": "warning"
        }
        severity = severity_map.get(category, "warning")

        # Get suggestions
        suggestions = cls.get_troubleshooting_suggestions(error_type)

        # Add custom hint if available
        if error_detail.troubleshooting_hint:
            suggestions.insert(0, error_detail.troubleshooting_hint)

        # Run system checks based on category
        system_checks = {}

        if category == "ffmpeg" or error_type == RecordingErrorType.FFMPEG_NOT_INSTALLED:
            system_checks["ffmpeg"] = cls.check_ffmpeg_installed()

        if category == "system":
            # Try to get output path from context
            output_path = error_detail.context.get("path")
            if output_path:
                system_checks["disk_space"] = cls.check_disk_space(output_path)

        return {
            "error_type": error_type.value,
            "category": category,
            "severity": severity,
            "message": error_detail.message,
            "technical_details": error_detail.technical_details,
            "suggestions": suggestions,
            "system_checks": system_checks,
            "context": error_detail.context
        }

    @classmethod
    def generate_diagnostic_report(cls, error_detail: Optional[RecordingErrorDetail]) -> str:
        """
        Generate a human-readable diagnostic report.

        Args:
            error_detail: The error detail to report on

        Returns:
            Formatted diagnostic report string
        """
        analysis = cls.analyze_error(error_detail)

        report_lines = [
            "=" * 50,
            "录制错误诊断报告",
            "=" * 50,
            ""
        ]

        if not error_detail:
            report_lines.append("没有可用的错误详情")
            return "\n".join(report_lines)

        # Error information
        report_lines.extend([
            f"错误类型: {analysis['error_type']}",
            f"错误分类: {analysis['category']}",
            f"严重程度: {analysis['severity']}",
            f"错误信息: {analysis['message']}",
            ""
        ])

        # Technical details
        if analysis.get('technical_details'):
            report_lines.extend([
                "技术详情:",
                analysis['technical_details'],
                ""
            ])

        # Context
        if analysis.get('context'):
            report_lines.append("上下文信息:")
            for key, value in analysis['context'].items():
                report_lines.append(f"  {key}: {value}")
            report_lines.append("")

        # System checks
        if analysis.get('system_checks'):
            report_lines.append("系统检查:")
            for check_name, check_result in analysis['system_checks'].items():
                report_lines.append(f"  {check_name}:")
                for key, value in check_result.items():
                    report_lines.append(f"    {key}: {value}")
            report_lines.append("")

        # Suggestions
        if analysis.get('suggestions'):
            report_lines.extend([
                "故障排除建议:",
                ""
            ])
            for i, suggestion in enumerate(analysis['suggestions'], 1):
                report_lines.append(f"  {i}. {suggestion}")

        report_lines.append("")
        report_lines.append("=" * 50)

        return "\n".join(report_lines)

    @classmethod
    def get_error_summary(cls, error_detail: Optional[RecordingErrorDetail]) -> str:
        """
        Get a brief one-line error summary.

        Args:
            error_detail: The error detail to summarize

        Returns:
            Brief error summary string
        """
        if not error_detail:
            return "未知错误"

        error_type = error_detail.error_type

        # Map error types to user-friendly summaries
        summaries = {
            RecordingErrorType.STREAM_FETCH_FAILED: "无法获取直播流",
            RecordingErrorType.STREAM_OFFLINE: "主播未开播",
            RecordingErrorType.STREAM_URL_INVALID: "地址格式错误",
            RecordingErrorType.STREAM_NOT_SUPPORTED: "平台不支持",
            RecordingErrorType.STREAM_API_ERROR: "平台接口错误",
            RecordingErrorType.STREAM_RATE_LIMITED: "请求过于频繁",
            RecordingErrorType.STREAM_AUTH_REQUIRED: "需要认证",
            RecordingErrorType.STREAM_GEO_BLOCKED: "地区限制",
            RecordingErrorType.FFMPEG_NOT_INSTALLED: "FFmpeg未安装",
            RecordingErrorType.FFMPEG_START_FAILED: "FFmpeg启动失败",
            RecordingErrorType.FFMPEG_PROCESS_ERROR: "录制过程出错",
            RecordingErrorType.DIRECT_DOWNLOAD_FAILED: "下载失败",
            RecordingErrorType.QUICK_RECORDING_FAILED: "录制快速失败",
            RecordingErrorType.DISK_SPACE_INSUFFICIENT: "磁盘空间不足",
            RecordingErrorType.OUTPUT_DIRECTORY_ERROR: "输出目录错误",
            RecordingErrorType.PERMISSION_DENIED: "权限不足",
            RecordingErrorType.NETWORK_CONNECTION_ERROR: "网络错误",
            RecordingErrorType.PROXY_ERROR: "代理错误",
        }

        base_summary = summaries.get(error_type, "录制错误")

        # Add additional context from error message if available
        if error_detail.message and error_detail.message != base_summary:
            return f"{base_summary}: {error_detail.message}"

        return base_summary
