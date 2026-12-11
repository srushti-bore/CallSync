"""Idempotent transactional notification service."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.modules.notifications.domain.models import EmailDelivery
from backend.modules.notifications.ports.email import EmailPort, EmailSendRequest


class NotificationService:
    """Dispatches tenant-scoped emails idempotently and records delivery outcomes."""

    def __init__(self, email_port: EmailPort) -> None:
        self._email_port = email_port

    def send_transactional_email(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        template_key: str,
        recipient_email: str,
        recipient_name: str,
        subject: str,
        html_body: str,
        text_body: str,
        idempotency_key: str,
    ) -> EmailDelivery:
        """Send an email at most once per (organization_id, idempotency_key)."""
        existing = session.scalar(
            select(EmailDelivery).where(
                EmailDelivery.organization_id == organization_id,
                EmailDelivery.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return existing

        result = self._email_port.send_email(
            EmailSendRequest(
                recipient_email=recipient_email,
                recipient_name=recipient_name,
                subject=subject,
                html_body=html_body,
                text_body=text_body,
                idempotency_key=idempotency_key,
            )
        )
        delivery = EmailDelivery(
            organization_id=organization_id,
            recipient_email=recipient_email,
            template_key=template_key,
            idempotency_key=idempotency_key,
            provider=result.provider,
            status="sent" if result.accepted else "failed",
            provider_message_id=result.provider_message_id,
            error_message=result.error_message,
        )
        session.add(delivery)
        session.flush()
        return delivery
