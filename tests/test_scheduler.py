import pytest
from unittest.mock import patch, MagicMock
from backend.fetch_script import run_pipeline

@patch("backend.fetch_script.NewsFetcher.fetch_metropoles_rss")
@patch("backend.fetch_script.filter_new_items")
@patch("backend.fetch_script.generate_chronological_summary")
@patch("backend.fetch_script.send_email_report")
@patch("backend.fetch_script.save_to_db")
def test_pipeline_execution(mock_save, mock_email, mock_summary, mock_filter, mock_fetch):
    """Testa a execução do pipeline completo de coleta e envio do script CLI"""
    mock_news = [MagicMock()]
    mock_fetch.return_value = mock_news
    mock_filter.return_value = mock_news
    mock_summary.return_value = "Relatório Mock PCDF"
    mock_email.return_value = True
    mock_save.return_value = 1

    run_pipeline()

    assert mock_fetch.called
    assert mock_filter.called
    assert mock_summary.called
    assert mock_email.called
    assert mock_save.called
