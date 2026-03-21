@echo off
chcp 65001 >nul
title VoxCap 授权码生成器
cd /d "%~dp0"
cd ..
python tools/license_generator.py
if errorlevel 1 (
    echo.
    echo 启动失败，请检查 Python 环境是否正确安装。
    pause
)
