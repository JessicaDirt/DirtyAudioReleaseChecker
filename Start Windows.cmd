@echo off
setlocal
if not exist "%~dp0runtime\pythonw.exe" goto failed
start "" "%~dp0runtime\pythonw.exe" -I -S -B "%~dp0portable.py"
if errorlevel 1 goto failed
exit /b 0
:failed
echo Cannot start Dirty Audio Release Checker.
echo Extract the entire Windows x64 ZIP into a new folder. See README.md.
pause
exit /b 1
