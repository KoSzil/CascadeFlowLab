@echo off
setlocal
cd /d "%~dp0"
call ".\scripts\windows\setup_demo.cmd" %*
exit /b %ERRORLEVEL%
