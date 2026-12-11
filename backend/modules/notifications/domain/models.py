"""SQLAlchemy model for idempotent, observable transactional email deliveries."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.platform.persistence.base import Base, TenantScopedMixin, UUIDPrimaryKeyMixin, utcnow


class EmailDelivery(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Records every transactional email attempt and outcome without sensitive content."""

    __tablename__ = "email_deliveries"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_email_deliveries_org_idem"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_email_deliveries_org_status", "organization_id", "status"),
    )

    recipient_email: Mapped[str] = mapped_column(String(320), nullable=False)
    template_key: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="brevo")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    provider_message_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )
