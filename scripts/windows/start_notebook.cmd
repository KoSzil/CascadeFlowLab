@echo off
setlocal
cd /d "%~dp0\..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\windows\start_notebook.ps1" %*
exit /b %ERRORLEVEL%
