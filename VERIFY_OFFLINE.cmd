@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run SETUP.cmd first.
  pause
  exit /b 1
)

set "PYTHONPATH=backend"
".venv\Scripts\python.exe" scripts\verify_project.py --offline
pause

