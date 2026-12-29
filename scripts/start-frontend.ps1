# Starts the kiosk + admin web app (Vite dev server, port 5173). Kiosk: http://localhost:5173  Admin: /admin
$root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $root 'frontend')
npm run dev
