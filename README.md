# SEACE-lite: laboratorio reproducible de cierre

Para una instalación guiada en otra laptop y una demostración en clase, consulta también `README_PRESENTACION.md`.

> **Aviso académico:** este repositorio contiene datos, nombres y cargas **simuladas** para un laboratorio de ingeniería DevOps. No es el SEACE real, no consulta sistemas del OECE y sus resultados no deben interpretarse como métricas oficiales.

## 1. Propósito, alcance y relación con el documento

El laboratorio traduce a una prueba técnica la brecha descrita en `avance18_corregido.docx`: degradación en horas pico, carga síncrona de archivos, capacidad fija, falta de desacoplamiento y necesidad de monitoreo.

El alcance implementado cubre explícitamente:

- **A6:** monitoreo proactivo y tablero de estado.
- **A8:** QA/prueba de carga automatizada con k6.
- **A9:** capacidad elástica y desacople de cargas mediante réplicas, Redis y procesamiento asíncrono del PDF.

**A10 no está implementada.** El laboratorio no implementa el procedimiento de incidentes mayores, análisis de causa raíz, continuidad del servicio, BIA, RTO/RPO ni simulacros de continuidad descritos en el documento.

Se comparan dos perfiles bajo exactamente la misma carga:

- **baseline:** una instancia, sin cola, PDF simulado síncronamente dentro de `POST /ofertas`.
- **itil:** Nginx, varias instancias del API, límite de tasa y Redis como cola para el PDF asíncrono. El endpoint `/estado` consulta la cola y el estado real de cada oferta.

## 2. Métrica formal de disponibilidad

La disponibilidad reportada en `results/comparacion.csv` se calcula por minuto de la ventana de prueba:

```text
Disponibilidad (%) =
  (minutos con tasa de error estrictamente menor a 1 %
   / minutos totales de la ventana) × 100
```

Un minuto se considera disponible solamente cuando:

```text
tasa_error_del_minuto < 0.01
```

Si la tasa de error de un minuto es exactamente 1 %, ese minuto se considera **no disponible**, porque la condición solicitada es “menor a 1 %”. El script conserva además la tasa de error agregada y la latencia p95 como métricas separadas.

El script usa la salida JSON por muestra de k6 (`.ndjson`) para agrupar las muestras `http_req_failed` por minuto. El dashboard de Grafana muestra la disponibilidad instantánea de la ventana móvil de 1 minuto; el valor formal de disponibilidad de toda la prueba se toma del CSV generado por `run_comparison.py`.

## 3. Estructura

```text
seace-lite-lab/
├── app/                         # FastAPI y worker Redis
├── nginx/nginx.conf             # balanceo y rate limit
├── prometheus/prometheus.yml    # scraping
├── grafana/                     # datasource y dashboard provisionado
├── k6/load.js                   # prueba de 6 minutos: 20 -> 400 RPS
├── scripts/run_comparison.py    # ejecuta ambos perfiles y genera CSV/PNG
├── results/                     # resultados generados
├── docker-compose.yml
└── README.md
```

## 4. Requisitos en Windows

1. Instala **Docker Desktop for Windows** y activa el motor Linux/WSL2.
2. Instala **Git for Windows** y **Python 3.11+**. Durante la instalación de Python marca `Add Python to PATH`.
3. Descarga o clona esta carpeta y abre **PowerShell** en ella.
4. Verifica:

```powershell
docker --version
docker compose version
python --version
```

Para producir el PNG instala las dependencias del reporte:

```powershell
python -m pip install -r scripts\requirements.txt
```

## 5. Prueba manual del baseline

```powershell
docker compose --profile baseline up -d --build api-baseline prometheus grafana
docker compose ps
Invoke-RestMethod http://localhost:8001/health
Invoke-RestMethod http://localhost:8001/estado
$body = @{ proveedor_id = "postor-demo"; pdf_kb = 512 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8001/ofertas -ContentType "application/json" -Body $body
```

