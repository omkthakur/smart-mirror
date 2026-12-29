# Runs all automated checks: backend pytest, frontend typecheck + vitest + production build.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$fail = 0
Push-Location (Join-Path $root 'backend')
& .\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider; if ($LASTEXITCODE) { $fail++ }
Pop-Location
Push-Location (Join-Path $root 'frontend')
npx tsc --noEmit; if ($LASTEXITCODE) { $fail++ }
npx vitest run; if ($LASTEXITCODE) { $fail++ }
npx vite build; if ($LASTEXITCODE) { $fail++ }
Pop-Location
if ($fail) { Write-Host "$fail check group(s) FAILED" -ForegroundColor Red; exit 1 } else { Write-Host 'All checks passed' -ForegroundColor Green }
