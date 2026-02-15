@echo off
echo ========================================
echo   VoxCap Build Verification
echo ========================================
echo.

set "BUILD_DIR=dist_enterprise"
set "ERRORS=0"

REM 检查关键文件
echo Checking build output...

if not exist "%BUILD_DIR%\voxcap.exe" (
    echo [FAIL] voxcap.exe missing
    set /a ERRORS+=1
) else (
    echo [OK]  voxcap.exe found
)

if not exist "%BUILD_DIR%\_internal\vendor\streamget\__init__.py" (
    echo [WARN] streamget not bundled (expected for non-frozen builds)
) else (
    echo [OK]  streamget bundled
)

if not exist "%BUILD_DIR%\tools\ffmpeg\bin\ffmpeg.exe" (
    echo [FAIL] FFmpeg not bundled
    set /a ERRORS+=1
) else (
    echo [OK]  FFmpeg bundled
)

REM 检查资源文件
if not exist "%BUILD_DIR%\_internal\assets" (
    echo [WARN] Assets directory missing
)

if not exist "%BUILD_DIR%\_internal\locales" (
    echo [WARN] Locales directory missing
)

if not exist "%BUILD_DIR%\_internal\config" (
    echo [WARN] Config directory missing
)

REM 检查文档
if not exist "%BUILD_DIR%\使用说明.txt" (
    echo [WARN] Documentation missing
)

echo.
echo ========================================
if %ERRORS% EQU 0 (
    echo [SUCCESS] Build verification passed!
) else (
    echo [FAILED]  Build verification failed with %ERRORS% error^(s^)
)
echo ========================================
echo.
pause
