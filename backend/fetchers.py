import feedparser
import hashlib
from datetime import datetime
from typing import List, Optional
from .models import NewsItem
from .logging_config import setup_logging

logger = setup_logging()

TARGET_KEYWORDS = [
    "polícia civil do distrito federal",
    "pcdf",
    "delegado"
]

METROPOLES_FEED_URL = "https://www.metropoles.com/feed"

class NewsFetcher:
    """
    Coletor de Notícias dedicado exclusivamente ao Feed RSS do Metrópoles
    com filtragem pelas palavras-chave da PCDF.
    """
    def __init__(self, feed_url: str = METROPOLES_FEED_URL):
        self.feed_url = feed_url

    def _matches_keywords(self, text: str) -> bool:
        """Verifica se o texto contém pelo menos uma das palavras-chave alvo."""
        if not text:
            return False
        text_lower = text.lower()
        return any(kw in text_lower for kw in TARGET_KEYWORDS)

    def fetch_metropoles_rss(self, custom_keywords: Optional[List[str]] = None) -> List[NewsItem]:
        """
        Lê o feed RSS do Metrópoles e filtra matérias da PCDF/Delegados.
        """
        logger.info(f"📰 Consumindo feed do Metrópoles ({self.feed_url})...")
        items: List[NewsItem] = []
        
        try:
            feed = feedparser.parse(self.feed_url)
            logger.info(f"Feed parseado. Total de itens brutos no feed: {len(feed.entries)}")

            for entry in feed.entries:
                title = getattr(entry, 'title', '')
                summary = getattr(entry, 'summary', '') or getattr(entry, 'description', '')
                content_text = ""
                if 'content' in entry and isinstance(entry.content, list) and len(entry.content) > 0:
                    content_text = entry.content[0].get('value', '')

                full_search_text = f"{title} {summary} {content_text}"

                # Aplica filtragem por palavras-chave
                if self._matches_keywords(full_search_text):
                    link = getattr(entry, 'link', '')
                    nid = hashlib.sha256(link.encode('utf-8')).hexdigest()

                    # Tratamento de Data de Publicação
                    pub_date = datetime.now()
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        try:
                            pub_date = datetime(*entry.published_parsed[:6])
                        except Exception:
                            pass

                    # Limpeza simples de HTML do resumo se necessário
                    import re
                    clean_summary = re.sub('<[^<]+?>', '', summary).strip()

                    items.append(NewsItem(
                        id=nid,
                        title=title,
                        url=link,
                        publishedAt=pub_date,
                        source="Metrópoles",
                        snippet=clean_summary[:300] if clean_summary else title,
                        language="pt"
                    ))

            logger.info(f"✅ Notícias filtradas relativas à PCDF: {len(items)} itens retidos.")
            return items

        except Exception as e:
            logger.error(f"❌ Erro ao ler feed do Metrópoles: {e}")
            return []

    def fetch_all(self, query_base: str = "") -> List[NewsItem]:
        """Método unificado de coleta"""
        return self.fetch_metropoles_rss()
