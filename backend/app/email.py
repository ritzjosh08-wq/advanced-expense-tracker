"""Outgoing email (password-reset links).

Configure an SMTP server in backend/.env to send real email:

    SMTP_HOST=smtp.gmail.com        # or your provider's server
    SMTP_PORT=587
    SMTP_USERNAME=you@example.com
    SMTP_PASSWORD=app-password      # for Gmail, an "app password"
    SMTP_FROM="Expense Tracker <you@example.com>"
    SMTP_SECURITY=starttls          # starttls (port 587), ssl (port 465) or none

Without SMTP_HOST, emails are not sent: they are written to the API's log instead,
which is convenient in development.
"""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger("app.email")


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST"))


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = os.getenv("SMTP_FROM") or os.getenv("SMTP_USERNAME") or "no-reply@localhost"
    message["To"] = to
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")

    if not smtp_configured():
        logger.warning(
            "SMTP_HOST is not set, so this email was not sent.\nTo: %s\nSubject: %s\n\n%s",
            to,
            subject,
            text,
        )
        return

    host = os.environ["SMTP_HOST"]
    security = os.getenv("SMTP_SECURITY", "starttls").lower()
    port = int(os.getenv("SMTP_PORT") or (465 if security == "ssl" else 587))
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    context = ssl.create_default_context()

    try:
        if security == "ssl":
            server = smtplib.SMTP_SSL(host, port, context=context, timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
        with server:
            if security == "starttls":
                server.starttls(context=context)
            if username and password:
                server.login(username, password)
            server.send_message(message)
    except (smtplib.SMTPException, OSError):
        # Runs in a background task: log it rather than failing the request.
        logger.exception("Could not send email to %s", to)
