@echo off
setlocal
if not exist "%~dp0runtime\python.exe" goto failed
"%~dp0runtime\python.exe" -I -S -B "%~dp0portable.py"
if errorlevel 1 goto failed
exit /b 0
:failed
echo Cannot start Dirty Audio Release Checker.
echo Extract the entire Windows x64 ZIP into a new folder. See README.md.
pause
exit /b 1
