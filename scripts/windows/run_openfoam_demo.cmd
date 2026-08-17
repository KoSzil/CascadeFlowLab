@echo off
setlocal
cd /d "%~dp0\..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\windows\run_openfoam_demo.ps1" %*
exit /b %ERRORLEVEL%
