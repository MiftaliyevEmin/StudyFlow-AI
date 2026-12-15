@echo off
setlocal
cd /d "%~dp0frontend"
if not exist node_modules\tailwindcss\package.json (
  call npm.cmd install
  if errorlevel 1 goto fail
)
call npm.cmd run build
if errorlevel 1 goto fail
echo Frontend build completed. React and Tailwind metadata saved.
pause
exit /b 0
:fail
echo Frontend build failed. Check the npm output above.
pause
exit /b 1
