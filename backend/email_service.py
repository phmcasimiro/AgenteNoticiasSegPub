import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from .logging_config import setup_logging

logger = setup_logging()

def send_email_report(report_content: str, subject_suffix: str = "") -> bool:
    """
    Envia o relatório produzido pelo Agente de IA no corpo do e-mail.
    """
    smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    destination_email = os.getenv("DESTINATION_EMAIL")

    if not smtp_user or not smtp_password or not destination_email:
        logger.warning("⚠️ Configurações de e-mail (SMTP_USER, SMTP_PASSWORD, DESTINATION_EMAIL) não encontradas no .env. Envio ignorado.")
        return False

    date_str = datetime.now().strftime("%d/%m/%Y - %H:%H")
    subject = f"🚔 Relatório de Inteligência PCDF {subject_suffix} [{date_str}]"

    # Monta mensagem multipart
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = destination_email

    # Corpo em Texto Simples
    text_body = f"RELATÓRIO DE NOTÍCIAS PCDF - {date_str}\n\n{report_content}"
    
    # Corpo em HTML formatado
    html_content = report_content.replace("\n", "<br>")
    html_body = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <div style="background-color: #0d1b2a; color: white; padding: 15px; text-align: center; border-radius: 5px;">
            <h2>🚔 Relatório de Inteligência - Polícia Civil do DF</h2>
            <p style="margin: 0; font-size: 0.9em;">Gerado em {date_str}</p>
        </div>
        <div style="padding: 20px; background-color: #f8f9fa; border: 1px solid #ddd; margin-top: 15px; border-radius: 5px;">
            {html_content}
        </div>
        <footer style="margin-top: 20px; font-size: 0.8em; color: #777; text-align: center;">
            <p>Agente de Notícias da PCDF | Monitoramento Metrópoles</p>
        </footer>
      </body>
    </html>
    """

    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    try:
        logger.info(f"📧 Conectando ao servidor SMTP ({smtp_server}:{smtp_port})...")
        server = smtplib.SMTP(smtp_server, smtp_port, timeout=15)
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.sendmail(smtp_user, [destination_email], msg.as_string())
        server.quit()
        logger.info(f"✅ E-mail enviado com sucesso para {destination_email}!")
        return True
    except Exception as e:
        logger.error(f"❌ Erro ao enviar e-mail: {e}")
        return False
