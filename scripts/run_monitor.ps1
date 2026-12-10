param([string]$Api = "http://localhost:8000/api")
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force   # always first
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\dist"
if (Test-Path ".\FileLoggerMonitor.exe") { .\FileLoggerMonitor.exe --api $Api } else { Write-Host "Build it first: scripts\build_monitor.bat" -ForegroundColor Yellow; pause }
