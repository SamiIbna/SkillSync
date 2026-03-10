import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def send_email(to_email: str, subject: str, html: str):
    host = current_app.config.get("SMTP_HOST", "").strip()
    port = int(current_app.config.get("SMTP_PORT", 587))
    username = current_app.config.get("SMTP_USERNAME", "").strip()
    password = current_app.config.get("SMTP_PASSWORD", "").strip()
    use_tls = current_app.config.get("SMTP_USE_TLS", True)

    mail_from = current_app.config.get("MAIL_FROM", "").strip()
    from_name = current_app.config.get("MAIL_FROM_NAME", "SkillSync").strip()

    if not host or not mail_from:
        raise RuntimeError("SMTP not configured")

    msg = EmailMessage()
    msg["From"] = f"{from_name} <{mail_from}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content("This email requires HTML support.")
    msg.add_alternative(html, subtype="html")

    ctx = ssl.create_default_context()
    with smtplib.SMTP(host, port, timeout=30) as server:
        if use_tls:
            server.starttls(context=ctx)
        if username and password:
            server.login(username, password)
        server.send_message(msg)
