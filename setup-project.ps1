$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Need($cmd, $id, $name) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) { return }
    if ((Get-Command winget -ErrorAction SilentlyContinue) -and ((Read-Host "Install $name with winget? [y/N]") -eq 'y')) {
        & winget install --id $id --exact --accept-package-agreements --accept-source-agreements
        if ($LASTEXITCODE -ne 0) { throw "$name install failed." }
        Write-Host 'Reopen this launcher after installation (or restart Windows if required).'
        exit 0
    }
    throw "Install $name, then run setup again."
}
function Check($message) { if ($LASTEXITCODE -ne 0) { throw $message } }
Need 'python' 'Python.Python.3.12' 'Python 3.12'
Need 'node' 'OpenJS.NodeJS.LTS' 'Node.js LTS'
Need 'npm.cmd' 'OpenJS.NodeJS.LTS' 'Node.js LTS (npm)'
if (!(Test-Path '.venv\Scripts\python.exe')) { & python -m venv .venv; Check 'Python virtual environment failed.' }
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $py -m pip install -r backend/requirements.txt; Check 'Python dependency installation failed.'
& $py scripts/configure.py; Check 'Configuration failed.'
Push-Location frontend
try { & npm.cmd install; Check 'npm install failed.'; & npm.cmd run build; Check 'React/Tailwind build failed.' } finally { Pop-Location }
$mode = Read-Host 'Database: [P] PostgreSQL via Docker, [S] SQLite (default)'
if ($mode -eq 'p') {
    Need 'docker' 'Docker.DockerDesktop' 'Docker Desktop'
    & docker info --format '{{.ServerVersion}}'; Check 'Start Docker Desktop and wait for the engine, then rerun setup.'
    Set-Content -Encoding ascii .studyflow-mode 'docker'
    & docker compose up --build -d --wait --wait-timeout 180; Check 'Docker Compose startup failed. Check Docker Desktop and port 8000.'
    & docker compose exec -T api python -m studyflow.seed; Check 'Docker demo seeding failed.'
    Set-Content -Encoding ascii .studyflow-mode 'docker'
} else {
    $env:PYTHONPATH = 'backend'
    & $py -m studyflow.seed; Check 'SQLite seeding failed.'
    if (Test-Path .studyflow-processes) { throw 'Local processes may already be running. Run stop-project.ps1 before restarting.' }
    $api = Start-Process -FilePath $py -ArgumentList '-m','uvicorn','studyflow.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $PSScriptRoot -RedirectStandardOutput 'api.stdout.log' -RedirectStandardError 'api.stderr.log' -PassThru -WindowStyle Hidden
    $monitor = Start-Process -FilePath $py -ArgumentList '-m','studyflow.monitor' -WorkingDirectory $PSScriptRoot -RedirectStandardOutput 'monitor.stdout.log' -RedirectStandardError 'monitor.stderr.log' -PassThru -WindowStyle Hidden
    Set-Content -Encoding ascii .studyflow-processes @($api.Id,$monitor.Id)
    Set-Content -Encoding ascii .studyflow-mode 'local'
}
# Do not open a browser before the API is ready.
$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    try {
        $response = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/v1/health' -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch {}
    Start-Sleep -Seconds 1
}
if (!$ready) { throw 'API did not become ready. Check api.stderr.log (local) or docker compose logs api.' }
Start-Process 'http://127.0.0.1:8000/'
Write-Host 'Setup complete. Run VERIFY.cmd after checking the dashboard.'
