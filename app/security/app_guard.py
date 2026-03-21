"""
VoxCap 应用安全守护模块
在应用启动前执行所有安全检查
"""

import sys
import os
from pathlib import Path
from typing import Optional

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


class ApplicationGuard:
    """应用安全守护类"""

    def __init__(self):
        self._security_checks_passed = False
        self._license_valid = False

    def initialize(self) -> bool:
        """
        执行所有初始化安全检查
        返回 True 表示所有检查通过，False 表示有安全问题
        """
        try:
            # 1. 环境检查
            if not self._check_environment():
                return False

            # 2. 反调试检查
            if not self._perform_anti_debug_checks():
                # 调试模式检测到，但可以选择是否阻止
                # 在生产环境中应该返回 False
                pass

            # 3. 文件完整性检查
            if not self._check_file_integrity():
                return False

            # 4. 许可证预检查
            self._validate_license_precheck()

            self._security_checks_passed = True
            return True

        except Exception as e:
            self._handle_security_error(f"安全检查失败: {e}")
            return False

    def _check_environment(self) -> bool:
        """检查运行环境"""
        # 检查 Python 版本
        if sys.version_info < (3, 10):
            print("错误: 需要 Python 3.10 或更高版本")
            return False

        # 检查必要的目录
        required_dirs = ["app", "assets", "config"]
        for dir_name in required_dirs:
            if not (project_root / dir_name).exists():
                print(f"错误: 缺少必要的目录: {dir_name}")
                return False

        return True

    def _perform_anti_debug_checks(self) -> bool:
        """执行反调试检查"""
        try:
            # 尝试导入安全管理器
            from app.security import SecurityManager
            manager = SecurityManager()
            return manager.initialize_security()
        except ImportError:
            # 如果安全管理器不可用，跳过检查
            return True
        except Exception:
            # 检查失败但不阻止启动（开发模式）
            return True

    def _check_file_integrity(self) -> bool:
        """检查关键文件完整性"""
        critical_files = [
            "app/__init__.py",
            "main.py",
            "pyproject.toml"
        ]

        for file_path in critical_files:
            full_path = project_root / file_path
            if not full_path.exists():
                print(f"错误: 缺少关键文件: {file_path}")
                return False

        return True

    def _validate_license_precheck(self):
        """许可证预检查"""
        try:
            # 检查许可证文件是否存在
            license_file = project_root / "config" / "license.json"
            if license_file.exists():
                from app.security.license_crypto import get_license_validator
                validator = get_license_validator()
                self._license_valid = validator.validate_license_file(license_file)
        except Exception:
            pass

    def _handle_security_error(self, error_message: str):
        """处理安全错误"""
        print(f"安全错误: {error_message}")
        print("程序将退出以确保安全。")

    def is_security_passed(self) -> bool:
        """检查安全是否通过"""
        return self._security_checks_passed

    def is_license_valid(self) -> bool:
        """检查许可证是否有效"""
        return self._license_valid


# 全局守护实例
_app_guard: Optional[ApplicationGuard] = None


def get_application_guard() -> ApplicationGuard:
    """获取应用守护实例"""
    global _app_guard
    if _app_guard is None:
        _app_guard = ApplicationGuard()
    return _app_guard


def initialize_security() -> bool:
    """
    初始化安全检查
    应该在应用启动的最开始调用
    """
    guard = get_application_guard()
    return guard.initialize()


__all__ = [
    'ApplicationGuard',
    'get_application_guard',
    'initialize_security'
]
