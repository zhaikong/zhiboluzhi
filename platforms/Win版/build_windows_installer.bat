@echo off
setlocal

set "ROOT_DIR=%~dp0..\.."
pushd "%ROOT_DIR%"
call tools\build_installer.bat
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
