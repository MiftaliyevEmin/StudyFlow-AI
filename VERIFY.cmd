@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "verify-project.ps1"
pause


