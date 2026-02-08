@echo off
REM ========================================
REM VoxCap 项目验证脚本
REM 检查所有组件是否正确配置
REM ========================================

setlocal EnableDelayedExpansion

chcp 65001 >nul 2>&1
cls

echo.
echo ========================================
echo   VoxCap 录屏项目验证工具
echo ========================================
echo.

set "PROJECT_ROOT=%~dp0.."
set "ERRORS=0"
set "WARNINGS=0"

REM 颜色定义
set "GREEN=[OK]"
set "RED=[ERROR]"
set "YELLOW=[WARN]"
set "BLUE=[INFO]"

echo %BLUE% 开始验证...
echo.

REM ========================================
REM 1. 核心文件检查
REM ========================================
echo.
echo === 1. 核心文件检查 ===
echo.

REM 检查 AudioMerger
if exist "%PROJECT_ROOT%\app\core\media\audio_merger.py" (
    echo %GREEN% AudioMerger 类存在
) else (
    echo %RED% AudioMerger 类缺失！
    set /a ERRORS+=1
)

REM 检查 stream_manager.py 修改
findstr /C:"_try_merge_external_audio" "%PROJECT_ROOT%\app\core\recording\stream_manager.py" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% stream_manager.py 已集成音频合并
) else (
    echo %RED% stream_manager.py 未集成音频合并！
    set /a ERRORS+=1
)

REM 检查配置文件
findstr /C:"enable_external_audio_merge" "%PROJECT_ROOT%\config\default_settings.json" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% 配置文件已添加音频合并选项
) else (
    echo %RED% 配置文件缺少音频合并选项！
    set /a ERRORS+=1
)

REM ========================================
REM 2. UI 设置检查
REM ========================================
echo.
echo === 2. UI 设置检查 ===
echo.

findstr /C:"外部音频合并" "%PROJECT_ROOT%\locales\zh_CN.json" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% 中文翻译已添加
) else (
    echo %RED% 中文翻译缺失！
    set /a ERRORS+=1
)

findstr /C:"external_audio_merge" "%PROJECT_ROOT%\locales\en.json" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% 英文翻译已添加
) else (
    echo %RED% 英文翻译缺失！
    set /a ERRORS+=1
)

findstr /C:"enable_external_audio_merge" "%PROJECT_ROOT%\app\ui\views\settings_view.py" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% UI 设置页面已添加音频合并组
) else (
    echo %RED% UI 设置页面缺少音频合并组！
    set /a ERRORS+=1
)

REM ========================================
REM 3. 工具脚本检查
REM ========================================
echo.
echo === 3. 工具脚本检查 ===
echo.

if exist "%PROJECT_ROOT%\tools\audio_recorders\scripts\launch_obs_audio.bat" (
    echo %GREEN% OBS 启动脚本存在
) else (
    echo %RED% OBS 启动脚本缺失！
    set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\tools\audio_recorders\scripts\auto_name_audio.py" (
    echo %GREEN% 音频重命名脚本存在
) else (
    echo %RED% 音频重命名脚本缺失！
    set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\tools\audio_recorders\README.md" (
    echo %GREEN% 音频工具说明文档存在
) else (
    echo %RED% 音频工具说明文档缺失！
    set /a ERRORS+=1
)

REM ========================================
REM 4. FFmpeg 检查
REM ========================================
echo.
echo === 4. FFmpeg 检查 ===
echo.

where ffmpeg >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% FFmpeg 已安装并可访问
) else (
    if exist "%PROJECT_ROOT%\tools\ffmpeg\bin\ffmpeg.exe" (
        echo %GREEN% FFmpeg 存在于 tools 目录
    ) else (
        echo %YELLOW% FFmpeg 未检测到！请安装或下载到 tools 目录
        set /a WARNINGS+=1
    )
)

REM ========================================
REM 5. OBS Studio 检查
REM ========================================
echo.
echo === 5. OBS Studio 检查 ===
echo.

REM 检查便携版
if exist "%PROJECT_ROOT%\tools\obs\OBS-Studio\bin\64bit\obs64.exe" (
    echo %GREEN% OBS 便携版已安装
    set "OBS_FOUND=1"
) else (
    REM 检查系统安装版
    if exist "C:\Program Files\obs-studio\bin\64bit\obs64.exe" (
        echo %GREEN% OBS 已安装到系统目录
        set "OBS_FOUND=1"
    ) else (
        echo %YELLOW% OBS Studio 未检测到！
        echo %YELLOW% 请运行 install_obs.bat 安装 OBS
        set /a WARNINGS+=1
        set "OBS_FOUND=0"
    )
)

REM ========================================
REM 6. Python 依赖检查
REM ========================================
echo.
echo === 6. Python 依赖检查 ===
echo.

python -c "import openai" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo %GREEN% openai 库已安装
) else (
    echo %YELLOW% openai 库未安装（音频转文字功能需要）
    set /a WARNINGS+=1
)

REM ========================================
REM 7. 目录结构检查
REM ========================================
echo.
echo === 7. 目录结构检查 ===
echo.

if exist "%PROJECT_ROOT%\tools\audio_recorders" (
    echo %GREEN% audio_recorders 目录存在
) else (
    echo %RED% audio_recorders 目录缺失！
    set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\downloads" (
    echo %GREEN% downloads 输出目录存在
) else (
    echo %YELLOW% downloads 目录不存在，将自动创建
    mkdir "%PROJECT_ROOT%\downloads" 2>nul
)

REM ========================================
REM 总结
REM ========================================
echo.
echo ========================================
echo   验证结果总结
echo ========================================
echo.

if %ERRORS% EQU 0 (
    echo ✅ 核心功能: 通过 (%ERRORS% 个错误)
) else (
    echo ❌ 核心功能: 失败 (%ERRORS% 个错误)
)

if %WARNINGS% EQU 0 (
    echo ✅ 可选功能: 完整 (%WARNINGS% 个警告)
) else (
    echo ⚠️  可选功能: 不完整 (%WARNINGS% 个警告)
)

echo.
echo ========================================

if %ERRORS% GTR 0 (
    echo.
    echo ❌ 项目配置有问题，请修复以上错误
    echo.
    pause
    exit /b 1
) else (
    echo.
    echo ✅ 项目核心功能配置正确！
    echo.

    if %WARNINGS% GTR 0 (
        echo ⚠️  以下项目为可选，不影响基本功能:
        echo    - OBS Studio (如需外部音频录制)
        echo    - openai 库 (如需音频转文字)
        echo.
    )

    echo ========================================
    echo   下一步操作
    echo ========================================
    echo.
    echo 1. 安装 OBS Studio（如需外部音频录制）:
    echo    cd tools
    echo    install_obs.bat
    echo.
    echo 2. 启动 VoxCap 并配置:
    echo    python main.py
    echo.
    echo 3. 在设置中启用"外部音频合并"
    echo.
    echo 4. 开始录制测试
    echo.
)

pause
exit /b 0
