import smtplib
from collections.abc import Mapping, Sequence
from email.message import EmailMessage

from app.core.helpers.templates import render_html_template
from app.core.logging import logger
from app.settings import settings
from app.users.schema import User


def _message(
    recipient: User, *, title: str, details: Mapping[str, str], url: str, reason: str
) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = " ".join(title.split())
    message["From"] = settings.FROM_MAIL_ADDRESS
    message["To"] = recipient.email
    facts = "\n".join(f"{label}: {value}" for label, value in details.items())
    message.set_content(f"{title}\n\n{facts}\n\nReview request: {url}\n\n{reason}\n")
    message.add_alternative(
        render_html_template(
            "request_email.html",
            {
                "portal_name": settings.PORTAL_NAME,
                "title": title,
                "details": details,
                "url": url,
                "reason": reason,
                "button_color": settings.EMAIL_BUTTON_COLOR,
                "outro": settings.EMAIL_OUTRO,
            },
        ),
        subtype="html",
    )
    return message


def send_mail(
    recipients: Sequence[User],
    *,
    title: str,
    details: Mapping[str, str],
    url: str,
    reason: str,
) -> None:
    try:
        for recipient in recipients:
            message = _message(
                recipient, title=title, details=details, url=url, reason=reason
            )
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                if not settings.SMTP_NO_LOGIN and settings.SMTP_HOST != "localhost":
                    server.starttls()
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(message)
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
