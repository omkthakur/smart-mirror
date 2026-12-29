# Starts the FastAPI backend on all interfaces (port 8000) so phones on the store Wi-Fi can open QR links.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
& (Join-Path $root 'backend\.venv\Scripts\python.exe') -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
