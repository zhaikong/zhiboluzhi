@echo off
chcp 65001 >nul
title VoxCap - 直播监控取证系统

REM 检测运行环境
if exist "%~dp0VoxCap.exe" (
    REM 打包环境：直接运行 EXE
    start "" "%~dp0VoxCap.exe"
) else if exist "%~dp0main.py" (
    REM 开发环境：使用 Python 运行
    set PLAYWRIGHT_BROWSERS_PATH=%~dp0browsers
    set PATH=%~dp0ffmpeg\bin;%~dp0node;%PATH%

    echo ========================================
    echo   VoxCap 直播监控取证系统
    echo ========================================
    echo.
    echo [信息] 正在启动应用...
    echo [信息] Playwright 浏览器路径: %PLAYWRIGHT_BROWSERS_PATH%
    echo.

    python main.py

    if errorlevel 1 (
        echo.
        echo [错误] 程序异常退出，请检查上方错误信息
        pause
    )
) else (
    echo [错误] 未找到 VoxCap.exe 或 main.py
    pause
)
