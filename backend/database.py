import os
from datetime import datetime
from typing import List
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Text, select, or_
from .logging_config import setup_logging

logger = setup_logging()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite+aiosqlite:///./data/historico_noticias.db",
)

USE_POSTGIS = os.getenv("USE_POSTGIS", "false").lower() == "true"

if USE_POSTGIS and "postgresql" in DATABASE_URL:
    from geoalchemy2 import Geometry

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Noticia(Base):
    __tablename__ = "noticias"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    publishedAt: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(128))
    snippet: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(8), default="pt")

    if USE_POSTGIS and "postgresql" in DATABASE_URL:
        location = mapped_column(Geometry("POINT", srid=4326), nullable=True)


class LogEntry(Base):
    __tablename__ = "logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    timestamp: Mapped[str] = mapped_column(String(32))
    level: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(Text)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database initialized/checked.")


async def save_to_db(items):
    async with async_session() as session:
        count = 0
        for item in items:
            try:
                existing = await session.get(Noticia, item.id)
                if not existing:
                    noticia = Noticia(
                        id=item.id,
                        title=item.title,
                        url=item.url,
                        publishedAt=(
                            item.publishedAt.isoformat()
                            if isinstance(item.publishedAt, datetime)
                            else str(item.publishedAt)
                        ),
                        source=item.source,
                        snippet=item.snippet,
                        language=item.language,
                    )
                    session.add(noticia)
                    count += 1
            except Exception as e:
                logger.error(f"Error saving item {item.id}: {e}")
        await session.commit()
        if count > 0:
            logger.info(f"Saved {count} new items to DB.")


async def search_db(q: str) -> List:
    async with async_session() as session:
        query = f"%{q}%"
        stmt = (
            select(Noticia)
            .where(or_(Noticia.title.like(query), Noticia.snippet.like(query)))
            .order_by(Noticia.publishedAt.desc())
        )
        result = await session.execute(stmt)
        rows = result.scalars().all()
        from .models import NewsItem
        return [
            NewsItem(
                id=r.id,
                title=r.title,
                url=r.url,
                publishedAt=datetime.fromisoformat(r.publishedAt) if r.publishedAt else datetime.now(),
                source=r.source,
                snippet=r.snippet,
                language=r.language,
            )
            for r in rows
        ]


async def get_recent_news_db(limit: int = 50) -> List:
    async with async_session() as session:
        stmt = select(Noticia).order_by(Noticia.publishedAt.desc()).limit(limit)
        result = await session.execute(stmt)
        rows = result.scalars().all()
        from .models import NewsItem
        return [
            NewsItem(
                id=r.id,
                title=r.title,
                url=r.url,
                publishedAt=datetime.fromisoformat(r.publishedAt) if r.publishedAt else datetime.now(),
                source=r.source,
                snippet=r.snippet,
                language=r.language,
            )
            for r in rows
        ]


async def check_existing_ids(ids: List[str]) -> set:
    async with async_session() as session:
        stmt = select(Noticia.id).where(Noticia.id.in_(ids))
        result = await session.execute(stmt)
        return {row[0] for row in result.fetchall()}


async def insert_log(level: str, message: str):
    try:
        async with async_session() as session:
            entry = LogEntry(
                timestamp=datetime.now().isoformat(),
                level=level,
                message=message,
            )
            session.add(entry)
            await session.commit()
    except Exception:
        pass
