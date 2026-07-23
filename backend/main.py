import os
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from .models import NewsItem
from .database import init_db, save_to_db, search_db, filter_new_items, get_recent_news_db
from .fetchers import NewsFetcher
from .agent import generate_chronological_summary
from .email_service import send_email_report
from .logging_config import setup_logging

load_dotenv()
logger = setup_logging()

APP_TITLE = "Agente de Notícias - Polícia Civil do DF (PCDF)"

# Inicializa banco SQLite
init_db()

app = FastAPI(title=APP_TITLE)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware de Segurança por API Key
APP_API_KEY = os.getenv("APP_API_KEY", "Senha@871113")

@app.middleware("http")
async def verify_api_key(request: Request, call_next):
    # Permite rotas públicas de documentação e raiz
    if request.url.path in ["/", "/docs", "/openapi.json", "/favicon.ico"]:
        return await call_next(request)
    
    api_key_header = request.headers.get("X-API-Key")
    if api_key_header != APP_API_KEY:
        logger.warning(f"⛔ Tentativa de acesso não autorizada de {request.client.host}")
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Chave de API inválida ou ausente (X-API-Key)"}
        )
    
    return await call_next(request)

@app.get("/")
def health_check():
    return {"status": "ok", "service": APP_TITLE, "timestamp": datetime.now().isoformat()}

@app.get("/news", response_model=List[NewsItem])
def get_news(q: Optional[str] = Query("", description="Termo de busca opcional")):
    """Retorna notícias salvas no histórico SQLite em ordem cronológica decrescente."""
    return search_db(q)

@app.post("/trigger-pcdf-pipeline")
def trigger_pcdf_pipeline():
    """
    Acionamento manual do pipeline PCDF (Botão do Streamlit):
    1. Lê Metrópoles RSS.
    2. Filtra pelas palavras-chave da PCDF.
    3. Deduplica com o SQLite.
    4. Gera resumo cronológico com links via OpenRouter AI.
    5. Dispara e-mail via email_service.py.
    6. Grava no banco.
    """
    logger.info("⚡ Pipeline PCDF acionado manualmente via API/Streamlit...")
    
    fetcher = NewsFetcher()
    all_filtered = fetcher.fetch_metropoles_rss()

    if not all_filtered:
        return {
            "status": "warning",
            "message": "Nenhuma notícia da PCDF encontrada no feed do Metrópoles.",
            "new_count": 0,
            "report": "Nenhuma notícia encontrada."
        }

    # Deduplicação
    new_items = filter_new_items(all_filtered)

    if not new_items:
        # Se não há itens novos, podemos gerar o resumo com as notícias mais recentes do banco
        recent_db_news = get_recent_news_db(limit=10)
        report = generate_chronological_summary(recent_db_news)
        return {
            "status": "info",
            "message": "Todas as notícias coletadas já constavam no banco de dados. Exibindo últimas matérias arquivadas.",
            "new_count": 0,
            "news": [item.dict() for item in recent_db_news],
            "report": report
        }

    # Gera relatório com a IA OpenRouter
    report = generate_chronological_summary(new_items)

    # Dispara e-mail
    email_sent = send_email_report(report, subject_suffix="(Acionamento Manual PCDF)")

    # Salva no SQLite
    saved_count = save_to_db(new_items)

    return {
        "status": "success",
        "message": f"Pipeline executado! {saved_count} novas notícias processadas.",
        "new_count": saved_count,
        "email_sent": email_sent,
        "news": [item.dict() for item in new_items],
        "report": report
    }
