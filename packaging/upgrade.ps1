# Install or upgrade ShroudStock to the newest release. Run in PowerShell:
#   irm https://raw.githubusercontent.com/calladion/enshroudedapp/main/packaging/upgrade.ps1 | iex
$ErrorActionPreference = "Stop"
$setup = Join-Path $env:TEMP "ShroudStock-Setup.exe"
Invoke-WebRequest "https://github.com/calladion/enshroudedapp/releases/latest/download/ShroudStock-Setup.exe" -OutFile $setup
Get-Process ShroudStock -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Process $setup -ArgumentList "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait
Start-Process "$env:ProgramFiles\ShroudStock\ShroudStock.exe"
Write-Host "ShroudStock is up to date."
