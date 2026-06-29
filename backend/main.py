import os
import json
import hashlib
import redis
from contextlib import asynccontextmanager
from typing import List
from fastapi import FastAPI, Query
from dotenv import load_dotenv

from .models import NewsItem
from .database import init_db, save_to_db, search_db, check_existing_ids
from .logging_config import setup_logging
from .email_service import enviar_alerta_pcdf

load_dotenv()
logger = setup_logging()

APP_TITLE = "Intelligence News Hub - Segurança Pública"
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
APP_API_KEY = os.getenv("APP_API_KEY")

redis_client = None
REDIS_AVAILABLE = False


def validate_env():
    missing = []
    if not APP_API_KEY:
        missing.append("APP_API_KEY")
    if missing:
        msg = f"Variáveis de ambiente obrigatórias não configuradas: {', '.join(missing)}"
        logger.error(msg)
        raise RuntimeError(msg)
    logger.info("✅ Variáveis de ambiente validadas")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting up Intelligence News Hub...")

    global redis_client, REDIS_AVAILABLE
    try:
        redis_client = redis.from_url(REDIS_URL, decode_responses=True)
        redis_client.ping()
        REDIS_AVAILABLE = True
        logger.info("✅ Redis Connected")
    except Exception as e:
        REDIS_AVAILABLE = False
        logger.warning(f"⚠️ Redis Connection Failed ({e}). Cache disabled.")

    await init_db()

    scheduler.add_job(scheduled_pcdf_fetch, CronTrigger(hour=9, minute=0))
    scheduler.add_job(scheduled_pcdf_fetch, CronTrigger(hour=13, minute=0))
    scheduler.add_job(scheduled_pcdf_fetch, CronTrigger(hour=19, minute=0))
    scheduler.start()
    logger.info("⏰ Scheduler started (PCDF jobs at 09:00, 13:00, 19:00)")

    yield


app = FastAPI(title=APP_TITLE, lifespan=lifespan)

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi import Request, status
from fastapi.responses import JSONResponse


@app.middleware("http")
async def verify_api_key(request: Request, call_next):
    if request.url.path in ["/", "/docs", "/openapi.json", "/favicon.ico"]:
        return await call_next(request)
    api_key_header = request.headers.get("X-API-Key")
    if api_key_header != APP_API_KEY:
        logger.warning(f"⛔ Unauthorized access attempt from {request.client.host}")
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Invalid or missing API Key"},
        )
    response = await call_next(request)
    return response


@app.get("/")
def health_check():
    return {
        "status": "ok",
        "service": APP_TITLE,
        "redis": REDIS_AVAILABLE,
        "database": "ok",
    }


@app.get("/news", response_model=List[NewsItem])
async def get_news(q: List[str] = Query(..., description="Termo(s) de busca")):
    cache_key = f"noticias:{hashlib.sha256(json.dumps(sorted(q)).encode()).hexdigest()}"
    if REDIS_AVAILABLE and redis_client:
        try:
            cached = redis_client.get(cache_key)
            if cached:
                logger.info(f"Returning cached results for {q}")
                return [NewsItem(**item) for item in json.loads(cached)]
        except Exception as e:
            logger.error(f"Redis read error (Skipping): {e}")

    logger.info(f"Fetching news for: {q}")
    items = await fetcher.fetch_by_queries(q)

    if items:
        await save_to_db(items)
        if REDIS_AVAILABLE and redis_client:
            try:
                redis_client.setex(
                    cache_key,
                    600,
                    json.dumps([i.model_dump() for i in items], default=str),
                )
            except Exception as e:
                logger.warning(f"Failed to cache in Redis: {e}")

    return items


@app.get("/pesquisar-pcdf", response_model=List[NewsItem])
async def pesquisar_pcdf():
    return await buscar_e_notificar_pcdf()


@app.get("/history", response_model=List[NewsItem])
async def get_history(q: str = Query("segurança", description="Termo de busca no histórico")):
    logger.info(f"Querying DB history for '{q}'")
    return await search_db(q)


async def buscar_e_notificar_pcdf() -> List[NewsItem]:
    cache_key = "noticias:pcdf"

    if REDIS_AVAILABLE and redis_client:
        try:
            cached = redis_client.get(cache_key)
            if cached:
                logger.info("Returning cached PCDF results")
                return [NewsItem(**item) for item in json.loads(cached)]
        except Exception:
            pass

    queries = ['"PCDF"', '"Polícia Civil do Distrito Federal"']
    items = await fetcher.fetch_by_queries(queries)

    if not items:
        return []

    hashes = [i.id for i in items]
    existing_ids = await check_existing_ids(hashes)
    novas = [i for i in items if i.id not in existing_ids]
    antigas = [i for i in items if i.id in existing_ids]

    if novas:
        await save_to_db(novas)

    if REDIS_AVAILABLE and redis_client:
        try:
            redis_client.setex(
                cache_key,
                600,
                json.dumps([i.model_dump() for i in items], default=str),
            )
        except Exception:
            pass

    if novas:
        await enviar_alerta_pcdf(novas, antigas)

    return items


from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from .fetchers import NewsFetcher

scheduler = AsyncIOScheduler()
fetcher = NewsFetcher()


async def scheduled_pcdf_fetch():
    logger.info("⏰ PCDF Scheduled fetch...")
    try:
        await buscar_e_notificar_pcdf()
    except Exception as e:
        logger.error(f"❌ Scheduled PCDF Job Failed: {e}")


try:
    validate_env()
except RuntimeError as e:
    logger.warning(f"⚠️ {e} - A aplicação iniciará, mas algumas funcionalidades podem falhar.")
