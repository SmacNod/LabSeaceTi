import asyncio
import os
import time
from redis.asyncio import Redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
PDF_WORK_MS = int(os.getenv("PDF_WORK_MS", "250"))

async def main():
    redis = Redis.from_url(REDIS_URL, decode_responses=True)
    while True:
        item = await redis.blpop("pdf:queue", timeout=5)
        if not item:
            continue
        _, oferta_id = item
        key = f"oferta:{oferta_id}"
        await redis.hset(key, "estado", "procesando")
        await asyncio.sleep(PDF_WORK_MS / 1000)
        await redis.hset(key, "estado", "completada", "completada_en", str(time.time()))

if __name__ == "__main__":
    asyncio.run(main())
