import pytest
import os

os.environ["APP_API_KEY"] = "test_key"

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health_check_public():
    """Health Check deve ser público sem autenticação"""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_news_unauthorized():
    """Acesso ao endpoint /news sem X-API-Key deve retornar 401"""
    response = client.get("/news?q=pcdf")
    assert response.status_code == 401

def test_trigger_pipeline_unauthorized():
    """Acesso ao acionamento de pipeline sem X-API-Key deve retornar 401"""
    response = client.post("/trigger-pcdf-pipeline")
    assert response.status_code == 401

def test_news_authorized():
    """Acesso ao endpoint /news com a chave de API deve funcionar"""
    headers = {"X-API-Key": "test_key"}
    response = client.get("/news?q=pcdf", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
