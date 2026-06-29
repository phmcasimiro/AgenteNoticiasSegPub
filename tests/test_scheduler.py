import pytest
import os
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient

os.environ["APP_API_KEY"] = "test_key"
os.environ["ZEN_API_KEY"] = "test_zen_key"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./data/test.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"

from backend.main import app, scheduler

client = TestClient(app)


@pytest.fixture
def mock_fetcher():
    with patch("backend.main.fetcher") as mock:
        yield mock


@pytest.fixture
def mock_check_ids():
    with patch("backend.main.check_existing_ids", new_callable=AsyncMock) as mock:
        mock.return_value = set()
        yield mock


@pytest.fixture
def mock_save_db():
    with patch("backend.main.save_to_db", new_callable=AsyncMock) as mock:
        yield mock


@pytest.fixture
def mock_email():
    with patch("backend.main.enviar_alerta_pcdf", new_callable=AsyncMock) as mock:
        mock.return_value = True
        yield mock


def test_pesquisar_pcdf_endpoint(mock_fetcher, mock_check_ids, mock_save_db, mock_email):
    mock_fetcher.fetch_by_queries = AsyncMock(return_value=[])

    headers = {"X-API-Key": "test_key"}
    response = client.get("/pesquisar-pcdf", headers=headers)
    assert response.status_code == 200


def test_scheduler_jobs_configured():
    with TestClient(app):
        jobs = scheduler.get_jobs()
        job_descriptions = [str(job.trigger) for job in jobs]
        has_09 = any("hour='9'" in d and "minute='0'" in d for d in job_descriptions)
        has_13 = any("hour='13'" in d and "minute='0'" in d for d in job_descriptions)
        has_19 = any("hour='19'" in d and "minute='0'" in d for d in job_descriptions)
        assert has_09, f"Job for 09:00 not found in {job_descriptions}"
        assert has_13, f"Job for 13:00 not found in {job_descriptions}"
        assert has_19, f"Job for 19:00 not found in {job_descriptions}"
