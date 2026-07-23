import os
import httpx
from typing import List
import google.generativeai as genai
from dotenv import load_dotenv
from .models import NewsItem
from .logging_config import setup_logging

load_dotenv()
logger = setup_logging()

# Configurações do OpenRouter
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")

def get_gemini_fallback_summary(news_items: List[NewsItem]) -> str:
    """Fallback usando Google Gemini diretamente"""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        logger.error("GOOGLE_API_KEY ausente para fallback.")
        return "Erro: Falha no OpenRouter e chave do Gemini não foi encontrada no ambiente."

    logger.info("⚠️ Ativando FALLBACK para Google Gemini...")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')

    noticias_texto = ""
    for i, item in enumerate(news_items, 1):
        noticias_texto += f"\n--- Notícia #{i} ---\nTítulo: {item.title}\nData: {item.publishedAt}\nURL: {item.url}\nResumo: {item.snippet}\n"

    prompt = f"""Você é o Agente Especialista de Inteligência sobre a Polícia Civil do Distrito Federal (PCDF).

Por favor, analise as seguintes notícias coletadas do Metrópoles e produza um relatório organizado:

1. Ordene as ocorrências estritamente por ordem CRONOLÓGICA (da mais recente para a mais antiga).
2. Para cada notícia, forneça:
   - Data e Hora
   - Título da Matéria
   - Resumo Executivo objetivo dos fatos (2 a 3 frases)
   - Link direto para a matéria no Metrópoles

Notícias recebidas:
{noticias_texto}
"""
    try:
        response = model.generate_content(prompt)
        return f"[Fallback Gemini]\n\n{response.text}"
    except Exception as e:
        logger.error(f"Erro no Fallback Gemini: {e}")
        return "Erro crítico: Ambos os provedores de IA (OpenRouter e Gemini) falharam."

def generate_chronological_summary(news_items: List[NewsItem]) -> str:
    """
    Recebe as notícias filtradas da PCDF e utiliza a IA do OpenRouter para gerar
    um relatório organizado em ordem cronológica com resumos e links diretos.
    """
    if not news_items:
        return "Nenhuma notícia nova da PCDF encontrada nesta verificação."

    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    
    # Se não houver chave do OpenRouter configurada ou se for chave placeholder, tenta fallback
    if not openrouter_key or "insira_sua_chave" in openrouter_key:
        logger.warning("OPENROUTER_API_KEY não configurada no .env. Direcionando para o Fallback Gemini.")
        return get_gemini_fallback_summary(news_items)

    logger.info(f"🤖 Gerando relatório cronológico via OpenRouter ({DEFAULT_OPENROUTER_MODEL})...")

    # Formata a lista de notícias como texto de contexto
    noticias_texto = ""
    # Garante ordenação inicial por data no envio do contexto
    sorted_items = sorted(news_items, key=lambda x: str(x.publishedAt), reverse=True)
    
    for i, item in enumerate(sorted_items, 1):
        noticias_texto += f"\n--- Item #{i} ---\nTítulo: {item.title}\nData/Hora: {item.publishedAt}\nLink: {item.url}\nResumo: {item.snippet}\n"

    system_prompt = """Você é o Agente de Inteligência Especializado na Polícia Civil do Distrito Federal (PCDF).
Sua missão é organizar, sintetizar e apresentar um briefing executivo de inteligência das notícias recentes sobre a PCDF, Delegados e operações policiais no DF.

Diretrizes obrigatórias:
1. Apresente as matérias organizadas rigorosamente em ORDEM CRONOLÓGICA (da mais recente para a mais antiga).
2. Para cada matéria, inclua:
   - 📅 **Data/Hora**: [Data/Hora]
   - 📌 **Título**: [Título]
   - 📝 **Resumo Executivo**: [Resumo claro dos fatos, investigações ou operações]
   - 🔗 **Link da Matéria**: [URL completa]
3. Mantenha um tom profissional, jornalístico e objetivo.
"""

    user_message = f"Por favor, elabore o relatório cronológico com base nas notícias abaixo:\n{noticias_texto}"

    headers = {
        "Authorization": f"Bearer {openrouter_key}",
        "HTTP-Referer": "http://localhost:8001",
        "X-Title": "AgenteNoticiasSegPub",
        "Content-Type": "application/json"
    }

    payload = {
        "model": DEFAULT_OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        "temperature": 0.3
    }

    try:
        with httpx.Client(timeout=45.0) as client:
            response = client.post(OPENROUTER_URL, headers=headers, json=payload)
            if response.status_code == 200:
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                logger.info("✅ Relatório gerado com sucesso pela IA do OpenRouter.")
                return content
            else:
                logger.error(f"Erro no OpenRouter API (Status {response.status_code}): {response.text}")
                return get_gemini_fallback_summary(news_items)
    except Exception as e:
        logger.error(f"Exceção ao chamar OpenRouter: {e}")
        return get_gemini_fallback_summary(news_items)
