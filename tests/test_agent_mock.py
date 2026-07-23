import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime
from backend.models import NewsItem
from backend.agent import generate_chronological_summary

def test_generate_chronological_summary_empty():
    """Retorna mensagem amigável se a lista estiver vazia"""
    res = generate_chronological_summary([])
    assert "Nenhuma notícia" in res

@patch("backend.agent.httpx.Client.post")
def test_openrouter_summary_success(mock_post):
    """Testa se a chamada da API do OpenRouter gera o resumo cronológico"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": "📅 23/07/2026 - PCDF prende suspeito no DF\n🔗 https://www.metropoles.com/pcdf"
                }
            }
        ]
    }
    mock_post.return_value = mock_resp

    items = [
        NewsItem(
            id="1",
            title="PCDF prende suspeito no DF",
            url="https://www.metropoles.com/pcdf",
            publishedAt=datetime.now(),
            source="Metrópoles",
            snippet="Operação da Polícia Civil...",
            language="pt"
        )
    ]

    res = generate_chronological_summary(items)
    assert "PCDF prende suspeito" in res
