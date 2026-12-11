"""Provider-independent transactional email port."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EmailSendRequest:
    """Sanitized transactional email payload."""

    recipient_email: str
    recipient_name: str
    subject: str
    html_body: str
    text_body: str
    idempotency_key: str


@dataclass(frozen=True)
class EmailSendResult:
    """Outcome returned by an email provider adapter."""

    accepted: bool
    provider: str
    provider_message_id: str | None = None
    error_message: str | None = None


class EmailPort(Protocol):
    """Port interface implemented by Brevo or test email adapters."""

    def send_email(self, request: EmailSendRequest) -> EmailSendResult:
        """Deliver a single transactional email."""
        ...
