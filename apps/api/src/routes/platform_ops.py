"""Tenant-approved, time-limited platform support access grant endpoints (ADM-001)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from apps.api.src.dependencies import (
    get_authenticated_principal,
    get_db,
    get_platform_operations_service,
    require_perm,
)
from apps.api.src.schemas.platform_ops import (
    SupportGrantApproveRequest,
    SupportGrantRequestCreate,
    SupportGrantResponse,
)
from backend.modules.identity_access.domain.models import User
from backend.modules.platform_operations.application.service import PlatformOperationsService
from backend.platform.context import ActorContext

router = APIRouter(prefix="/support-access-grants", tags=["platform-operations"])


def _to_grant_response(g) -> SupportGrantResponse:
    return SupportGrantResponse(
        id=g.id,
        organization_id=g.organization_id,
        requested_by_user_id=g.requested_by_user_id,
        approved_by_user_id=g.approved_by_user_id,
        revoked_by_user_id=g.revoked_by_user_id,
        reason_code=g.reason_code,
        reason_detail=g.reason_detail,
        status=g.status,
        requested_duration_minutes=g.requested_duration_minutes,
        expires_at=g.expires_at,
        approved_at=g.approved_at,
        revoked_at=g.revoked_at,
        created_at=g.created_at,
    )


@router.post("/request", response_model=SupportGrantResponse, status_code=201)
def request_support_grant(
    payload: SupportGrantRequestCreate,
    request: Request,
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    session: Session = Depends(get_db),
    ops: PlatformOperationsService = Depends(get_platform_operations_service),
) -> SupportGrantResponse:
    """Super Admin requests reason-coded, time-limited support access to an organization."""
    user, _ = principal
    grant = ops.request_support_grant(
        session,
        requester=user,
        organization_id=payload.organization_id,
        reason_code=payload.reason_code,
        reason_detail=payload.reason_detail,
        duration_minutes=payload.duration_minutes,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return _to_grant_response(grant)


@router.get("/my-requests", response_model=list[SupportGrantResponse])
def list_my_support_requests(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    session: Session = Depends(get_db),
    ops: PlatformOperationsService = Depends(get_platform_operations_service),
) -> list[SupportGrantResponse]:
    """Allow an authenticated Super Admin to inspect their own support grant statuses."""
    user, _ = principal
    return [
        _to_grant_response(g)
        for g in ops.list_requester_grants(session, requester=user, limit=limit, offset=offset)
    ]


@router.get("", response_model=list[SupportGrantResponse])
def list_organization_support_grants(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    ops: PlatformOperationsService = Depends(get_platform_operations_service),
) -> list[SupportGrantResponse]:
    """List support access grants scoped to the actor's active organization."""
    return [
        _to_grant_response(g)
        for g in ops.list_org_grants(session, actor=actor, limit=limit, offset=offset)
    ]


@router.post("/{grant_id}/approve", response_model=SupportGrantResponse)
def approve_support_grant(
    grant_id: uuid.UUID,
    payload: SupportGrantApproveRequest | None = None,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    ops: PlatformOperationsService = Depends(get_platform_operations_service),
) -> SupportGrantResponse:
    """Organization Owner approves a pending time-limited support access grant."""
    grant = ops.approve_grant(
        session,
        actor=actor,
        grant_id=grant_id,
        duration_minutes=payload.duration_minutes if payload else None,
    )
    return _to_grant_response(grant)


@router.post("/{grant_id}/reject", response_model=SupportGrantResponse)
def reject_support_grant(
    grant_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    ops: PlatformOperationsService = Depends(get_platform_operations_service),
) -> SupportGrantResponse:
    """Organization Owner rejects a pending support access grant."""
    grant = ops.reject_grant(session, actor=actor, grant_id=grant_id)
    return _to_grant_response(grant)


@router.post("/{grant_id}/revoke", response_model=SupportGrantResponse)
def revoke_support_grant(
    grant_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    ops: PlatformOperationsService = Depends(get_platform_operations_service),
) -> SupportGrantResponse:
    """Organization Owner immediately revokes an active or pending support access grant."""
    grant = ops.revoke_grant(session, actor=actor, grant_id=grant_id)
    return _to_grant_response(grant)
