# OpenFlow local development startup script for Windows (PowerShell)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "Starting OpenFlow backend (127.0.0.1:8000) and frontend (127.0.0.1:5173)..." -ForegroundColor Cyan

Push-Location (Join-Path $Root "apps\api")
uv sync
uv run alembic upgrade head
$apiProc = Start-Process -FilePath "uv" -ArgumentList @("run", "uvicorn", "openflow.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload") -PassThru -NoNewWindow
Pop-Location

Push-Location (Join-Path $Root "apps\web")
if (-not (Test-Path "node_modules")) {
    npm install
}
try {
    npm run dev
} finally {
    if ($apiProc -and -not $apiProc.HasExited) {
        Stop-Process -Id $apiProc.Id -Force -ErrorAction SilentlyContinue
    }
    Pop-Location
}
