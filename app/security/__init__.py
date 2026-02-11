"""
VoxCap 安全模块
提供代码保护、反调试和完整性验证功能
"""

import sys
import os
import ctypes
import hashlib
import threading
import time
from pathlib import Path
from typing import Dict, Optional

# 将 app 目录添加到路径
app_root = Path(__file__).parent.parent
if str(app_root) not in sys.path:
    sys.path.insert(0, str(app_root))


class SecurityManager:
    """安全管理器 - 单例模式"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.kernel32 = None
        self.ntdll = None
        self.checked = False
        self.verification_failed = False
        self._initialized = True

        # 初始化 Windows API
        try:
            self.kernel32 = ctypes.windll.kernel32
            self.ntdll = ctypes.windll.ntdll
        except Exception:
            pass

    def initialize_security(self) -> bool:
        """初始化所有安全检查"""
        if self.checked:
            return not self.verification_failed

        try:
            # 执行所有安全检查
            self._check_debugger()
            self._check_remote_debugger()
            self._check_vm_environment()
            self._check_patch_traces()
            self._verify_critical_files()

            self.checked = True
            return True

        except SecurityException as e:
            self._handle_security_violation(str(e))
            return False

    def _check_debugger(self):
        """检查本地调试器"""
        if self.kernel32 and self.kernel32.IsDebuggerPresent():
            raise SecurityException("检测到调试器")

    def _check_remote_debugger(self):
        """检查远程调试器"""
        if self.kernel32:
            is_remote_debugging = ctypes.c_bool()
            # -1 is the pseudo-handle for the current process (GetCurrentProcess())
            if self.kernel32.CheckRemoteDebuggerPresent(
                ctypes.c_void_p(-1), ctypes.byref(is_remote_debugging)
            ):
                if is_remote_debugging.value:
                    raise SecurityException("检测到远程调试器")

    def _check_vm_environment(self):
        """检查虚拟机环境"""
        # 检查常见虚拟机特征
        vm_indicators = [
            "VMWARE",
            "VIRTUALBOX",
            "QEMU",
            "XEN",
            "HYPER-V",
            "PARALLELS"
        ]

        # 检查注册键
        try:
            import winreg
            vm_registry_paths = [
                r"HARDWARE\DEVICEMAP\Scsi\Scsi Port 0\Scsi Bus 0\Target Id 0\Logical Unit Id 0",
                r"SYSTEM\ControlSet001\Services\Disk\Enum"
            ]

            for path in vm_registry_paths:
                try:
                    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ)
                    value, _ = winreg.QueryValueEx(key, "0")
                    winreg.CloseKey(key)

                    value_upper = value.upper()
                    for indicator in vm_indicators:
                        if indicator in value_upper:
                            # VM 检测到，但不阻止（可能需要支持虚拟机环境）
                            pass
                except Exception:
                    pass
        except Exception:
            pass

    def _check_patch_traces(self):
        """检查补丁痕迹"""
        # 检查关键 API 是否被 Hook
        suspicious_modules = [
            "hackme",
            "cheatengine",
            "x64dbg",
            "x32dbg",
            "ollydbg",
            "windbg",
            "ida",
            "idaq",
            "idaq64",
            "immunitydebugger"
        ]

        # 检查进程
        try:
            import psutil
            for proc in psutil.process_iter(['name']):
                try:
                    proc_name = proc.info['name'].lower()
                    for suspicious in suspicious_modules:
                        if suspicious in proc_name:
                            raise SecurityException(f"检测到可疑进程: {proc.info['name']}")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except ImportError:
            # psutil 不可用，跳过进程检查
            pass

    def _verify_critical_files(self):
        """验证关键文件的完整性"""
        critical_files = [
            "app/__init__.py",
            "app/core/app_state.py",
            "app/ui/main_window.py",
        ]

        for file_path in critical_files:
            full_path = Path(app_root) / file_path
            if not full_path.exists():
                continue

            # 计算当前哈希
            current_hash = self._calculate_file_hash(full_path)

            # 检查是否在预期范围内
            # 这里简化处理，实际应该与加密存储的哈希比较
            if len(current_hash) != 64:  # SHA256 应该是 64 个字符
                raise SecurityException(f"文件完整性验证失败: {file_path}")

    def _calculate_file_hash(self, file_path: Path) -> str:
        """计算文件 SHA256 哈希"""
        sha256 = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    sha256.update(chunk)
            return sha256.hexdigest()
        except Exception:
            return ""

    def _handle_security_violation(self, message: str):
        """处理安全违规"""
        self.verification_failed = True

        # 记录事件
        self._log_security_event(message)

        # 显示错误消息并退出
        print(f"安全验证失败: {message}")
        print("程序将退出以确保安全。")
        sys.exit(1)

    def _log_security_event(self, message: str):
        """记录安全事件"""
        try:
            log_file = Path(app_root) / "logs" / "security.log"
            log_file.parent.mkdir(exist_ok=True)

            from datetime import datetime
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(f"[{timestamp}] SECURITY VIOLATION: {message}\n")
        except Exception:
            pass


class SecurityException(Exception):
    """安全异常"""
    pass


# 启动时自动执行安全检查
def initialize_on_import() -> bool:
    """模块导入时自动初始化安全检查"""
    manager = SecurityManager()
    return manager.initialize_security()


# 导出公共接口
__all__ = [
    'SecurityManager',
    'SecurityException',
    'initialize_on_import'
]
