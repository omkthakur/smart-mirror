# Starts the local Leffa GPU inference worker on 127.0.0.1:8100 (loading takes ~1-2 minutes).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
& (Join-Path $root 'ai_worker\.venv\Scripts\python.exe') (Join-Path $root 'ai_worker\server.py')
