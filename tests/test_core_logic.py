import pytest
import sqlite3
from datetime import datetime
from unittest.mock import MagicMock, patch
from backend.models import NewsItem
from backend.database import get_connection, save_to_db, search_db, filter_new_items, init_db
from backend.fetchers import NewsFetcher

@pytest.fixture
def mock_db_path(monkeypatch):
    """Bypass banco de dados real em arquivo usando banco SQLite em memória isolado"""
    real_conn = sqlite3.connect(":memory:")
    real_conn.row_factory = sqlite3.Row
    
    class ConnectionProxy:
        def __init__(self, conn):
            self.conn = conn
            self.row_factory = sqlite3.Row
        
        def cursor(self):
            return self.conn.cursor()
            
        def commit(self):
            return self.conn.commit()
            
        def execute(self, sql, params=()):
            return self.conn.execute(sql, params)
            
        def close(self):
            pass
            
        def __getattr__(self, name):
            return getattr(self.conn, name)

    proxy = ConnectionProxy(real_conn)
    monkeypatch.setattr("backend.database.get_connection", lambda: proxy)
    init_db()
    yield
    real_conn.close()

def test_save_and_retrieve_news(mock_db_path):
    """Testa se matérias da PCDF são salvas e recuperadas no SQLite"""
    item = NewsItem(
        id="test_pcdf_123",
        title="Operação da PCDF prende criminosos no DF",
        url="https://www.metropoles.com/pcdf-operacao",
        publishedAt=datetime.now(),
        source="Metrópoles",
        snippet="A Polícia Civil do DF realizou busca e apreensão...",
        language="pt"
    )
    
    saved_count = save_to_db([item])
    assert saved_count == 1
    
    results = search_db("PCDF")
    assert len(results) == 1
    assert results[0].id == "test_pcdf_123"
    assert results[0].source == "Metrópoles"

def test_db_deduplication(mock_db_path):
    """Testa a deduplicação de notícias no SQLite"""
    item = NewsItem(
        id="dup_id_pcdf",
        title="Delegado da PCDF coordena apreensão",
        url="https://www.metropoles.com/delegado-pcdf",
        publishedAt=datetime.now(),
        source="Metrópoles",
        snippet="O Delegado da Polícia Civil conduziu o inquérito...",
        language="pt"
    )
    
    save_to_db([item])
    results = search_db("Delegado")
    assert len(results) == 1

    # Segunda tentativa de salvamento do mesmo item
    new_items = filter_new_items([item])
    assert len(new_items) == 0, "Deduplicação falhou ao filtrar item repetido"

@patch("backend.fetchers.feedparser.parse")
def test_metropoles_rss_pcdf_filtering(mock_parse):
    """Testa se o fetcher do Metrópoles filtra apenas palavras-chave relativas à PCDF"""
    entry1 = MagicMock()
    entry1.title = "PCDF deflagra operação contra estelionato"
    entry1.link = "https://www.metropoles.com/noticia-1"
    entry1.summary = "A Polícia Civil do Distrito Federal cumpriu mandados."
    del entry1.published_parsed

    entry2 = MagicMock()
    entry2.title = "Show de música agita o centro de Brasília"
    entry2.link = "https://www.metropoles.com/noticia-2"
    entry2.summary = "Evento cultural neste fim de semana."
    del entry2.published_parsed

    mock_feed = MagicMock()
    mock_feed.entries = [entry1, entry2]
    mock_parse.return_value = mock_feed

    fetcher = NewsFetcher()
    filtered_items = fetcher.fetch_metropoles_rss()

    # Apenas a notícia contendo PCDF / Polícia Civil do DF deve ser retida
    assert len(filtered_items) == 1
    assert filtered_items[0].title == "PCDF deflagra operação contra estelionato"
