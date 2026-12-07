# Guía de presentación: laboratorio SEACE-lite

## Aviso académico

Este proyecto es un laboratorio reproducible con datos y cargas simuladas. No es el SEACE real, no se conecta al OECE y sus resultados no son métricas oficiales.

El laboratorio implementa únicamente estas acciones del documento:

- **A6:** monitoreo proactivo.
- **A8:** pruebas de carga automatizadas.
- **A9:** capacidad elástica y desacople de cargas.

**A10 no está implementada:** no se simulan incidentes mayores, análisis de causa raíz, continuidad, BIA ni RTO/RPO.

El flujo probado es el **VS1: Presentación y recepción electrónica de ofertas**. El detonante es que un postor envía una oferta durante la ventana de cierre. En este laboratorio, `POST /ofertas` representa la recepción electrónica y la carga PDF representa el procesamiento documental posterior. La validación externa tipo RENIEC/SUNAT se deja como dependencia simulable futura; no se consulta ningún sistema real.

---

## 1. Qué debes llevar a la otra laptop

Lleva solamente el archivo:

```text
seace-lite-lab.zip
```

No es necesario copiar las partes anteriores de la conversación ni descargar los archivos individualmente.

---

## 2. Requisitos de la laptop

Instala antes de la presentación:

1. **Docker Desktop for Windows**.
2. **Python 3.12 o 3.13 recomendado**.
3. Windows PowerShell.
4. Conexión a Internet durante la primera ejecución, para descargar las imágenes Docker.

Docker Desktop debe estar abierto antes de iniciar el laboratorio.

### Verificación rápida

Abre PowerShell y ejecuta:

```powershell
docker --version
docker compose version
python --version
```

Debe responder con las versiones instaladas.

> Python 3.14 puede ejecutar el laboratorio, pero algunas versiones de Matplotlib/Numpy pueden fallar al instalarse. Para una presentación se recomienda Python 3.12 o 3.13.

---

## 3. Preparación del proyecto

1. Descarga `seace-lite-lab.zip`.
2. Descomprímelo, por ejemplo, en:

```text
C:\Presentacion\seace-lite-lab
```

3. Abre la carpeta extraída.
4. Comprueba que existan estos archivos:

```text
docker-compose.yml
run_lab.bat
run_lab.ps1
README.md
README_PRESENTACION.md
```

5. Abre Docker Desktop y espera a que indique que el motor está ejecutándose.

---

## 4. Instalar dependencias para el gráfico

Desde PowerShell, entra a la carpeta del proyecto:

```powershell
cd C:\Presentacion\seace-lite-lab
```

Instala las dependencias:

```powershell
python -m pip install -r scripts\requirements.txt
```

Estas dependencias se usan únicamente para crear `comparacion.png`.

Si la instalación falla por usar Python 3.14, hay dos alternativas:

### Alternativa recomendada

Instalar Python 3.13 y ejecutar:

```powershell
py -3.13 -m pip install -r scripts\requirements.txt
```

Después modificar temporalmente `run_lab.bat` para sustituir:

```text
python scripts\run_comparison.py
```

por:

```text
py -3.13 scripts\run_comparison.py
```

### Alternativa sin gráfico

Puedes continuar sin instalar Matplotlib/Numpy. El laboratorio generará los archivos JSON, NDJSON y CSV. Solo podría no generarse el PNG.

---

## 5. Ejecución automática recomendada

No es necesario pegar todos los comandos manualmente.

Haz doble clic en:

```text
run_lab.bat
```

Si lo ejecutas desde PowerShell, utiliza:

```powershell
.\run_lab.bat
```

No escribas solamente `run_lab.bat`, porque PowerShell exige el prefijo `.` y la barra invertida para ejecutar archivos de la carpeta actual.

El programa hará automáticamente lo siguiente:

```text
1. Detener ejecuciones anteriores.
2. Levantar el perfil baseline.
3. Ejecutar k6 durante 6 minutos a una tasa controlada de 20 a 400 RPS.
4. Guardar los datos del baseline.
5. Detener baseline.
6. Levantar el perfil ITIL con 4 réplicas.
7. Ejecutar la misma carga durante 6 minutos.
8. Calcular tasa de error.
9. Calcular latencia p95.
10. Calcular disponibilidad por minuto.
11. Generar comparacion.csv.
12. Generar comparacion.png si Matplotlib está disponible.
13. Detener los contenedores.
```

La ejecución completa tarda aproximadamente 12 minutos, más la descarga inicial de imágenes Docker.

---

## 6. Escenario de carga

La prueba usa `ramping-arrival-rate` de k6, por lo que controla solicitudes por segundo reales:

```text
Minuto 1: 20 RPS
Minuto 2: 100 RPS
Minuto 3: 200 RPS
Minuto 4: 300 RPS
Minuto 5: 400 RPS
Minuto 6: 400 RPS
```

Esto evita confundir usuarios virtuales con solicitudes por segundo. El error del registro anterior ocurrió porque el escenario antiguo usaba VUs y llegó a más de 3 000 RPS.

## 7. Puertos utilizados

El proyecto usa puertos alternativos para evitar conflictos habituales:

