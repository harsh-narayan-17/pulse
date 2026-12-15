"""Outgoing email. Development logs messages; tests capture them in memory.

A real provider (Resend) is added with production deployment (Phase 11) behind the
same `EmailSender` protocol.
"""

import logging
from dataclasses import dataclass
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


memory_sender = MemoryEmailSender()
_console_sender = ConsoleEmailSender()


def get_email_sender() -> EmailSender:
    """FastAPI dependency returning the configured sender."""
    if get_settings().email_backend == "memory":
        return memory_sender
    return _console_sender
