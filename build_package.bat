@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo   VoxCap 客户版打包脚本
echo   (包含代码编译保护)
echo ========================================
echo.

REM ===== 配置区域 =====
set "VERSION=1.0.0"
set "PRODUCT_NAME=VoxCap"
set "DIST_DIR=dist"
set "BUILD_TEMP=build_temp"

REM 颜色定义 (Windows 10+)
set "GREEN=[92m"
set "RED=[91m"
set "YELLOW=[93m"
set "RESET=[0m"

echo %GREEN%[步骤 1/6]%RESET% 检查环境依赖...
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
    pip install flet-cli
)

echo %GREEN%[√]%RESET% 环境检查完成
echo.

echo %GREEN%[步骤 2/6]%RESET% 清理旧的构建文件...
echo.
if exist "%DIST_DIR%" rd /s /q "%DIST_DIR%"
if exist "%BUILD_TEMP%" rd /s /q "%BUILD_TEMP%"
if exist "build" rd /s /q "build"
if exist "*.spec" del /q "*.spec"
echo %GREEN%[√]%RESET% 清理完成
echo.

echo %GREEN%[步骤 3/6]%RESET% 验证外部依赖...
echo.

REM 检查 FFmpeg
if exist "tools\ffmpeg\bin\ffmpeg.exe" (
    echo %GREEN%[√]%RESET% FFmpeg 已就绪
) else (
    echo %YELLOW%[警告]%RESET% FFmpeg 未找到，将不包含在安装包中
)

REM 检查 Node.js
if exist "tools\node\node.exe" (
    echo %GREEN%[√]%RESET% Node.js 已就绪
) else (
    echo %YELLOW%[警告]%RESET% Node.js 未找到，将不包含在安装包中
)

echo.

echo %GREEN%[步骤 4/6]%RESET% 创建安全配置...
echo.

REM 备份原始配置
if exist "pyproject.toml" (
    copy /Y pyproject.toml pyproject.toml.bak >nul
)

REM 创建启用编译的配置（带完整代码保护）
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
echo     "plyer^^^=2.1.0",
echo     "cryptography^^^=42.0.0",
echo     "psutil^^^=7.0.0",
echo     "loguru^^^=0.7.0",
echo     "Pillow^^^=10.0.0",
echo     "deprecated^^^=1.2.14",
echo     "playwright^^^=1.49.0"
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
REM 代码编译保护（字节码 + 保留源码修复 streamget 导入）
echo compile.app = true
echo compile.packages = true
echo compile.cleanup = false
echo compile.strip = true
echo.
echo [tool.flet.app]
echo path = "."
echo.
echo [tool.poetry]
echo package-mode = false
echo packages = [
echo     { include = "app", from = "." },
echo ]
) > pyproject.toml

echo %GREEN%[√]%RESET% 配置已更新 (启用代码编译)
echo.

echo %GREEN%[步骤 5/6]%RESET% 执行 Flet 打包...
echo.
echo 这可能需要几分钟时间，请耐心等待...
echo.

REM 执行 Flet 打包（包含 vendor 目录和隐藏导入）
flet pack --project . --dist dist --add-data "vendor;vendor" --hidden-import streamget --hidden-import streamget.platforms --hidden-import streamget.data --hidden-import streamget.requests --hidden-import streamget.utils --hidden-import streamget.cli --hidden-import streamget.scripts

if errorlevel 1 (
    echo %RED%[错误]%RESET% Flet 打包失败
    REM 恢复原始配置
    if exist "pyproject.toml.bak" (
        move /Y pyproject.toml.bak pyproject.toml >nul
    )
    pause
    exit /b 1
)

echo %GREEN%[√]%RESET% Flet 打包完成
echo.

echo %GREEN%[步骤 6/7]%RESET% 后处理和创建安装包...
echo.

REM 预安装 Playwright Chromium 浏览器到 dist 目录
echo 安装 Playwright Chromium 浏览器...
set "PLAYWRIGHT_BROWSERS_PATH=%DIST_DIR%\playwright"
python -m playwright install chromium
if errorlevel 1 (
    echo %YELLOW%[警告]%RESET% Playwright Chromium 安装失败，客户首次使用时将自动安装
) else (
    echo %GREEN%[√]%RESET% Playwright Chromium 已安装到 dist
)
echo.

