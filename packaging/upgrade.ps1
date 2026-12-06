# Upgrade ShroudStock to the newest release (also works for a first install).
# Uses the GitHub CLI so it works while the repository is private: winget install GitHub.cli; gh auth login
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:TEMP "shroudstock-upgrade"
New-Item -ItemType Directory -Force $dir | Out-Null
gh release download --repo calladion/enshroudedapp --pattern "ShroudStock-Setup.exe" --dir $dir --clobber
Get-Process ShroudStock -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Process (Join-Path $dir "ShroudStock-Setup.exe") -ArgumentList "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait
Start-Process "$env:ProgramFiles\ShroudStock\ShroudStock.exe"
Write-Host "ShroudStock upgraded."
