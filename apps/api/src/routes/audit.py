"""Tenant-scoped, permission-checked audit log query endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.src.dependencies import get_db, require_perm
from apps.api.src.schemas.audit import AuditEventResponse
from backend.modules.audit.application.service import AuditService
from backend.platform.context import ActorContext

router = APIRouter(prefix="/audit-events", tags=["audit"])


@router.get("", response_model=list[AuditEventResponse])
def list_audit_events(
    action: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("audit:read")),
    session: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    """List append-only audit events strictly within the actor's active organization."""
    events = AuditService.list_for_organization(
        session,
        organization_id=actor.organization_id,
        action=action,
        limit=limit,
        offset=offset,
    )
    return [
        AuditEventResponse(
            id=ev.id,
            organization_id=ev.organization_id,
            actor_user_id=ev.actor_user_id,
            action=ev.action,
            target_type=ev.target_type,
            target_id=ev.target_id,
            outcome=ev.outcome,
            correlation_id=ev.correlation_id,
            metadata=ev.metadata_json,
            created_at=ev.created_at,
        )
        for ev in events
    ]
