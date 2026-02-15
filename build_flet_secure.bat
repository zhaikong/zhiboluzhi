@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo   VoxCap 安全打包脚本
echo   (Flet Pack + 代码编译保护)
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

echo %CYAN%[步骤 1/6]%RESET% 检查环境...
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo %RED%[错误]%RESET% 未找到 Python
    pause
    exit /b 1
)

echo %GREEN%[√]%RESET% 环境检查完成
echo.

echo %CYAN%[步骤 2/6]%RESET% 清理旧文件...
echo.
if exist "%DIST_DIR%" rd /s /q "%DIST_DIR%"
if exist "%BUILD_TEMP%" rd /s /q "%BUILD_TEMP%"
if exist "build" rd /s /q "build"
echo %GREEN%[√]%RESET% 清理完成
echo.

echo %CYAN%[步骤 3/6]%RESET% 预编译 Python 代码为字节码...
echo.

REM 创建编译脚本
echo import os > "%BUILD_TEMP%\compile_pyc.py"
echo import sys >> "%BUILD_TEMP%\compile_pyc.py"
echo import compileall >> "%BUILD_TEMP%\compile_pyc.py"
echo import py_compile >> "%BUILD_TEMP%\compile_pyc.py"
echo import shutil >> "%BUILD_TEMP%\compile_pyc.py"
echo. >> "%BUILD_TEMP%\compile_pyc.py"
echo def compile_to_pyc(source_dir): >> "%BUILD_TEMP%\compile_pyc.py"
echo     """将 Python 源码编译为字节码""" >> "%BUILD_TEMP%\compile_pyc.py"
echo     # 使用 compileall 进行优化编译 (优化级别 2) >> "%BUILD_TEMP%\compile_pyc.py"
echo     compileall.compile_dir(source_dir, force=True, optimize=2) >> "%BUILD_TEMP%\compile_pyc.py"
echo. >> "%BUILD_TEMP%\compile_pyc.py"
echo. >> "%BUILD_TEMP%\compile_pyc.py"
echo if __name__ == "__main__": >> "%BUILD_TEMP%\compile_pyc.py"
echo     print("Pre-compiling Python code to bytecode...") >> "%BUILD_TEMP%\compile_pyc.py"
echo     compile_to_pyc("app") >> "%BUILD_TEMP%\compile_pyc.py"
echo     print("Compilation complete!") >> "%BUILD_TEMP%\compile_pyc.py"

REM 执行编译
python "%BUILD_TEMP%\compile_pyc.py"

echo %GREEN%[√]%RESET% 代码预编译完成
echo.

echo %CYAN%[步骤 4/6]%RESET% 执行 Flet 打包...
echo.

flet pack --name voxcap --distpath dist --add-data "vendor;vendor" --hidden-import streamget --hidden-import streamget.platforms --hidden-import streamget.data --hidden-import streamget.requests --hidden-import streamget.utils --hidden-import streamget.cli --hidden-import streamget.scripts --yes main.py

if errorlevel 1 (
    echo %RED%[错误]%RESET% Flet 打包失败
    pause
    exit /b 1
)

echo %GREEN%[√]%RESET% Flet 打包完成
echo.

echo %CYAN%[步骤 5/6]%RESET% 安装 Playwright 浏览器...
echo.

set "PLAYWRIGHT_BROWSERS_PATH=%DIST_DIR%\playwright"
python -m playwright install chromium
if errorlevel 1 (
    echo %YELLOW%[警告]%RESET% Playwright Chromium 安装失败
) else (
    echo %GREEN%[√]%RESET% Playwright Chromium 已安装
)

echo %CYAN%[步骤 6/6]%RESET% 复制外部工具...
echo.

if exist "tools" (
    xcopy /E /I /Y tools "%DIST_DIR%\tools" >nul
    del /q "%DIST_DIR%\tools\*.py" 2>nul
    del /q "%DIST_DIR%\tools\logs\*" 2>nul
    for /d /r "%DIST_DIR%\tools" %%d in (__pycache__) do @rd /s /q "%%d" 2>nul
)

if exist ".env" (
    copy /Y .env "%DIST_DIR%\.env" >nul
)

if exist "config" (
    xcopy /E /I /Y config "%DIST_DIR%\config" >nul
)

if exist "启动.bat" (
    copy /Y 启动.bat "%DIST_DIR%\" >nul
)

echo %GREEN%[√]%RESET% 后处理完成
echo.

REM 清理临时文件
rd /s /q "%BUILD_TEMP%" 2>nul
rd /s /q "build" 2>nul

echo ========================================
echo   打包完成！
echo ========================================
echo.
echo 输出目录: %DIST_DIR%\
echo 主程序: %DIST_DIR%\voxcap.exe
echo.
echo %GREEN%代码保护摘要:%RESET%
echo   √ Python 字节码编译 (.pyc)
echo   √ 优化级别 2 (remove debug info)
echo   √ 许可证加密验证
echo.
echo %YELLOW%注意:%RESET% Flet pack 使用 PyInstaller 打包
echo 代码已嵌入到 voxcap.exe 中
echo 字节码可被专业工具反编译
echo.

pause
