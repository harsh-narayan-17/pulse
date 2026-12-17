"""Outgoing email. Development logs messages; tests capture them in memory; production
sends them over SMTP (Gmail with an app password, or any provider's SMTP relay).
"""

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from email.utils import formataddr, make_msgid
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class ConsoleEmailSender:
    def send(self, message: EmailMessage) -> None:
        logger.info(
            "Email to %s: %s\n%s", message.to, message.subject, message.text, extra={"email": True}
        )


class MemoryEmailSender:
    def __init__(self) -> None:
        self.outbox: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)


class SmtpEmailSender:
    """Sends over SMTP with STARTTLS. A failure is logged (and so reported to error
    monitoring), never raised: a mail outage mustn't fail sign-up or roll back the
    token whose link was being sent. The user can ask for the email again."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        sender: str,
        sender_name: str,
        timeout: float,
    ) -> None:
        self.host, self.port, self.timeout = host, port, timeout
        self.username, self.password = username, password
        self.sender, self.sender_name = sender, sender_name

    def build(self, message: EmailMessage) -> MimeMessage:
        mime = MimeMessage()
        mime["From"] = formataddr((self.sender_name, self.sender))
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime["Message-ID"] = make_msgid(domain=self.sender.rpartition("@")[2] or None)
        mime.set_content(message.text)
        return mime

    def send(self, message: EmailMessage) -> None:
        try:
            with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(self.username, self.password)
                smtp.send_message(self.build(message))
        except (OSError, smtplib.SMTPException):
            # The address and subject identify the email for support without the body,
            # which may hold a sign-in link.
            logger.exception("Email could not be sent", extra={"email_subject": message.subject})


memory_sender = MemoryEmailSender()
_console_sender = ConsoleEmailSender()
_smtp_sender: SmtpEmailSender | None = None


def get_email_sender() -> EmailSender:
    """FastAPI dependency returning the configured sender."""
    global _smtp_sender
    settings = get_settings()
    if settings.email_backend == "memory":
        return memory_sender
    if settings.email_backend == "smtp":
        if _smtp_sender is None:
            _smtp_sender = SmtpEmailSender(
                settings.smtp_host,
                settings.smtp_port,
                settings.smtp_username,
                settings.smtp_password,
                settings.email_from or settings.smtp_username,
                settings.email_from_name,
                settings.smtp_timeout_seconds,
            )
        return _smtp_sender
    return _console_sender
