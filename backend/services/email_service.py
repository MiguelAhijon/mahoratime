import os
import smtplib
from email.message import EmailMessage
from flask import current_app


def enviar_email(destinatario, asunto, texto):
    """Envía correo por SMTP. En desarrollo puede usar MAIL_MODE=console."""
    modo = os.environ.get("MAIL_MODE", "console").strip().lower()
    remitente = os.environ.get("MAIL_FROM", "MAHORATIME <no-reply@mahoratime.es>")

    if modo == "console":
        current_app.logger.warning(
            "MAIL_MODE=console. Correo para %s | %s | %s",
            destinatario,
            asunto,
            texto.replace("\n", " | "),
        )
        return True

    host = os.environ.get("SMTP_HOST", "").strip()
    port = int(os.environ.get("SMTP_PORT", "587"))
    usuario = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "")
    usar_tls = os.environ.get("SMTP_USE_TLS", "1").strip().lower() in {"1", "true", "si", "sí", "yes"}

    if not host:
        raise RuntimeError("SMTP_HOST no está configurado.")

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = remitente
    mensaje["To"] = destinatario
    mensaje.set_content(texto)

    with smtplib.SMTP(host, port, timeout=20) as servidor:
        if usar_tls:
            servidor.starttls()
        if usuario:
            servidor.login(usuario, password)
        servidor.send_message(mensaje)
    return True
