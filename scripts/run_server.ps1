Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force   

$env:EMAIL_HOST="smtp.gmail.com"
$env:EMAIL_PORT="587"
$env:EMAIL_HOST_USER="asperentshrestha@gmail.com"
$env:EMAIL_HOST_PASSWORD="gibm qnln jagd igly"
$env:DEFAULT_FROM_EMAIL="File Logger <asperentshrestha@gmail.com>"
$env:FRONTEND_URL="http://localhost:8000"

$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\dist"
if (Test-Path ".\FileLoggerServer.exe") { .\FileLoggerServer.exe } else { Write-Host "Build it first: scripts\build_server.bat" -ForegroundColor Yellow; pause }
