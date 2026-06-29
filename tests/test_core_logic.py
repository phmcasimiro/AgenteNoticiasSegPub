import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
from backend.models import NewsItem


@pytest.fixture
def mock_news_item():
    return NewsItem(
        id="test_id_123",
        title="Police Operation in DF",
        url="http://test.com",
        publishedAt=datetime.now(),
        source="Test Source",
        snippet="A major operation happened in Brasilia",
        language="pt",
    )


@pytest.mark.asyncio
async def test_save_and_retrieve_news(mock_news_item):
    """Test async save with mocked database"""
    with (
        patch("backend.database.async_session") as mock_session_factory,
        patch("backend.database.Noticia"),
    ):
        mock_session = AsyncMock()
        mock_session_factory.return_value.__aenter__.return_value = mock_session
        mock_session.get = AsyncMock(return_value=None)

        from backend.database import save_to_db
        await save_to_db([mock_news_item])

        mock_session.add.assert_called_once()
        mock_session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_search_db():
    """Test async search with mocked database"""
    mock_item = NewsItem(
        id="search_test",
        title="Search Result",
        url="http://test.com",
        publishedAt=datetime.now(),
        source="Test",
        snippet="Test content",
        language="pt",
    )

    with patch("backend.database.async_session") as mock_session_factory:
        mock_session = AsyncMock()
        mock_session_factory.return_value.__aenter__.return_value = mock_session

        mock_scalar = MagicMock()
        mock_scalar.id = mock_item.id
        mock_scalar.title = mock_item.title
        mock_scalar.url = mock_item.url
        mock_scalar.publishedAt = mock_item.publishedAt.isoformat()
        mock_scalar.source = mock_item.source
        mock_scalar.snippet = mock_item.snippet
        mock_scalar.language = mock_item.language

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_scalar]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from backend.database import search_db
        results = await search_db("Search")
        assert len(results) == 1
        assert results[0].id == "search_test"


def test_news_item_model():
    """Test NewsItem Pydantic model"""
    item = NewsItem(
        id="model_test",
        title="Test",
        url="http://test.com",
        publishedAt=datetime.now(),
        source="Source",
        snippet="Snippet",
    )
    assert item.language == "pt"
    data = item.model_dump()
    assert data["id"] == "model_test"


from backend.fetchers import NewsFetcher


@pytest.mark.asyncio
@patch("backend.fetchers.feedparser.parse")
async def test_metropoles_rss_parsing(mock_parse):
    """Test async parsing of Metrópoles RSS feed"""
    mock_entry = MagicMock()
    mock_entry.title = "Operação da PCDF no DF"
    mock_entry.link = "https://www.metropoles.com/noticia"
    mock_entry.get = lambda key, default="": {"summary": "Detalhes da operação...", "category": "DF"}.get(key, default)
    mock_entry.tags = []
    del mock_entry.published_parsed

    mock_feed = MagicMock()
    mock_feed.entries = [mock_entry]
    mock_parse.return_value = mock_feed

    fetcher = NewsFetcher()
    items = await fetcher.fetch_metropoles("PCDF")

    assert len(items) == 1
    assert items[0].title == "Operação da PCDF no DF"
    assert items[0].source == "Metrópoles"
