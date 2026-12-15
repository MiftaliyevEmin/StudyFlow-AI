Set-Location $PSScriptRoot
if ((Test-Path .studyflow-mode) -and ((Get-Content .studyflow-mode) -eq 'docker')) { docker compose down }
if (Test-Path .studyflow-processes) {
    Get-Content .studyflow-processes | ForEach-Object { $p = Get-Process -Id ([int]$_) -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -like 'python*') { Stop-Process -Id $p.Id } }
    Remove-Item .studyflow-processes
}
