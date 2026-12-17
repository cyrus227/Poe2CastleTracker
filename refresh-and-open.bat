@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 tracker.py fetch-and-build
) else (
  python tracker.py fetch-and-build
)
if errorlevel 1 (
  echo.
  echo Failed. Install Python 3 from python.org, then run this again.
  pause
  exit /b 1
)
start "" "%~dp0index.html"
