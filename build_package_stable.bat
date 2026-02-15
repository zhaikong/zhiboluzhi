@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo   VoxCap 稳定打包脚本
echo   (修复 streamget 依赖问题)
echo ========================================
echo.

REM ===== 配置区域 =====
set "VERSION=1.0.0"
set "PRODUCT_NAME=VoxCap"
set "DIST_DIR=dist"
set "BUILD_TEMP=build_temp"

REM 颜色定义
set "GREEN=[92m"
set "RED=[91m"
set "YELLOW=[93m"
set "CYAN=[96m"
set "RESET=[0m"

echo %CYAN%[步骤 1/7]%RESET% 验证环境...
echo.

REM 检查 vendor 目录
if not exist "vendor\streamget\__init__.py" (
    echo %RED%[错误]%RESET% vendor\streamget 目录不存在
    echo %YELLOW%[提示]%RESET% 请确保项目结构完整
    pause
    exit /b 1
)

echo %GREEN%[√]%RESET% vendor 目录验证完成
echo.

echo %CYAN%[步骤 2/7]%RESET% 清理旧的构建文件...
echo.

if exist "%DIST_DIR%" rd /s /q "%DIST_DIR%"
if exist "%BUILD_TEMP%" rd /s /q "%BUILD_TEMP%"
if exist "build" rd /s /q "build"

echo %GREEN%[√]%RESET% 清理完成
echo.

echo %CYAN%[步骤 3/7]%RESET% 创建优化的 pyproject.toml...
echo.

REM 备份原始配置
if exist "pyproject.toml" (
    copy /Y pyproject.toml pyproject.toml.bak >nul
)

REM 创建不含 streamget 外部依赖的配置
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
) > pyproject.toml

echo %GREEN%[√]%RESET% 优化后的配置已创建
echo.

echo %CYAN%[步骤 4/7]%RESET% 执行 Flet 打包（含完整 vendor）...
echo.
echo 这可能需要几分钟时间，请耐心等待...
echo.

REM 执行 Flet 打包，包含 vendor 目录和所有隐藏导入
flet pack windows --project . --dist dist ^
  --name voxcap ^
  --product-name "VoxCap" ^
  --product-version "%VERSION%" ^
  --company-name "VoxCap" ^
  --copyright "Copyright (C) 2025 by VoxCap" ^
  --add-data "vendor;vendor" ^
  --add-data "assets;assets" ^
  --add-data "locales;locales" ^
  --add-data "config;config" ^
  --hidden-import streamget ^
  --hidden-import streamget.platforms ^
  --hidden-import streamget.data ^
  --hidden-import streamget.requests ^
  --hidden-import streamget.utils ^
  --hidden-import streamget.cli ^
  --hidden-import streamget.scripts ^
  --yes ^
  main.py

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

echo %CYAN%[步骤 5/7]%RESET% 后处理...
echo.

REM 安装 Playwright Chromium 浏览器到 dist 目录
echo 安装 Playwright Chromium 浏览器...
set "PLAYWRIGHT_BROWSERS_PATH=%DIST_DIR%\playwright"
python -m playwright install chromium
if errorlevel 1 (
    echo %YELLOW%[警告]%RESET% Playwright Chromium 安装失败，首次运行时将自动安装
) else (
    echo %GREEN%[√]%RESET% Playwright Chromium 已安装到 dist
)

REM 复制启动脚本
if exist "启动.bat" (
    copy /Y 启动.bat "%DIST_DIR%\" >nul
)

echo %GREEN%[√]%RESET% 后处理完成
echo.

echo %CYAN%[步骤 6/7]%RESET% 创建使用说明...
echo.

(
echo # VoxCap v%VERSION% 使用说明
echo.
echo ## 打包说明
echo.
echo 本版本采用优化的打包方式：
echo - 修复了 streamget 模块依赖问题
echo - 完整包含 vendor 目录（streamget 模块）
echo - 添加了所有必要的隐藏导入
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
echo ├── vendor/              # 内嵌依赖库（包含 streamget）
echo ├── locales/             # 语言文件
echo └── config/              # 配置文件
echo ```
echo.
echo ## 系统要求
echo.
echo - Windows 10/11 (64位)
echo - 4GB 内存以上推荐
echo - 500MB 可用磁盘空间
echo.
echo ## 代码保护
echo.
echo 本软件采用多层代码保护：
echo - Python 字节码编译
echo - Vendor 目录内嵌打包
echo - 模块隐藏导入保护
echo - 许可证加密验证
echo.
echo ## 注意事项
echo.
echo - 请勿修改程序文件，否则可能无法运行
echo - 本软件受版权保护
echo.
echo ## 技术支持
echo.
echo 如遇问题请联系技术支持。
) > "%DIST_DIR%\使用说明.txt"

REM 恢复原始配置
if exist "pyproject.toml.bak" (
    move /Y pyproject.toml.bak pyproject.toml >nul
)

REM 清理临时文件
rd /s /q "%BUILD_TEMP%" 2>nul

echo.
echo ========================================
echo   稳定打包完成！
echo ========================================
echo.
echo 输出目录: %DIST_DIR%\
echo 主程序: %DIST_DIR%\voxcap.exe
echo.
echo 打包改进:
echo   √ 修复 streamget 依赖冲突
echo   √ 完整包含 vendor 目录
echo   √ 添加所有 streamget 隐藏导入
echo   √ 移除外部 streamget 依赖声明
echo.
echo.
pause