URLs: API `http://localhost:8001`, Prometheus `http://localhost:9091`, Grafana `http://localhost:3001` (usuario `admin`, contraseña `admin`).

Detén el perfil antes de iniciar el siguiente:

```powershell
docker compose down -v --remove-orphans
```

## 6. Prueba manual del perfil ITIL

El siguiente comando levanta cuatro réplicas del API, Redis, worker, Nginx, Prometheus y Grafana:

```powershell
docker compose --profile itil up -d --build --scale api-itil=4 api-itil worker redis nginx prometheus grafana
docker compose ps
Invoke-RestMethod http://localhost:8081/health
Invoke-RestMethod http://localhost:8081/estado
$body = @{ proveedor_id = "postor-itil"; pdf_kb = 512 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8081/ofertas -ContentType "application/json" -Body $body
Start-Sleep -Seconds 2
Invoke-RestMethod http://localhost:8081/estado
```

En el perfil ITIL, `POST /ofertas` confirma rápidamente la recepción (`accion = A9_pdf_asincrono`) y el worker actualiza el estado de la oferta desde `en_cola` a `procesando` y luego `completada`.

## 7. Comparación automatizada

La prueba completa **no se ejecuta manualmente paso a paso**. El script automatiza el levantamiento de los dos perfiles, la carga, el cálculo y la generación de resultados.

### Opción recomendada: doble clic

En Windows, haz doble clic en:

```text
run_lab.bat
```

El lanzador abre PowerShell, verifica Docker y Python, ejecuta baseline e ITIL, y abre automáticamente el CSV y el gráfico cuando termina. La ejecución dura aproximadamente 12 minutos más el tiempo de construcción de las imágenes.

### Opción alternativa: PowerShell

Desde PowerShell, en la raíz del proyecto:

```powershell
python scripts\run_comparison.py
```

El script baja cualquier entorno anterior, levanta baseline, espera `/health`, ejecuta k6 durante 6 minutos y genera `k6_baseline.json` más `k6_baseline.ndjson`. Luego repite el procedimiento con ITIL y cuatro réplicas. Finalmente genera:

```text
results/comparacion.csv
results/comparacion.png
results/k6_baseline.json
results/k6_baseline.ndjson
results/k6_itil.json
results/k6_itil.ndjson
```

La carga k6 es idéntica para ambos perfiles y tiene seis etapas de 60 segundos: 20, 100, 200, 300, 400 y 400 usuarios virtuales objetivo. El escenario modela un cierre compacto y agresivo; el objetivo es comparar comportamiento, no reproducir el tráfico real del SEACE.

Para una ejecución rápida de 30 segundos, edita temporalmente `k6/load.js` y reemplaza cada `60s` por `5s`; vuelve a dejar `60s` para la comparación solicitada. La disponibilidad formal seguirá calculándose por los minutos observados en esa ventana reducida.

Las secciones de prueba manual del baseline y de ITIL son opcionales: sirven para inspeccionar `/health`, `/estado` y la cola Redis por separado, pero no son necesarias para generar el informe comparativo.

## 8. Cómo interpretar el resultado

- **Tasa de error:** porcentaje agregado de respuestas fallidas medido por k6.
- **Latencia p95:** el 95 % de las respuestas tarda menos que este valor.
- **Disponibilidad formal:** minutos con tasa de error estrictamente menor a 1 %, divididos entre los minutos totales de la ventana, multiplicado por 100.
- **Cola ITIL:** consulta `/estado` durante la carga para observar pendientes, procesando y completadas.

No se deben comparar valores de una corrida aislada como evidencia institucional. Repite el experimento en la misma máquina, limpia los contenedores entre perfiles y reporta fecha, versión, CPU/RAM asignadas a Docker Desktop y los archivos JSON/NDJSON originales.

## 9. Limpieza

```powershell
docker compose down -v --remove-orphans
docker system prune -f
```

El segundo comando es opcional y elimina recursos Docker no usados del equipo.
