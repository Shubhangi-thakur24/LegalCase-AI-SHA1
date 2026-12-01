param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [int]$Workers = 4
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host "==> [1/3] Running database migrations (alembic upgrade head)..." -ForegroundColor Cyan
& "$ProjectRoot\.venv\Scripts\alembic.exe" upgrade head

Write-Host "==> [2/3] Running production backend pre-flight verification..." -ForegroundColor Cyan
& "$ProjectRoot\.venv\Scripts\python.exe" "$ProjectRoot\scripts\verify_production_backend.py" --quick

Write-Host "==> [3/3] Starting LegalCase FastAPI production server on ${BindHost}:${Port} (${Workers} workers)..." -ForegroundColor Green
& "$ProjectRoot\.venv\Scripts\python.exe" -m uvicorn backend.main:app `
    --host $BindHost `
    --port $Port `
    --workers $Workers `
    --proxy-headers `
    --forwarded-allow-ips="127.0.0.1"