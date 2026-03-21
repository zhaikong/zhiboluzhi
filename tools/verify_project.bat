@echo off
REM ========================================
REM VoxCap 项目验证脚本（Windows）
REM 目标：验证“录制核心 + 交付必需资源”是否齐全
REM 说明：互动取证/外部音频合并（OBS/Bandicam）已在 2026-03-21 移除
REM ========================================

setlocal EnableDelayedExpansion
chcp 65001 >nul 2>&1
cls

set "PROJECT_ROOT=%~dp0.."
set "ERRORS=0"
set "WARNINGS=0"

set "GREEN=[OK]"
set "RED=[ERROR]"
set "YELLOW=[WARN]"
set "BLUE=[INFO]"

echo.
echo ========================================
echo   VoxCap Project Verify (Windows)
echo ========================================
echo.

echo %BLUE% 项目根目录: %PROJECT_ROOT%
echo.

REM ========================================
REM 1. 核心入口与代码
REM ========================================
echo === 1. 核心入口与代码 ===

if exist "%PROJECT_ROOT%\main.py" (
  echo %GREEN% main.py
) else (
  echo %RED% 缺少 main.py
  set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\app" (
  echo %GREEN% app/
) else (
  echo %RED% 缺少 app/
  set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\vendor\streamget" (
  echo %GREEN% vendor/streamget/
) else (
  echo %RED% 缺少 vendor/streamget/（streamget 依赖必须存在）
  set /a ERRORS+=1
)

echo.

REM ========================================
REM 2. 交付必需资源（FFmpeg/Node）
REM ========================================
echo === 2. 交付必需资源 ===

if exist "%PROJECT_ROOT%\tools\ffmpeg\bin\ffmpeg.exe" (
  echo %GREEN% tools/ffmpeg/bin/ffmpeg.exe
) else (
  echo %RED% 缺少 tools/ffmpeg/bin/ffmpeg.exe（Windows 交付必需）
  set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\tools\node\node.exe" (
  echo %GREEN% tools/node/node.exe
) else (
  echo %RED% 缺少 tools/node/node.exe（JS 运行时依赖）
  set /a ERRORS+=1
)

echo.

REM ========================================
REM 3. 配置与平台目录
REM ========================================
echo === 3. 配置与平台目录 ===

if exist "%PROJECT_ROOT%\config\default_settings.json" (
  echo %GREEN% config/default_settings.json
) else (
  echo %RED% 缺少 config/default_settings.json
  set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\platforms\Win版" (
  echo %GREEN% platforms/Win版/
) else (
  echo %YELLOW% 缺少 platforms/Win版/（仅影响新交付脚本组织）
  set /a WARNINGS+=1
)

if exist "%PROJECT_ROOT%\platforms\Mac版" (
  echo %GREEN% platforms/Mac版/
) else (
  echo %YELLOW% 缺少 platforms/Mac版/（仅影响 Mac 联调）
  set /a WARNINGS+=1
)

echo.

REM ========================================
REM 4. Python 可选依赖检查（funasr/playwright）
REM ========================================
echo === 4. Python 可选依赖（仅提示）===

where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
  echo %YELLOW% 未检测到 python（跳过依赖导入检查）
  set /a WARNINGS+=1
  goto :SUMMARY
)

python -c "import funasr" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
  echo %GREEN% funasr 可导入（语音转写可用）
) else (
  echo %YELLOW% funasr 未安装（语音转写不可用，可忽略）
  set /a WARNINGS+=1
)

python -c "import playwright" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
  echo %GREEN% playwright 可导入（北京时间片头可用，需另装 chromium）
) else (
  echo %YELLOW% playwright 未安装（北京时间片头不可用，可忽略）
  set /a WARNINGS+=1
)

echo.

:SUMMARY
echo ========================================
echo   验证结果
echo ========================================
echo.

if %ERRORS% EQU 0 (
  echo %GREEN% 核心检查通过（0 错误）
) else (
  echo %RED% 核心检查失败（%ERRORS% 个错误）
)

if %WARNINGS% EQU 0 (
  echo %GREEN% 无警告
) else (
  echo %YELLOW% %WARNINGS% 个警告（多为可选依赖）
)

echo.
pause
