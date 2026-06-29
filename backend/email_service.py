import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import List
from .models import NewsItem
from .logging_config import setup_logging

logger = setup_logging()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
EMAIL_TO = os.getenv("EMAIL_TO", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", SMTP_USER)


def _montar_html(novas: List[NewsItem], antigas: List[NewsItem]) -> str:
    now = datetime.now().strftime("%d/%m/%Y %H:%M")

    def item_html(item: NewsItem) -> str:
        return f"""
        <li style="margin-bottom: 16px;">
            <strong>{item.title}</strong> <em>({item.source})</em><br>
            {item.snippet}<br>
            <a href="{item.url}" target="_blank">Ler completa</a><br>
            <small style="color: #888;">Publicado em: {item.publishedAt.strftime('%d/%m/%Y %H:%M') if hasattr(item.publishedAt, 'strftime') else item.publishedAt}</small>
        </li>"""

    novas_html = "".join(item_html(n) for n in novas) if novas else "<p>Nenhuma notícia nova encontrada.</p>"
    antigas_html = "".join(item_html(a) for a in antigas) if antigas else "<p>Nenhuma notícia anterior.</p>"

    return f"""
    <html>
    <head><meta charset="utf-8"></head>
    <body style="font-family: Arial, sans-serif; max-width: 700px; margin: 0 auto;">
        <h2 style="color: #e91e63;">🚔 Alerta PCDF — Segurança Pública</h2>
        <p><strong>{now}</strong></p>
        <hr>

        <h3 style="color: #2e7d32;">🆕 Notícias Recentes ({len(novas)})</h3>
        <ul style="list-style: none; padding: 0;">{novas_html}</ul>
        <hr>

        <h3 style="color: #555;">📂 Notícias Anteriores ({len(antigas)})</h3>
        <ul style="list-style: none; padding: 0;">{antigas_html}</ul>
        <hr>
        <p style="color: #999; font-size: 12px;">E-mail automático do Agente de Notícias — Segurança Pública DF</p>
    </body>
    </html>
    """


async def enviar_alerta_pcdf(novas: List[NewsItem], antigas: List[NewsItem]) -> bool:
    if not novas:
        logger.info("Nenhuma notícia nova — e-mail não enviado.")
        return False

    if not all([SMTP_USER, SMTP_PASS, EMAIL_TO]):
        logger.warning("Credenciais SMTP incompletas — e-mail não enviado.")
        return False

    assunto = f"🔔 Alerta PCDF — {len(novas)} nova(s) notícia(s) ({datetime.now().strftime('%d/%m/%Y %H:%M')})"
    html = _montar_html(novas, antigas)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = assunto
    msg["From"] = EMAIL_FROM
    msg["To"] = EMAIL_TO
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(EMAIL_FROM, [EMAIL_TO], msg.as_string())
        logger.info(f"E-mail enviado com {len(novas)} nova(s) e {len(antigas)} antiga(s).")
        return True
    except Exception as e:
        logger.error(f"Falha ao enviar e-mail: {e}")
        return False
