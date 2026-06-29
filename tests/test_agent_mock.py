from unittest.mock import MagicMock, patch
from backend.agent import get_agent_response


@patch("backend.agent.get_client")
def test_zen_success(mock_get_client):
    """Test successful OpenCode Zen response"""
    mock_client = MagicMock()
    mock_completion = MagicMock()
    mock_completion.choices[0].message.content = "Resposta do Agente Zen"
    mock_completion.choices[0].message.tool_calls = None
    mock_client.chat.completions.create.return_value = mock_completion
    mock_get_client.return_value = mock_client

    with patch("backend.agent.ZEN_API_KEY", "test_key"):
        response = get_agent_response("Teste")

    assert response == "Resposta do Agente Zen"


@patch("backend.agent.get_client")
def test_zen_fallback_after_retries(mock_get_client):
    """Test that after exhausting retries, an error message is returned"""
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = Exception("API Error")
    mock_get_client.return_value = mock_client

    with patch("backend.agent.ZEN_API_KEY", "test_key"):
        with patch("backend.agent.ZEN_MAX_RETRIES", 1):
            response = get_agent_response("Teste")

    assert "Erro ao processar" in response


def test_zen_no_key():
    """Test error when ZEN_API_KEY is not set"""
    with patch("backend.agent.ZEN_API_KEY", None):
        with patch("backend.agent._client", None):
            response = get_agent_response("Teste")
    assert "ZEN_API_KEY não encontrada" in response
