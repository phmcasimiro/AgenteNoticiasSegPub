import sqlite3
import os
from typing import List
from datetime import datetime
from .models import NewsItem
from .logging_config import setup_logging

logger = setup_logging()

DB_PATH = os.path.join("data", "historico_noticias.db")

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS noticias (
            id TEXT PRIMARY KEY,
            title TEXT,
            url TEXT,
            publishedAt TEXT,
            source TEXT,
            snippet TEXT,
            language TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            level TEXT,
            message TEXT
        )
    """)
    conn.commit()
    conn.close()
    logger.info("Database initialized/checked.")

def insert_log(level: str, message: str):
    """Insere registro de log no banco."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO logs (timestamp, level, message) VALUES (?, ?, ?)", 
                      (datetime.now().isoformat(), level, message))
        conn.commit()
        conn.close()
    except Exception:
        pass

def filter_new_items(items: List[NewsItem]) -> List[NewsItem]:
    """
    Compara a lista de notícias recebidas com as notícias salvas no SQLite.
    Retorna apenas as notícias inéditas (que ainda não existem no banco).
    """
    if not items:
        return []
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # Obtém todos os IDs e URLs já cadastrados no banco
    cursor.execute("SELECT id, url, title FROM noticias")
    existing_rows = cursor.fetchall()
    conn.close()
    
    existing_ids = {row['id'] for row in existing_rows}
    existing_urls = {row['url'] for row in existing_rows}
    existing_titles = {row['title'].strip().lower() for row in existing_rows if row['title']}
    
    new_items: List[NewsItem] = []
    for item in items:
        clean_title = item.title.strip().lower() if item.title else ""
        if item.id not in existing_ids and item.url not in existing_urls and clean_title not in existing_titles:
            new_items.append(item)
            
    logger.info(f"🔎 Deduplicação: De {len(items)} notícias coletadas, {len(new_items)} são inéditas.")
    return new_items

def save_to_db(items: List[NewsItem]) -> int:
    """Salva a lista de notícias no banco SQLite (ignora duplicatas). Retorna a contagem de novos registros."""
    conn = get_connection()
    cursor = conn.cursor()
    count = 0
    for item in items:
        try:
            pub_at = item.publishedAt.isoformat() if isinstance(item.publishedAt, datetime) else str(item.publishedAt)
            cursor.execute("""
                INSERT OR IGNORE INTO noticias (id, title, url, publishedAt, source, snippet, language)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (item.id, item.title, item.url, pub_at, item.source, item.snippet, item.language))
            if cursor.rowcount > 0:
                count += 1
        except Exception as e:
            logger.error(f"Erro ao salvar notícia {item.id}: {e}")
            
    conn.commit()
    conn.close()
    if count > 0:
        logger.info(f"💾 Salvou {count} novas notícias no banco de dados.")
    return count

def search_db(q: str = "") -> List[NewsItem]:
    """Busca notícias no banco pelo termo (ou retorna todas ordenadas por data se vazio)."""
    conn = get_connection()
    cursor = conn.cursor()
    if q:
        query = f"%{q}%"
        cursor.execute("SELECT * FROM noticias WHERE title LIKE ? OR snippet LIKE ? ORDER BY publishedAt DESC", (query, query))
    else:
        cursor.execute("SELECT * FROM noticias ORDER BY publishedAt DESC")
        
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for r in rows:
        d = dict(r)
        # Parse ISO datetime string back to datetime
        try:
            if isinstance(d['publishedAt'], str):
                d['publishedAt'] = datetime.fromisoformat(d['publishedAt'])
        except Exception:
            d['publishedAt'] = datetime.now()
        results.append(NewsItem(**d))
        
    return results

def get_recent_news_db(limit: int = 50) -> List[NewsItem]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM noticias ORDER BY publishedAt DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for r in rows:
        d = dict(r)
        try:
            if isinstance(d['publishedAt'], str):
                d['publishedAt'] = datetime.fromisoformat(d['publishedAt'])
        except Exception:
            d['publishedAt'] = datetime.now()
        results.append(NewsItem(**d))
    return results
