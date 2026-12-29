# One-time setup: backend venv + packages, frontend packages, backend/.env with a generated admin password.
# The AI worker is set up separately (scripts\setup-ai-worker.ps1) because it needs ~15 GB of model weights.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

Write-Host '== Backend ==' -ForegroundColor Cyan
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { python -m venv (Join-Path $root 'backend\.venv') }
& $py -m pip install --upgrade pip | Out-Null
& $py -m pip install -r (Join-Path $root 'backend\requirements.txt')

$envFile = Join-Path $root 'backend\.env'
if (-not (Test-Path $envFile)) {
    $pw = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ })
    $text = (Get-Content (Join-Path $root 'backend\.env.example') -Raw) -replace 'SM_ADMIN_PASSWORD=change-me', "SM_ADMIN_PASSWORD=$pw"
    [IO.File]::WriteAllText($envFile, $text, (New-Object Text.UTF8Encoding $false))
    Write-Host "Created backend\.env with a random admin password (see SM_ADMIN_PASSWORD in that file)." -ForegroundColor Yellow
}

Write-Host '== Frontend ==' -ForegroundColor Cyan
Push-Location (Join-Path $root 'frontend')
npm install
Pop-Location
Write-Host 'Setup complete. Next: scripts\setup-ai-worker.ps1 (GPU try-on model), then scripts\start-all.ps1' -ForegroundColor Green
