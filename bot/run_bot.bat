@echo off
cd /d "%~dp0"
echo Installing dependencies...
python -m pip install -r requirements.txt
echo.
echo Starting servers...
echo.

REM Start HTTP server for module distribution in background
start "HTTP Server" /min python http_server.py

REM Start main bot (includes WebSocket server)
echo Starting bot and WebSocket server...
python main.py
pause
