# One-click launcher used by Start-SmartMirror.bat.
#  1. Runs first-time setup if anything is missing (packages, AI worker, model weights).
#  2. Starts the AI worker, backend and kiosk web app (HTTP for this PC, HTTPS for phones), each in its
#     own minimised window. Services that are already running are left alone.
#  3. Waits until the backend and the AI model are ready, then opens the kiosk in the default browser.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$Host.UI.RawUI.WindowTitle = 'Smart Mirror launcher'

function Write-Step($text) { Write-Host "`n== $text ==" -ForegroundColor Cyan }
function Test-Port($port) { [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) }
function Start-MirrorService($title, $port, $command) {
    if (Test-Port $port) { Write-Host "  $title is already running (port $port)." -ForegroundColor DarkGray; return }
    $cmd = "`$Host.UI.RawUI.WindowTitle = 'Smart Mirror - $title'; Set-Location '$root'; $command"
    Start-Process powershell -WindowStyle Minimized -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', $cmd
    Write-Host "  Started $title (port $port)." -ForegroundColor Green
}
function Wait-Until($label, $seconds, [scriptblock]$test) {
    Write-Host "  Waiting for $label " -NoNewline
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        try { if (& $test) { Write-Host ' ready' -ForegroundColor Green; return $true } } catch {}
        Write-Host '.' -NoNewline; Start-Sleep 3
    }
    Write-Host ' timed out' -ForegroundColor Yellow; return $false
}

# ---------- 1. First-time setup ----------
Write-Step 'Checking installation'
$backendPy = Join-Path $root 'backend\.venv\Scripts\python.exe'
$workerPy = Join-Path $root 'ai_worker\.venv\Scripts\python.exe'
$models = Join-Path $root 'ai_worker\models\leffa'
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js is not installed. Install it from https://nodejs.org and run this again.' }
if (-not (Get-Command python -ErrorAction SilentlyContinue) -and -not (Test-Path $backendPy)) { throw 'Python is not installed. Install it from https://www.python.org and run this again.' }
if (-not (Test-Path $backendPy) -or -not (Test-Path (Join-Path $root 'frontend\node_modules')) -or -not (Test-Path (Join-Path $root 'backend\.env'))) {
    Write-Host '  Installing backend and kiosk packages (first run only)...'
    & (Join-Path $PSScriptRoot 'setup.ps1')
}
if (-not (Test-Path (Join-Path $root 'frontend\node_modules\@vitejs\plugin-basic-ssl'))) {
    Push-Location (Join-Path $root 'frontend'); npm install; Pop-Location
}
if (-not (Test-Path $workerPy)) {
    Write-Host '  Installing the AI worker (first run only, several GB)...'
    & (Join-Path $PSScriptRoot 'setup-ai-worker.ps1')
}
if (-not (Test-Path (Join-Path $models 'virtual_tryon.pth')) -or -not (Test-Path (Join-Path $models 'virtual_tryon_dc.pth'))) {
    Write-Host '  Downloading the AI model weights (first run only, about 15 GB)...'
    & (Join-Path $PSScriptRoot 'download-models.ps1')
}
Write-Host '  Everything is installed.' -ForegroundColor Green

# ---------- 2. Start services ----------
Write-Step 'Starting Smart Mirror'
Start-MirrorService 'AI worker' 8100 "& '$workerPy' ai_worker\server.py"
Start-MirrorService 'Backend' 8000 "& '$backendPy' -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000"
Start-MirrorService 'Kiosk (this PC)' 5173 'Set-Location frontend; npm run dev'
Start-MirrorService 'Kiosk (phones, HTTPS)' 5174 'Set-Location frontend; npm run dev:https'

# ---------- 3. Wait and open ----------
Write-Step 'Waiting for services'
$null = Wait-Until 'backend' 90 { (Invoke-WebRequest http://127.0.0.1:8000/api/health -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 }
$null = Wait-Until 'kiosk web app' 90 { Test-Port 5173 }
$aiReady = Wait-Until 'AI model (about 40 s)' 300 {
    $h = Invoke-RestMethod http://127.0.0.1:8100/health -TimeoutSec 3
    if ($h.error) { throw $h.error }
    $h.ready
}

$lan = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254*' -and $_.PrefixOrigin -ne 'WellKnown' } |
        Sort-Object { $_.InterfaceAlias -notmatch 'Wi-Fi|Ethernet' } | Select-Object -First 1).IPAddress
Start-Process 'http://localhost:5173'

Write-Step 'Smart Mirror is running'
Write-Host "  Kiosk on this PC : http://localhost:5173" -ForegroundColor White
Write-Host "  Admin panel      : http://localhost:5173/admin   (password: SM_ADMIN_PASSWORD in backend\.env)"
if ($lan) {
    Write-Host "  Phone / tablet   : https://${lan}:5174   (same Wi-Fi; camera works here)" -ForegroundColor White
    Write-Host '                     The phone will warn that the certificate is not trusted: tap Advanced -> Proceed.' -ForegroundColor DarkGray
}
if (-not $aiReady) { Write-Host '  The AI model is not ready yet: check the "Smart Mirror - AI worker" window.' -ForegroundColor Yellow }
Write-Host "`n  The services run in the minimised 'Smart Mirror - ...' windows. To stop everything, run Stop-SmartMirror.bat."
