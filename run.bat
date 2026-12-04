@echo off
title Cisco Network Automation & Predictive Platform
color 0A
cd /d "%~dp0"

echo ===============================================================================
echo   Intelligent Network Automation & Predictive Failure Platform
echo   Cisco IOS/IOS-XE, GNS3, EVE-NG & Packet Tracer Simulation
echo ===============================================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [!] Virtual environment not found in .venv.
    echo [*] Creating virtual environment and installing requirements...
    python -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt
)

echo [*] Starting platform on http://127.0.0.1:8000 ...
echo [*] Opening default web browser in 3 seconds...
start "" timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000

echo [*] Launching Uvicorn ASGI Server...
echo [*] Press Ctrl+C anytime to stop the server.
echo.
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

pause
