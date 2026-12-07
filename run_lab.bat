@echo off
setlocal
cd /d "%~dp0"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_lab.ps1"

if errorlevel 1 (
  echo.
  echo El laboratorio termino con un error. Revisa el mensaje anterior.
  pause
  exit /b 1
) else (
  echo.
  echo El laboratorio termino correctamente.
)

pause
