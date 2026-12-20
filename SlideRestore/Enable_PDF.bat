@echo off
setlocal
pushd "%~dp0"
set "P=py -3"
if exist "python\python.exe" set "P=python\python.exe"
%P% -c "import sys" >nul 2>&1 || set "P=python"
%P% -m pip install --target ".pdf_packages" "pypdf>=5,<8"
if not errorlevel 1 echo Restart SlideRestore for PDF import.
popd
pause
