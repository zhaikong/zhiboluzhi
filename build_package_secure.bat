@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo   VoxCap 安全打包脚本 (商业级保护)
echo ========================================
echo.

REM ===== 配置区域 =====
set "VERSION=1.0.0"
set "PRODUCT_NAME=VoxCap"
set "DIST_DIR=dist"
set "BUILD_TEMP=build_temp"
set "PYARMOR_LICENSE=pyarmor-license.lic"

REM 颜色定义
set "GREEN=[92m"
set "RED=[91m"
set "YELLOW=[93m"
set "RESET=[0m"

echo %GREEN%[步骤 1/8]%RESET% 检查环境依赖...
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo %RED%[错误]%RESET% 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

REM 检查 Flet CLI
flet --version >nul 2>&1
if errorlevel 1 (
    echo %YELLOW%[警告]%RESET% Flet CLI 未安装，正在安装...
    pip install flet
)

REM 检查 PyArmor
pyarmor --version >nul 2>&1
if errorlevel 1 (
    echo %YELLOW%[警告]%RESET% PyArmor 未安装，正在安装...
    pip install pyarmor
)

echo %GREEN%[√]%RESET% 环境检查完成
echo.

echo %GREEN%[步骤 2/8]%RESET% 清理旧的构建文件...
echo.
if exist "%DIST_DIR%" rd /s /q "%DIST_DIR%"
if exist "%BUILD_TEMP%" rd /s /q "%BUILD_TEMP%"
if exist "pyarmor-dist" rd /s /q "pyarmor-dist"
if exist "*.spec" del /q "*.spec"
echo %GREEN%[√]%RESET% 清理完成
echo.

echo %GREEN%[步骤 3/8]%RESET% 复制项目文件到临时目录...
echo.
mkdir "%BUILD_TEMP%"

REM 复制核心文件
xcopy /E /I /Y app "%BUILD_TEMP%\app" >nul
xcopy /E /I /Y assets "%BUILD_TEMP%\assets" >nul
xcopy /E /I /Y config "%BUILD_TEMP%\config" >nul
xcopy /E /I /Y locales "%BUILD_TEMP%\locales" >nul
xcopy /E /I /Y vendor "%BUILD_TEMP%\vendor" >nul
xcopy /E /I /Y tools "%BUILD_TEMP%\tools" >nul

REM 复制配置文件
copy /Y main.py "%BUILD_TEMP%\" >nul
copy /Y pyproject.toml "%BUILD_TEMP%\" >nul
copy /Y README.md "%BUILD_TEMP%\" >nul

REM 排除不需要的文件
del /s /q "%BUILD_TEMP%\tools\*.py" 2>nul
del /s /q "%BUILD_TEMP%\tools\logs\*" 2>nul
del /s /q "%BUILD_TEMP%\__pycache__\*" 2>nul
for /d /r "%BUILD_TEMP%" %%d in (__pycache__) do @rd /s /q "%%d" 2>nul

echo %GREEN%[√]%RESET% 文件复制完成
echo.

echo %GREEN%[步骤 4/8]%RESET% 应用代码混淆保护...
echo.

