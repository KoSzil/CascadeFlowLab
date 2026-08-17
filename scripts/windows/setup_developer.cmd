@echo off
setlocal
cd /d "%~dp0\..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\windows\setup_developer.ps1" %*
exit /b %ERRORLEVEL%
