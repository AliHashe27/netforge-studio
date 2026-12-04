<#
.SYNOPSIS
    Automated Runner for Intelligent Network Automation Platform
.DESCRIPTION
    Launches FastAPI web server, initializes simulated Cisco lab devices,
    and opens the interactive web dashboard and Packet Tracer simulator.
#>

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "===============================================================================" -ForegroundColor Cyan
Write-Host "  Intelligent Cisco Network Automation & Predictive Health Platform" -ForegroundColor Green
Write-Host "  Web Dashboard: http://127.0.0.1:8000" -ForegroundColor Yellow
Write-Host "===============================================================================" -ForegroundColor Cyan
Write-Host ""

$VenvPython = Join-Path $ScriptDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[!] Virtual environment not found at .venv" -ForegroundColor Yellow
    Write-Host "[*] Creating virtual environment and installing packages..." -ForegroundColor White
    python -m venv .venv
    & (Join-Path $ScriptDir ".venv\Scripts\pip.exe") install -r requirements.txt
}

Write-Host "[*] Launching browser to http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Job -ScriptBlock {
    Start-Sleep -Seconds 3
    Start-Process "http://127.0.0.1:8000"
} | Out-Null

Write-Host "[*] Starting Uvicorn ASGI Server on port 8000..." -ForegroundColor Green
Write-Host "[*] Press Ctrl+C anytime to terminate the server." -ForegroundColor Gray
Write-Host ""

& $VenvPython -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
