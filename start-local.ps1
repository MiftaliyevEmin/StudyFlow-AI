$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path '.venv')) { python -m venv .venv; if ($LASTEXITCODE) { throw 'Python venv creation failed' } }
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $py -m pip install -r backend/requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
if (!(Test-Path '.env')) { Copy-Item .env.example .env; $secret = & $py -c "import secrets; print(secrets.token_hex(32))"; (Get-Content .env) -replace '^JWT_SECRET=$', "JWT_SECRET=$secret" | Set-Content -Encoding ascii .env }
$env:PYTHONPATH = 'backend'
& $py -m studyflow.seed
if ($LASTEXITCODE) { throw 'Seed failed' }
Write-Host 'Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.'
& $py -m uvicorn studyflow.main:app --host 127.0.0.1 --port 8000
