@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
pushd "%~dp0" || goto :folder_error
if not exist "app.py" goto :incomplete
if not exist "runtime_support.py" goto :incomplete
set "MODE="
if /i "%~1"=="--check" set "MODE=--check"
set "PYEXE="
set "PYARGS="
if exist "%~dp0python\python.exe" call :test "%~dp0python\python.exe"
if not defined PYEXE call :test "py.exe" -3
if not defined PYEXE call :test "python.exe"
if not defined PYEXE call :test "python3.exe"
if not defined PYEXE goto :missing
echo SlideRestore 0.6   %MODE%
echo Keep this window open. To quit, press Ctrl+C.
"%PYEXE%" %PYARGS% -X utf8 "app.py" %MODE%
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" echo SlideRestore stopped. See the message above.
if not "%RESULT%"=="0" pause
if "%RESULT%"=="0" if defined MODE pause
exit /b %RESULT%

:test
"%~1" %~2 -c "import sys;sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>&1
if errorlevel 1 exit /b 0
set "PYEXE=%~1"
set "PYARGS=%~2"
exit /b 0

:missing
echo Python 3.9 or newer is required. Install Python for Windows:
echo https://www.python.org/downloads/windows/
echo Then double-click Start_Windows.bat again.
popd
pause
exit /b 1
:incomplete
popd
:folder_error
echo Extract the entire ZIP before launching. Keep all files together.
pause
exit /b 1