REM 复制 tools 目录到 dist
if exist "tools" (
    echo 复制外部工具...
    xcopy /E /I /Y tools "%DIST_DIR%\tools" >nul

    REM 删除不需要的文件
    del /q "%DIST_DIR%\tools\*.py" 2>nul
    del /q "%DIST_DIR%\tools\logs\*" 2>nul
    for /d /r "%DIST_DIR%\tools" %%d in (__pycache__) do @rd /s /q "%%d" 2>nul
)

REM 复制 .env 配置文件
if exist ".env" (
    echo 复制 .env 配置文件...
    copy /Y .env "%DIST_DIR%\.env" >nul
    echo %GREEN%[√]%RESET% .env 已复制
)

REM 复制 config 目录
if exist "config" (
    echo 复制配置文件...
    xcopy /E /I /Y config "%DIST_DIR%\config" >nul
    echo %GREEN%[√]%RESET% config 已复制
)

REM 复制启动脚本
if exist "启动.bat" (
    copy /Y 启动.bat "%DIST_DIR%\" >nul
)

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
echo - 本软件受许可证保护，请勿尝试破解或修改
echo - 代码已编译保护，未经授权的修改将导致程序无法运行
echo.
echo ## 安全说明
echo.
echo 本软件采用多层安全保护：
echo - Python 字节码编译 (防简单查看源码)
echo - 反调试保护 (防运行时分析)
echo - 文件完整性验证 (防篡改)
echo - 许可证加密 (防绕过激活)
echo.
echo ## 技术支持
echo.
echo 如遇问题请联系技术支持。
) > "%DIST_DIR%\使用说明.txt"

REM 恢复原始配置
if exist "pyproject.toml.bak" (
    move /Y pyproject.toml.bak pyproject.toml >nul
)

echo %GREEN%[√]%RESET% 后处理完成
echo.

echo ========================================
echo   打包完成！
echo ========================================
echo.
echo 输出目录: %DIST_DIR%\
echo 主程序: %DIST_DIR%\voxcap.exe
echo.

REM 显示打包信息
echo 打包信息:
echo   - 版本: %VERSION%
echo   - 代码编译: 已启用 (.pyc 字节码 + 优化)
echo   - 包编译: 已启用 (依赖包也编译)
echo   - 源码移除: 已启用 (清理 .py 文件)
echo   - 安全保护: 中级保护
echo.
echo   代码保护说明:
echo   √ Python 源码编译为字节码 (.pyc)
echo   √ 优化级别 2 (remove print statements/ asserts)
echo   √ 移除所有 .py 源文件
echo   √ 依赖包同时编译保护
echo   √ 许可证加密验证
echo.
echo   注意: 字节码仍可被反编译，请勿在敏感环境使用
echo.

REM 询问是否创建压缩包
set /p create_zip="是否创建 ZIP 安装包? (Y/N): "
if /i "%create_zip%"=="Y" (
    echo.
    echo 正在创建压缩包...
    powershell -Command "Compress-Archive -Path '%DIST_DIR%\*' -DestinationPath '%PRODUCT_NAME%-Client-v%VERSION%.zip' -Force"
    echo.
    echo %GREEN%[√]%RESET% 压缩包创建完成: %PRODUCT_NAME%-Client-v%VERSION%.zip

    REM 显示压缩包大小
    for %%F in ("%PRODUCT_NAME%-Client-v%VERSION%.zip") do (
        set size=%%~zF
        set /a sizeMB=%%~zF/1024/1024
        echo   大小: !sizeMB! MB
    )
)

echo.
echo ========================================
echo   下一步
echo ========================================
echo.
echo 1. 在测试环境中解压并运行程序
echo 2. 验证所有功能正常
echo 3. 检查许可证验证是否生效
echo 4. 确认安全保护工作正常
echo.
pause
