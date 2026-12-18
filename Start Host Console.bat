@echo off
rem Double-click to open the CutNine Host Console on this computer.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 host_console.py
) else (
  python host_console.py
)
if errorlevel 9009 echo Python 3 is not installed. Get it from https://www.python.org/downloads/
echo.
pause