| Componente | URL |
|---|---|
| API baseline | `http://localhost:8001` |
| API ITIL por Nginx | `http://localhost:8081` |
| Prometheus | `http://localhost:9091` |
| Grafana | `http://localhost:3001` |

Credenciales de Grafana:

```text
Usuario: admin
Contraseña: admin
```

---

## 8. Qué mostrar durante la presentación

### 7.1 Explicar la arquitectura baseline

El baseline tiene:

```text
1 réplica
PDF síncrono
Sin Redis
Sin cola
Capacidad fija
```

Flujo:

```text
Cliente -> FastAPI -> 50 ms de trabajo -> PDF síncrono -> respuesta
```

Comprobar salud:

```powershell
Invoke-RestMethod http://localhost:8001/health
```

Mostrar estado:

```powershell
Invoke-RestMethod http://localhost:8001/estado
```

### 7.2 Explicar la arquitectura ITIL

El perfil ITIL tiene:

```text
Nginx
4 réplicas FastAPI
Redis
Worker asíncrono
Límite de tasa
Estado real de la cola
```

Flujo:

```text
Cliente -> Nginx -> réplicas FastAPI -> Redis -> worker PDF
```

Comprobar salud:

```powershell
Invoke-RestMethod http://localhost:8081/health
```

Mostrar estado:

```powershell
Invoke-RestMethod http://localhost:8081/estado
```

### 7.3 Mostrar observabilidad

Durante la ejecución, abrir:

```text
http://localhost:3001
```

El dashboard muestra:

- Tasa de error.
- Latencia p95.
- Disponibilidad de la ventana móvil de un minuto.
- Solicitudes por segundo.

También puede abrirse Prometheus:

```text
http://localhost:9091
```

---

## 9. Resultados generados

Al finalizar, revisar la carpeta:

```text
results
```

Debe contener:

```text
comparacion.csv
comparacion.png
k6_baseline.json
k6_baseline.ndjson
k6_itil.json
k6_itil.ndjson
```

El CSV contiene:

```text
perfil
solicitudes
tasa_error_pct
latencia_p95_ms
minutos_disponibles
minutos_totales
minutos_no_disponibles
disponibilidad_pct
```

El gráfico `comparacion.png` puede insertarse en la presentación.

---

## 10. Fórmula de disponibilidad utilizada

La disponibilidad no se calcula como `100 - tasa de error` agregada.

Se calcula por minutos:

```text
Disponibilidad (%) =
(minutos con tasa de error estrictamente menor a 1 %
 / minutos totales de la ventana) × 100
```

Un minuto con exactamente 1 % de errores se considera no disponible.

Esta métrica se calcula con los archivos NDJSON producidos por k6.

---

## 11. Qué decir al presentar el resultado

Puedes explicar el resultado así:

> En el escenario baseline, la recepción de la oferta y el procesamiento del PDF ocurren dentro de la misma petición y en una única réplica. Cuando aumenta la demanda, la capacidad fija puede producir más latencia y errores.
>
> En el perfil ITIL, la recepción se distribuye entre varias réplicas y el procesamiento documental se desacopla mediante Redis y un worker. Esto permite aceptar la oferta sin esperar a que termine el procesamiento PDF y observar el estado real de la cola.
>
> La comparación se realiza con la misma carga k6 de seis minutos para ambos perfiles. Los indicadores revisados son tasa de error, latencia p95 y disponibilidad por minuto, considerando disponible un minuto únicamente cuando su tasa de error es menor al 1 %.

---

## 12. Problemas frecuentes

### Puerto ocupado

Si aparece:

```text
port is already allocated
```

ejecuta:

```powershell
docker compose down -v --remove-orphans
```

El proyecto usa estos puertos:

```text
8001, 8081, 9091, 3001
```

Si alguno también está ocupado, identifica el proceso con:

```powershell
netstat -ano | findstr :8001
netstat -ano | findstr :8081
netstat -ano | findstr :9091
netstat -ano | findstr :3001
```

### `run_lab.bat` no se reconoce

Usa:

```powershell
.\run_lab.bat
```

### Matplotlib o Numpy no se instalan

Usa Python 3.12 o 3.13. El laboratorio puede ejecutarse sin el gráfico, pero debe conservarse el CSV.

### La consola muestra `running`

Es normal. k6 está ejecutando la prueba. No cierres la ventana.

Ejemplo normal:

```text
running (2m30.0s), 149/400 VUs
```

### Quiero detener la prueba

Presiona:

```text
Ctrl + C
```

Luego limpia los contenedores:

```powershell
docker compose down -v --remove-orphans
```

---

## 13. Limpieza después de la presentación

```powershell
docker compose down -v --remove-orphans
```

No es necesario ejecutar `docker system prune` después de cada prueba.

---

## 14. Resumen de un minuto

Para repetirlo en otra laptop:

```powershell
# 1. Abrir Docker Desktop
# 2. Abrir PowerShell en la carpeta del proyecto
cd C:\Presentacion\seace-lite-lab

# 3. Instalar dependencias para el gráfico
python -m pip install -r scripts\requirements.txt

# 4. Ejecutar el laboratorio completo
.\run_lab.bat

# 5. Revisar resultados
Start-Process .\results\comparacion.csv
Start-Process .\results\comparacion.png
```
