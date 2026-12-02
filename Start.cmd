@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
set "LSR_START_EXIT=%ERRORLEVEL%"
if not "%LSR_START_EXIT%"=="0" pause
endlocal & exit /b %LSR_START_EXIT%
