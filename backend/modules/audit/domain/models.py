"""Append-only AuditEvent model enforced at ORM boundary."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, Uuid, event, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.platform.errors import AuthorizationError
from backend.platform.persistence.base import Base, JSONBType, TenantScopedMixin, UUIDPrimaryKeyMixin, utcnow


class AuditEvent(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Immutable append-only audit record scoped to an organization."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_org_created", "organization_id", "created_at"),
        Index("ix_audit_events_org_action", "organization_id", "action"),
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    target_type: Mapped[str] = mapped_column(String(80), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="success")
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )


@event.listens_for(AuditEvent, "before_update")
def _block_audit_update(_mapper, _connection, _target) -> None:
    raise AuthorizationError("Audit events are append-only and cannot be modified.")


@event.listens_for(AuditEvent, "before_delete")
def _block_audit_delete(_mapper, _connection, _target) -> None:
    raise AuthorizationError("Audit events are append-only and cannot be deleted.")
