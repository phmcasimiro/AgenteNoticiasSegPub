import feedparser
import hashlib
import re
import asyncio
from datetime import datetime
from typing import List, Tuple
from .models import NewsItem
from .logging_config import setup_logging


def _parse_search_query(query: str) -> Tuple[List[str], List[str]]:
    query = query.strip()
    exact_phrases = re.findall(r'"([^"]*)"', query)
    remaining = re.sub(r'"[^"]*"', '', query).strip()
    exact = [p.lower().strip() for p in exact_phrases if p.strip()]
    required = [w.lower() for w in remaining.split() if w.strip()]
    return exact, required

logger = setup_logging()


class NewsFetcher:
    async def fetch_metropoles(self, query: str = "segurança") -> List[NewsItem]:
        logger.info("Fetching Metrópoles RSS...")
        url = "https://www.metropoles.com/feed"
        feed = await asyncio.to_thread(feedparser.parse, url)
        items = []
        keywords = query.lower().split()
        for entry in feed.entries:
            title = entry.title
            summary = (entry.get('summary', '') or '')
            category = (entry.get('category', '') or '')
            text = f"{title} {summary} {category}".lower()
            if any(kw in text for kw in keywords):
                nid = hashlib.sha256(entry.link.encode()).hexdigest()
                pub_date = datetime.now()
                try:
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        pub_date = datetime(*entry.published_parsed[:6])
                except Exception:
                    pass
                items.append(NewsItem(
                    id=nid, title=title, url=entry.link,
                    publishedAt=pub_date, source="Metrópoles",
                    snippet=summary, language="pt",
                ))
        return items[:10]

    async def fetch_by_queries(self, queries: List[str]) -> List[NewsItem]:
        logger.info(f"Fetching Metrópoles RSS for queries: {queries}")
        url = "https://www.metropoles.com/feed"
        feed = await asyncio.to_thread(feedparser.parse, url)
        seen_ids = set()
        items = []
        for entry in feed.entries:
            title = entry.title
            summary = (entry.get('summary', '') or '')
            category = (entry.get('category', '') or '')
            text = f"{title} {summary} {category}".lower()

            match = False
            for query in queries:
                exact_phrases, required_words = _parse_search_query(query)
                if not exact_phrases and not required_words:
                    continue
                if not all(phrase in text for phrase in exact_phrases):
                    continue
                if not all(word in text for word in required_words):
                    continue
                match = True
                break
            if not match:
                continue

            nid = hashlib.sha256(entry.link.encode()).hexdigest()
            if nid in seen_ids:
                continue
            seen_ids.add(nid)

            pub_date = datetime.now()
            try:
                if hasattr(entry, 'published_parsed') and entry.published_parsed:
                    pub_date = datetime(*entry.published_parsed[:6])
            except Exception:
                pass
            items.append(NewsItem(
                id=nid, title=title, url=entry.link,
                publishedAt=pub_date, source="Metrópoles",
                snippet=summary, language="pt",
            ))
        return items[:20]

    async def fetch_all(self, query_base: str = "segurança") -> List[NewsItem]:
        items = await self.fetch_metropoles(query_base)
        unique_news = {n.id: n for n in items}
        return list(unique_news.values())
