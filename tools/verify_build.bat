@echo off
echo ========================================
echo   VoxCap Build Verification
echo ========================================
echo.

if "%BUILD_DIR%"=="" set "BUILD_DIR=dist\Win版\VoxCap"
set "ERRORS=0"

REM 检查关键文件
echo Checking build output...

if not exist "%BUILD_DIR%\VoxCap.exe" (
    echo [FAIL] VoxCap.exe missing
    set /a ERRORS+=1
) else (
    echo [OK]  VoxCap.exe found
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

if not exist "%BUILD_DIR%\tools\node\node.exe" (
    echo [FAIL] Node.js not bundled
    set /a ERRORS+=1
) else (
    echo [OK]  Node.js bundled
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

if exist "%BUILD_DIR%\logs\*" (
    echo [WARN] logs directory is not empty
)

if exist "%BUILD_DIR%\downloads\*" (
    echo [WARN] downloads directory is not empty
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