REM 使用 PyArmor 保护核心模块
pyarmor gen --output pyarmor-dist ^
    --enable-jit ^
    --enable-rft ^
    --mixed-str-mode ^
    --assert-call ^
    --assert-import ^
    app/__init__.py ^
    app/core/*.py ^
    app/ui/*.py ^
    app/licensing/*.py

if errorlevel 1 (
    echo %RED%[错误]%RESET% PyArmor 混淆失败
    pause
    exit /b 1
)

REM 将混淆后的代码复制回临时目录
xcopy /E /I /Y pyarmor-dist\app "%BUILD_TEMP%\app" >nul

echo %GREEN%[√]%RESET% 代码混淆完成
echo.

echo %GREEN%[步骤 5/8]%RESET% 注入反调试保护...
echo.

REM 创建反调试模块
(
echo import sys
echo import os
echo import ctypes
echo import hashlib
echo from pathlib import Path
echo.
echo # 反调试保护
echo class AntiDebug:
echo     def __init__(self):
echo         self.kernel32 = ctypes.windll.kernel32
echo         self.checked = False
echo.
echo     def check_debugger(self):
echo         """检查是否有调试器附加"""
echo         if self.kernel32.IsDebuggerPresent():
echo             self._trigger_protection()
echo.
echo     def check_remote_debugger(self):
echo         """检查远程调试"""
echo         self.kernel32.CheckRemoteDebuggerPresent.restype = ctypes.c_bool
echo         if self.kernel32.CheckRemoteDebuggerPresent(None, False):
echo             self._trigger_protection()
echo.
echo     def check_vm(self):
echo         """检查是否在虚拟机中运行"""
echo         vm_checks = [
echo             "vmware", "virtualbox", "qemu", "xen", "hyper-v"
echo         ]
echo         # 简化的VM检测
echo         pass
echo.
echo     def verify_integrity(self):
echo         """验证关键文件的完整性"""
echo         critical_files = [
echo             "app/__init__.py",
echo             "app/core/app_state.py",
echo             "app/licensing/license_manager.py"
echo         ]
echo         stored_hashes = self._load_hashes()
echo         for file_path in critical_files:
echo             if not self._verify_file_hash(file_path, stored_hashes):
echo                 self._trigger_protection()
echo.
echo     def _verify_file_hash(self, file_path, stored_hashes):
echo         """验证单个文件哈希"""
echo         if not os.path.exists(file_path):
echo             return False
echo         current_hash = self._calculate_hash(file_path)
echo         return stored_hashes.get(file_path) == current_hash
echo.
echo     def _calculate_hash(self, file_path):
echo         """计算文件哈希"""
echo         sha256 = hashlib.sha256()
echo         with open(file_path, 'rb') as f:
echo             sha256.update(f.read())
echo         return sha256.hexdigest()
echo.
echo     def _load_hashes(self):
echo         """加载存储的文件哈希"""
echo         # 这里应该从加密的配置中加载
echo         return {}
echo.
echo     def _trigger_protection(self):
echo         """触发保护机制"""
echo         print("程序完整性验证失败，程序将退出。")
echo         sys.exit(1)
echo.
echo     def run_all_checks(self):
echo         """运行所有安全检查"""
echo         if self.checked:
echo             return
echo         self.check_debugger()
echo         self.check_remote_debugger()
echo         self.verify_integrity()
echo         self.checked = True
echo.
echo # 启动时进行检查
echo _anti_debug = AntiDebug()
echo _anti_debug.run_all_checks()
) > "%BUILD_TEMP%\app\security\anti_debug.py"

echo %GREEN%[√]%RESET% 反调试保护已注入
echo.

echo %GREEN%[步骤 6/8]%RESET% 修改配置启用编译...
echo.

REM 创建加固后的 pyproject.toml
(
echo [project]
echo name = "voxcap"
echo version = "%VERSION%"
echo description = "Live Stream Recorder"
echo authors = [{ name = "VoxCap" }]
echo license = {text = "Apache-2.0"}
echo readme = "README.md"
echo url='https://github.com/zhaikong/VoxCaps'
echo requires-python = "^^^3.10,^^^4.0"
echo.
echo dependencies = [
echo     "flet[desktop,cli]==0.27.6",
echo     "flet-video==0.1.1",
echo     "httpx[http2]^^^=0.28.1",
echo     "screeninfo^^^=0.8.1",
echo     "aiofiles^^^=24.1.0",
echo     "python-dotenv^^^=1.0.1",
echo     "cachetools^^^=5.5.2",
echo     "pystray^^^=0.19.5",
echo     "plyer^^^=2.1.0"
echo ]
echo.
echo [project.urls]
echo Documentation = "https://github.com/zhaikong/VoxCaps/wiki"
echo Homepage = "https://github.com/zhaikong/VoxCaps"
echo Source = "https://github.com/zhaikong/VoxCaps"
echo.
echo [build-system]
echo requires = ["poetry-core^^^=1.0.0"]
echo build-backend = "poetry.core.masonry.api"
echo.
echo [tool.flet]
echo org = "io.github.zhaikong.voxcap"
echo product = "voxcap"
echo company = "io.github.zhaikong.voxcap"
echo copyright = "Copyright (C) 2025 by VoxCap"
echo compile.app = true
echo compile.packages = true
echo compile.cleanup = false
echo.
echo [tool.flet.app]
echo path = "."
echo.
echo [tool.poetry]
echo package-mode = false
echo packages = [
echo     { include = "app", from = "." },
echo ]
) > "%BUILD_TEMP%\pyproject.toml"

echo %GREEN%[√]%RESET% 配置已更新
echo.

echo %GREEN%[步骤 7/8]%RESET% 执行 Flet 打包...
echo.

cd "%BUILD_TEMP%"

REM 执行 Flet 打包
flet pack windows --project . --dist ..\dist --add-data "vendor;vendor" --hidden-import streamget --hidden-import streamget.platforms --hidden-import streamget.data --hidden-import streamget.requests --hidden-import streamget.utils --hidden-import streamget.cli --hidden-import streamget.scripts

cd ..

if errorlevel 1 (
    echo %RED%[错误]%RESET% Flet 打包失败
    pause
    exit /b 1
)

echo %GREEN%[√]%RESET% Flet 打包完成
echo.

echo %GREEN%[步骤 8/8]%RESET% 后处理和创建安装包...
echo.

REM 复制 tools 目录到 dist
xcopy /E /I /Y tools "%DIST_DIR%\tools" >nul

REM 删除临时文件
del /q "%DIST_DIR%\tools\*.py" 2>nul
del /q "%DIST_DIR%\tools\logs\*" 2>nul
for /d /r "%DIST_DIR%\tools" %%d in (__pycache__) do @rd /s /q "%%d" 2>nul

REM 复制启动脚本
copy /Y 启动.bat "%DIST_DIR%\" >nul

REM 创建使用说明
(
echo # VoxCap 客户版 v%VERSION% 使用说明
echo.
echo ## 安装方法
echo.
echo 1. 将此压缩包解压到任意目录
echo 2. 双击 `voxcap.exe` 启动程序
echo 3. 首次运行需要输入激活许可证
echo.
echo ## 目录结构
echo.
echo ```
echo VoxCap/
echo ├── voxcap.exe           # 主程序
echo ├── 启动.bat             # 快速启动脚本
echo ├── assets/              # 资源文件
echo ├── config/              # 配置文件
echo ├── locales/             # 语言文件
echo ├── tools/               # 外部工具
echo │   ├── ffmpeg/          # 视频处理工具
echo │   └── node/            # Node.js 运行时
echo └── _internal/           # 内部依赖
echo ```
echo.
echo ## 系统要求
echo.
echo - Windows 10/11 (64位)
echo - 4GB 内存以上
echo - 500MB 可用磁盘空间
echo.
echo ## 注意事项
echo.
echo - 请勿修改 _internal/ 目录中的文件，否则程序可能无法运行
echo - FFmpeg 和 Node.js 已预置，无需额外安装
echo - 本软件已激活许可证保护，请勿尝试破解
echo.
echo ## 技术支持
echo.
echo 如遇问题请联系技术支持。
) > "%DIST_DIR%\使用说明.txt"

REM 清理临时目录
rd /s /q "%BUILD_TEMP%" 2>nul
rd /s /q "pyarmor-dist" 2>nul

echo %GREEN%[√]%RESET% 后处理完成
echo.

echo ========================================
echo   打包完成！
echo ========================================
echo.
echo 输出目录: %DIST_DIR%\
echo 主程序: %DIST_DIR%\voxcap.exe
echo.
echo 下一步: 创建压缩包...
echo.

REM 询问是否创建压缩包
set /p create_zip="是否创建 ZIP 安装包? (Y/N): "
if /i "%create_zip%"=="Y" (
    echo.
    echo 正在创建压缩包...
    powershell -Command "Compress-Archive -Path '%DIST_DIR%\*' -DestinationPath '%PRODUCT_NAME%-Client-v%VERSION%.zip' -Force"
    echo.
    echo %GREEN%[√]%RESET% 压缩包创建完成: %PRODUCT_NAME%-Client-v%VERSION%.zip
)

echo.
pause
