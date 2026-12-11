"""Application service for recording and querying tenant-scoped audit events."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from backend.modules.audit.domain.models import AuditEvent
from backend.platform.observability import redact_mapping
from backend.platform.persistence import TenantQueryGuard


class AuditService:
    """Append-only audit writer and tenant-scoped reader."""

    @staticmethod
    def record(
        session: Session,
        *,
        organization_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        action: str,
        target_type: str,
        target_id: str | None = None,
        outcome: str = "success",
        correlation_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Append a sanitized audit event inside the caller's transaction."""
        event_row = AuditEvent(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            outcome=outcome,
            correlation_id=correlation_id,
            metadata_json=redact_mapping(metadata or {}),
        )
        session.add(event_row)
        session.flush()
        return event_row

    @staticmethod
    def list_for_organization(
        session: Session,
        *,
        organization_id: uuid.UUID,
        action: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditEvent]:
        """List audit events strictly within the validated organization."""
        bounded_limit = max(1, min(limit, 100))
        bounded_offset = max(0, offset)
        stmt = TenantQueryGuard.select_for_org(AuditEvent, organization_id)
        if action:
            stmt = stmt.where(AuditEvent.action == action)
        stmt = stmt.order_by(AuditEvent.created_at.desc()).offset(bounded_offset).limit(bounded_limit)
        return list(session.scalars(stmt).all())
