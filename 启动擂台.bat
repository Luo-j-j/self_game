@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" goto missing
"runtime\python.exe" -X utf8 -u server.py --open %*
if errorlevel 1 pause
exit /b
:missing
echo Extract the entire classroom ZIP before launching.
pause
