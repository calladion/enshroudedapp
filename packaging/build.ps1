# Local Windows build: frontend -> Python package -> exe folder -> installer.
# Needs Node 20+, Python 3.12, and Inno Setup 6 (iscc on PATH or default install path).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Push-Location "$root\frontend"; npm ci; npm run build; Pop-Location
python -m venv "$root\.venv"
& "$root\.venv\Scripts\python" -m pip install -e "$root\backend[app,dev]"
& "$root\.venv\Scripts\python" -m pytest "$root\backend\tests" -q
Push-Location $PSScriptRoot
& "$root\.venv\Scripts\pyinstaller" --noconfirm shroudstock.spec
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $iscc installer.iss
Pop-Location
Write-Host "Installer is in $root\dist"
