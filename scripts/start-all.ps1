# Opens the AI worker, backend and frontend, each in its own PowerShell window.
$here = $PSScriptRoot
foreach ($s in 'start-ai-worker.ps1', 'start-backend.ps1', 'start-frontend.ps1') {
    Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $here $s)
}
Write-Host 'Kiosk: http://localhost:5173   Admin: http://localhost:5173/admin   API docs: http://localhost:8000/api/docs'
