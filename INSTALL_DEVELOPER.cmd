@echo off
setlocal
cd /d "%~dp0"
call ".\scripts\windows\setup_developer.cmd" %*
exit /b %ERRORLEVEL%
