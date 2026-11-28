from email.message import EmailMessage
import smtplib
import ssl
from app.config import settings

def send_password_reset_email(to_email: str, token: str) -> bool:
    if not all((settings.smtp_host, settings.smtp_from, settings.public_app_url)):
        return False
    reset_url = settings.public_app_url.rstrip("/") + "/?reset_token=" + token
    message = EmailMessage()
    message["Subject"] = "Dailywork password reset"
    message["From"] = settings.smtp_from
    message["To"] = to_email
    message.set_content(
        "A password reset was requested for your Dailywork account.\n\n"
        f"Use this link within 30 minutes: {reset_url}\n\n"
        "If you did not request this, ignore this email."
    )
    context = ssl.create_default_context()
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.ehlo()
        if settings.smtp_starttls:
            server.starttls(context=context)
            server.ehlo()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)
    return True
