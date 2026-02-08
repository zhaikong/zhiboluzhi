@echo off
chcp 65001 >nul
title VoxCap - 直播监控取证系统

:: 设置便携式环境变量
set PLAYWRIGHT_BROWSERS_PATH=%~dp0browsers
set PATH=%~dp0ffmpeg\bin;%~dp0node;%PATH%

:: 显示启动信息
echo ========================================
echo   VoxCap 直播监控取证系统
echo ========================================
echo.
echo [信息] 正在启动应用...
echo [信息] Playwright 浏览器路径: %PLAYWRIGHT_BROWSERS_PATH%
echo.

:: 启动应用
python main.py

:: 如果出错，暂停以便查看错误信息
if errorlevel 1 (
    echo.
    echo [错误] 程序异常退出，请检查上方错误信息
    pause
)
