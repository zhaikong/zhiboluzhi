@echo off
setlocal

echo ========================================
echo   VoxCap Installer Build
echo ========================================
echo.

set "ROOT_DIR=%~dp0.."
pushd "%ROOT_DIR%"

python build_release.py --skip-pyinstaller
if errorlevel 1 (
    echo [FAILED] build_release.py failed
    popd
    exit /b 1
)

set "ISCC_EXE=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist "%ISCC_EXE%" set "ISCC_EXE=C:\Program Files\Inno Setup 6\ISCC.exe"

if not exist "%ISCC_EXE%" (
    echo [WARN] Inno Setup 6 not found. Please install Inno Setup and run:
    echo        "%ISCC_EXE%" release\Win版\VoxCap-Windows-Installer.iss
    popd
    exit /b 1
)

"%ISCC_EXE%" "release\Win版\VoxCap-Windows-Installer.iss"
if errorlevel 1 (
    echo [FAILED] Installer compilation failed
    popd
    exit /b 1
)

echo.
echo [SUCCESS] Installer build completed
popd
exit /b 0
