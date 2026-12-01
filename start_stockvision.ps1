# One-click local launcher for STOCKVISION AI (uses ports 8010 & 5174 to avoid conflicts)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting STOCKVISION AI Backend on http://127.0.0.1:8010 ..." -ForegroundColor Cyan
$BackendCmd = "Set-Location '$Root\backend'; .\.venv\Scripts\python.exe -m alembic upgrade head; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $BackendCmd

Start-Sleep -Seconds 2

Write-Host "Starting STOCKVISION AI Frontend on http://localhost:5174 ..." -ForegroundColor Green
$FrontendCmd = "Set-Location '$Root\frontend'; `$env:VITE_BACKEND_URL='http://127.0.0.1:8010'; npm.cmd run dev -- --port 5174"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $FrontendCmd
