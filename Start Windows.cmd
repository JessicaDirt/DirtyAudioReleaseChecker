@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0portable.py" goto missing
if not exist "%~dp0runtime\python312.dll" goto missing
if not exist "%~dp0runtime\pythonw.exe" goto console
start "" "%~dp0runtime\pythonw.exe" -I -S -B "%~dp0portable.py"
if not errorlevel 1 exit /b 0
:console
if not exist "%~dp0runtime\python.exe" goto missing
"%~dp0runtime\python.exe" -I -S -B "%~dp0portable.py"
if not errorlevel 1 exit /b 0
:missing
echo Cannot start Dirty Audio Release Checker from "%~dp0".
echo Repair or reinstall the application, or extract the full portable ZIP.
pause
exit /b 1
