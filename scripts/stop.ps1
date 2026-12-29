# Stops the Smart Mirror services started by launch.ps1 (ports 8100, 8000, 5173, 5174) and closes their windows.
foreach ($port in 8100, 8000, 5173, 5174) {
    foreach ($c in Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        Write-Host "Stopped the service on port $port"
    }
}
Get-Process powershell -ErrorAction SilentlyContinue |
    Where-Object { $_.MainWindowTitle -like 'Smart Mirror - *' } |
    Stop-Process -Force -ErrorAction SilentlyContinue
Write-Host 'Smart Mirror stopped.'
