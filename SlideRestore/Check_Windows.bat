@echo off
setlocal DisableDelayedExpansion
call "%~dp0Start_Windows.bat" --check
exit /b %errorlevel%
