import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["APP_API_KEY"] = "test_key"
os.environ["ZEN_API_KEY"] = "test_zen_key"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./data/test.db"
os.makedirs("data", exist_ok=True)

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_health_check_public():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_news_unauthorized():
    response = client.get("/news?q=teste")
    assert response.status_code == 401
    assert "Invalid or missing API Key" in response.json()["detail"]


def test_news_authorized():
    headers = {"X-API-Key": "test_key"}
    response = client.get("/news?q=policia_teste_mock", headers=headers)
    assert response.status_code != 401


def test_history_authorized():
    headers = {"X-API-Key": "test_key"}
    response = client.get("/history?q=segurança", headers=headers)
    assert response.status_code != 401
