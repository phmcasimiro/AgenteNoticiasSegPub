import sys
import os
from datetime import datetime

# Garante que o diretório raiz está no PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.fetchers import NewsFetcher
from backend.database import init_db, filter_new_items, save_to_db
from backend.agent import generate_chronological_summary
from backend.email_service import send_email_report
from backend.logging_config import setup_logging

logger = setup_logging()

def run_pipeline():
    """
    Executa o pipeline completo da PCDF:
    1. Lê o feed RSS do Metrópoles e filtra pelas palavras-chave (PCDF, Polícia Civil do DF, Delegado).
    2. Compara com o banco SQLite local e retém apenas notícias inéditas.
    3. Solicita o resumo cronológico e links ao Agente de IA (OpenRouter).
    4. Envia o relatório por e-mail via SMTP (email_service.py).
    5. Salva as novas notícias no banco de dados SQLite.
    """
    logger.info("==================================================")
    logger.info(f"🚀 Iniciando Execução do Agente PCDF - {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    logger.info("==================================================")

    # 1. Inicializa Banco
    init_db()

    # 2. Coleta notícias do Metrópoles RSS
    fetcher = NewsFetcher()
    all_filtered_news = fetcher.fetch_metropoles_rss()

    if not all_filtered_news:
        logger.info("ℹ️ Nenhuma notícia correspondente aos termos da PCDF encontrada no feed do Metrópoles.")
        return

    # 3. Deduplicação com SQLite
    new_items = filter_new_items(all_filtered_news)

    if not new_items:
        logger.info("ℹ️ Todas as notícias coletadas já constavam no banco de dados histórico (sem duplicatas).")
        return

    logger.info(f"✨ Encontradas {len(new_items)} notícias inéditas da PCDF!")

    # 4. Geração do Relatório via Agente de IA (OpenRouter)
    report_content = generate_chronological_summary(new_items)

    # 5. Envio do E-mail (email_service.py)
    email_sent = send_email_report(report_content, subject_suffix="(Agendamento PCDF)")

    # 6. Salva no Banco de Dados SQLite
    saved_count = save_to_db(new_items)

    logger.info("==================================================")
    logger.info(f"✅ Pipeline concluído com sucesso! {saved_count} novas notícias salvas. E-mail enviado: {email_sent}")
    logger.info("==================================================")

if __name__ == "__main__":
    run_pipeline()
