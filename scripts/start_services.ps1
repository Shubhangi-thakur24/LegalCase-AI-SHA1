# LegalCase AI - Unified Services Launcher
param (
    [switch]$WithFrontend,
    [int]$Port = 8000,
    [string]$HostAddress = ""
)
$ErrorActionPreference = "Continue"

$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $repoRoot -or -not (Test-Path "$repoRoot\backend")) {
    $repoRoot = Get-Location
}
Set-Location $repoRoot

function Test-PortOpen([string]$hostName, [int]$port, [int]$timeoutMs = 1000) {
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $iar = $tcp.BeginConnect($hostName, $port, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne($timeoutMs, $false)) {
            $tcp.EndConnect($iar)
            $tcp.Close()
            return $true
        }
        $tcp.Close()
        return $false
    } catch {
        return $false
    }
}

function Test-CanBind([string]$addr, [int]$p) {
    try {
        $ip = [System.Net.IPAddress]::Parse($addr)
        $sock = New-Object System.Net.Sockets.Socket([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
        $sock.SetSocketOption([System.Net.Sockets.SocketOptionLevel]::Socket, [System.Net.Sockets.SocketOptionName]::ReuseAddress, $true)
        $sock.Bind((New-Object System.Net.IPEndPoint($ip, $p)))
        $sock.Close()
        return $true
    } catch {
        return $false
    }
}

Write-Host "`n[LegalCase AI] Checking PostgreSQL status on 127.0.0.1:5432..." -ForegroundColor Cyan
if (Test-PortOpen "127.0.0.1" 5432) {
    Write-Host "  -> PostgreSQL is already running on port 5432." -ForegroundColor Green
} else {
    Write-Host "  -> Port 5432 not responding. Attempting to start PostgreSQL silently..." -ForegroundColor Yellow
    $pgData = "C:\Users\HP\scoop\apps\postgresql\current\data"
    $pgCtl = "C:\Users\HP\scoop\apps\postgresql\current\bin\pg_ctl.exe"
    if (-not (Test-Path $pgCtl)) {
        $cmd = Get-Command pg_ctl -ErrorAction SilentlyContinue
        if ($cmd) { $pgCtl = $cmd.Source }
    }
    
    if (Test-Path $pgCtl) {
        $pidFile = "$pgData\postmaster.pid"
        if (Test-Path $pidFile) {
            $stalePid = (Get-Content $pidFile -First 1).Trim()
            if ($stalePid -match '^\d+$') {
                $proc = Get-Process -Id ([int]$stalePid) -ErrorAction SilentlyContinue
                if (-not $proc) {
                    Write-Host "  -> Cleaning up stale postmaster.pid (PID $stalePid is dead)..." -ForegroundColor Yellow
                    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
                }
            }
        }
        & $pgCtl start -D $pgData -s
        $ready = $false
        for ($i = 0; $i -lt 5; $i++) {
            Start-Sleep -Seconds 1
            if (Test-PortOpen "127.0.0.1" 5432) {
                $ready = $true
                break
            }
        }
        if ($ready) {
            Write-Host "  -> PostgreSQL successfully started and responding on port 5432." -ForegroundColor Green
        } else {
            Write-Host "  -> Warning: PostgreSQL was started but port 5432 did not respond in 5s." -ForegroundColor Yellow
        }
    } else {
        Write-Host "  -> Warning: pg_ctl executable not found. Ensure PostgreSQL is started manually." -ForegroundColor Red
    }
}

# Clear any lingering process on target port to prevent socket conflicts
$occupied = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($occupied) {
    Write-Host "[LegalCase AI] Port $Port in use by PID $($occupied.OwningProcess). Releasing..." -ForegroundColor Yellow
    foreach ($conn in $occupied) {
        Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Milliseconds 400
}

# Auto-detect bind address to avoid Windows WSAEACCES / WinError 10013
$bindHost = $HostAddress
if (-not $bindHost) {
    if (Test-CanBind "127.0.0.1" $Port) {
        $bindHost = "127.0.0.1"
    } elseif (Test-CanBind "0.0.0.0" $Port) {
        $bindHost = "0.0.0.0"
        Write-Host "  -> [WinError 10013 Fix] Windows restricted 127.0.0.1:$Port. Binding to 0.0.0.0:$Port instead." -ForegroundColor Yellow
    } else {
        $fallback = $Port + 1
        if (Test-CanBind "0.0.0.0" $fallback) {
            Write-Host "  -> Port $Port completely blocked by Windows NAT/Hyper-V. Auto-switching to port $fallback." -ForegroundColor Yellow
            $Port = $fallback
            $bindHost = "0.0.0.0"
        } else {
            $bindHost = "0.0.0.0"
        }
    }
}

# Export backend URL for frontend dev proxy
$env:VITE_BACKEND_URL = "http://127.0.0.1:$Port"

$frontendProc = $null
if ($WithFrontend) {
    Write-Host "[LegalCase AI] Starting Frontend dev server on http://localhost:5173..." -ForegroundColor Cyan
    $frontendDir = Join-Path $repoRoot "frontend"
    $npmCmd = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
    if (-not $npmCmd) { $npmCmd = "npm" }
    $frontendProc = Start-Process -FilePath $npmCmd -ArgumentList "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173" -WorkingDirectory $frontendDir -PassThru -WindowStyle Minimized
    Write-Host "  -> Frontend dev server running (PID $($frontendProc.Id))." -ForegroundColor Green
}

Write-Host "[LegalCase AI] Starting FastAPI backend on http://${bindHost}:${Port} (Access at http://127.0.0.1:${Port})..." -ForegroundColor Cyan
$uvicornCmd = Join-Path $repoRoot ".venv\Scripts\uvicorn.exe"
try {
    if (Test-Path $uvicornCmd) {
        & $uvicornCmd backend.main:app --host $bindHost --port $Port --reload
    } else {
        uvicorn backend.main:app --host $bindHost --port $Port --reload
    }
} finally {
    if ($frontendProc -and -not $frontendProc.HasExited) {
        Write-Host "`n[LegalCase AI] Stopping Frontend process..." -ForegroundColor Cyan
        Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
