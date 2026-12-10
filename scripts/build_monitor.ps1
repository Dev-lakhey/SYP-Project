Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force   # always first
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".venv")) { python -m venv .venv }
& ".venv\Scripts\Activate.ps1"
pip install -r monitor\requirements.txt pyinstaller

Write-Host "Packaging monitor..." -ForegroundColor Cyan
Push-Location monitor
pyinstaller --noconfirm --clean --onefile --name FileLoggerMonitor `
  --collect-submodules watchdog `
  monitor.py
Pop-Location

New-Item -ItemType Directory -Force -Path dist | Out-Null
Copy-Item monitor\dist\FileLoggerMonitor.exe dist\ -Force
Write-Host "`nDone: $root\dist\FileLoggerMonitor.exe" -ForegroundColor Green
