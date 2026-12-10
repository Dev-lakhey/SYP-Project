Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force   # always first
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".venv")) { python -m venv .venv }
& ".venv\Scripts\Activate.ps1"
pip install -r backend\requirements.txt pyinstaller

Write-Host "Building dashboard..." -ForegroundColor Cyan
Push-Location frontend
npm install
npm run build
Pop-Location

Write-Host "Packaging server..." -ForegroundColor Cyan
Push-Location backend
pyinstaller --noconfirm --clean --onefile --name FileLoggerServer `
  --paths . `
  --add-data "..\frontend\dist;frontend_dist" `
  --hidden-import fimsite.settings --hidden-import fimsite.urls --hidden-import fimsite.wsgi `
  --collect-submodules integrity --collect-all rest_framework --collect-all corsheaders `
  --collect-submodules django.contrib --collect-submodules django.db.backends.sqlite3 `
  --hidden-import waitress `
  server_app.py
Pop-Location

New-Item -ItemType Directory -Force -Path dist | Out-Null
Copy-Item backend\dist\FileLoggerServer.exe dist\ -Force
Write-Host "`nDone: $root\dist\FileLoggerServer.exe" -ForegroundColor Green
