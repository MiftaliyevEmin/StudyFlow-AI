$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path $py)) { throw 'Run SETUP.cmd first.' }
$env:PYTHONPATH = 'backend'
& $py scripts/verify_project.py
Write-Host 'Send VERIFICATION_REPORT.txt and screenshots (no secrets).'
