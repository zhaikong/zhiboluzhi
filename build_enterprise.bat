@echo off
echo ========================================
echo   VoxCap Enterprise Build
echo ========================================

setlocal enabledelayedexpansion

set "VERSION=1.0.0"
set "DIST_DIR=dist_enterprise"
set "TEMP_DIR=build_temp"

REM 1. 清理
echo [1/7] Cleaning...
if exist "%DIST_DIR%" rd /s /q "%DIST_DIR%"
if exist "%TEMP_DIR%" rd /s /q "%TEMP_DIR%"

REM 2. 创建临时目录结构
echo [2/7] Creating temporary structure...
mkdir "%TEMP_DIR%"
mkdir "%TEMP_DIR%\app"
mkdir "%TEMP_DIR%\vendor"
mkdir "%TEMP_DIR%\assets"
mkdir "%TEMP_DIR%\config"
mkdir "%TEMP_DIR%\locales"

REM 3. 复制所有代码
echo [3/7] Copying source...
xcopy /E /I /Y app "%TEMP_DIR%\app\"
xcopy /E /I /Y vendor "%TEMP_DIR%\vendor\"
xcopy /E /I /Y assets "%TEMP_DIR%\assets\"
xcopy /E /I /Y config "%TEMP_DIR%\config\"
xcopy /E /I /Y locales "%TEMP_DIR%\locales\"
copy /Y main.py "%TEMP_DIR%\"
copy /Y pyproject.toml "%TEMP_DIR%\"
copy /Y "*.bat" "%TEMP_DIR%\" 2>nul

REM 4. 使用 Flet 打包
echo [4/7] Packaging with Flet...
cd "%TEMP_DIR%"

REM 检查是否安装了 flet
where flet >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Flet not found. Installing...
    pip install flet
)

flet pack windows --project . ^
    --add-data "vendor;vendor" ^
    --add-data "assets;assets" ^
    --add-data "locales;locales" ^
    --add-data "config;config" ^
    --hidden-import streamget ^
    --hidden-import streamget.platforms ^
    --name voxcap ^
    --product-name "VoxCap" ^
    --product-version "%VERSION%"

cd ..

REM 5. 复制打包结果
echo [5/7] Copying build output...
if exist "%TEMP_DIR%\dist\voxcap.exe" (
    mkdir "%DIST_DIR%"
    xcopy /E /I /Y "%TEMP_DIR%\dist" "%DIST_DIR%\"
    xcopy /E /I /Y tools\ffmpeg "%DIST_DIR%\tools\ffmpeg"
    xcopy /E /I /Y tools\node "%DIST_DIR%\tools\node"
    copy /Y "启动.bat" "%DIST_DIR%\"
) else (
    echo [ERROR] Build failed - executable not found
    pause
    exit /b 1
)

REM 6. 创建说明文档
echo [6/7] Creating documentation...
(
echo # VoxCap 使用说明
echo.
echo ## 快速开始
echo 1. 双击 voxcap.exe 启动程序
echo 2. 所有依赖已内置，无需安装
echo 3. 首次使用需要根据提示配置
echo.
echo ## 系统要求
echo - Windows 10/11 64位
echo - 4GB 内存（推荐8GB）
echo - 500MB 硬盘空间
echo.
echo ## 目录结构
echo - voxcap.exe     - 主程序
echo - tools\ffmpeg\   - FFmpeg 视频处理工具
echo - tools\node\     - Node.js 运行时（用于网页录制）
echo.
echo ## 注意事项
echo - 首次运行可能被防火墙拦截，请允许访问
echo - 录制文件保存在配置的目录中
echo - 如遇到问题，请查看日志文件
) > "%DIST_DIR%\使用说明.txt"

REM 7. 完成
echo [7/7] Done!
echo.
echo ========================================
echo   Build Completed
echo   Location: %DIST_DIR%\
echo   Executable: %DIST_DIR%\voxcap.exe
echo ========================================
echo.
echo Press any key to open build directory...
pause >nul
explorer "%DIST_DIR%"

REM 清理临时文件
rd /s /q "%TEMP_DIR%"
