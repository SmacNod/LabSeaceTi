$ErrorActionPreference = "Stop"

Write-Host "SEACE-lite - laboratorio reproducible" -ForegroundColor Cyan
Write-Host "Este laboratorio usa datos simulados; no es el SEACE real.`n" -ForegroundColor Yellow

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker no está instalado o no está disponible en PATH. Abre Docker Desktop y vuelve a ejecutar."
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python no está instalado o no está disponible en PATH."
}

docker compose version | Out-Host
python --version | Out-Host

Write-Host "Ejecutando baseline e ITIL. La carga dura aproximadamente 12 minutos..." -ForegroundColor Green
python scripts\run_comparison.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nEl laboratorio fallo. Revisa el error anterior." -ForegroundColor Red
    exit $LASTEXITCODE
}

if (Test-Path "results\comparacion.csv") {
    Write-Host "`nCSV generado: results\comparacion.csv" -ForegroundColor Green
    Start-Process (Resolve-Path "results\comparacion.csv")
}

if (Test-Path "results\comparacion.png") {
    Write-Host "Gráfico generado: results\comparacion.png" -ForegroundColor Green
    Start-Process (Resolve-Path "results\comparacion.png")
}

Write-Host "`nLaboratorio terminado. Los contenedores fueron detenidos por el script." -ForegroundColor Cyan
