import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field
from redis.asyncio import Redis

MODE = os.getenv("SERVICE_MODE", "baseline")
ASYNC_PDF = os.getenv("ASYNC_PDF", "false").lower() == "true"
PDF_WORK_MS = int(os.getenv("PDF_WORK_MS", "250"))
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
redis: Redis | None = None
started_at = time.time()
inflight = 0
completed = 0
failed = 0

class Oferta(BaseModel):
    proveedor_id: str = Field(default="proveedor-demo", min_length=1, max_length=80)
    pdf_kb: int = Field(default=512, ge=1, le=10_240)

@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis
    if ASYNC_PDF:
        redis = Redis.from_url(REDIS_URL, decode_responses=True)
    yield
    if redis:
        await redis.aclose()

app = FastAPI(title="SEACE-lite laboratorio", version="1.0.0", lifespan=lifespan)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

async def sleep_pdf():
    await asyncio.sleep(PDF_WORK_MS / 1000)

@app.get("/health")
async def health():
    queue_ok = True
    if redis:
        try:
            await redis.ping()
        except Exception:
            queue_ok = False
    if not queue_ok:
        raise HTTPException(status_code=503, detail="redis_no_disponible")
    return {"status": "ok", "mode": MODE, "queue": queue_ok}

@app.post("/ofertas", status_code=202)
async def crear_oferta(oferta: Oferta, request: Request):
    global inflight, completed, failed
    oferta_id = str(uuid.uuid4())
    inflight += 1
    try:
        await asyncio.sleep(0.05)  # trabajo de negocio solicitado: 50 ms
        if ASYNC_PDF:
            if not redis:
                raise HTTPException(status_code=503, detail="cola_no_configurada")
            await redis.hset(f"oferta:{oferta_id}", mapping={"id": oferta_id, "estado": "en_cola", "proveedor_id": oferta.proveedor_id})
            await redis.rpush("pdf:queue", oferta_id)
            return {"id": oferta_id, "flujo": "VS1_presentacion_recepcion_ofertas", "estado": "aceptada", "accion": "A9_pdf_asincrono"}
        await sleep_pdf()  # baseline: PDF síncrono dentro de la petición
        completed += 1
        return {"id": oferta_id, "flujo": "VS1_presentacion_recepcion_ofertas", "estado": "procesada", "accion": "pdf_sincrono"}
    except HTTPException:
        failed += 1
        raise
    finally:
        inflight -= 1

@app.get("/estado")
async def estado():
    if ASYNC_PDF and redis:
        pending = await redis.llen("pdf:queue")
        keys = await redis.keys("oferta:*")
        counts = {"en_cola": 0, "procesando": 0, "completada": 0, "fallida": 0}
        if keys:
            for key in keys:
                state = await redis.hget(key, "estado")
                if state in counts:
                    counts[state] += 1
        return {"servicio": "SEACE-lite-laboratorio", "modo": "itil", "estado": "operativo", "cola_pdf": {"pendientes": pending, **counts}, "uptime_s": round(time.time() - started_at, 1)}
    return {"servicio": "SEACE-lite-laboratorio", "modo": "baseline", "estado": "operativo", "capacidad": "1 replica, PDF sincronico", "peticiones_en_curso": inflight, "completadas": completed, "fallidas": failed, "uptime_s": round(time.time() - started_at, 1)}
