@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo ══════════════════════════════════════════════════
echo   RAT Web Dashboard
echo ══════════════════════════════════════════════════
echo.

:: Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    pause
    exit /b 1
)

:: Install dependencies if needed
echo [*] Checking dependencies...
pip install -q -r requirements.txt

:: Start the dashboard
echo [*] Starting dashboard server...
python server.py

pause
