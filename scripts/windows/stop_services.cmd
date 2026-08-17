@echo off
setlocal
cd /d "%~dp0\..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\windows\stop_services.ps1" %*
exit /b %ERRORLEVEL%
