"""Tenant-approved, reason-coded, time-limited platform support grant lifecycle."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.modules.audit.application.service import AuditService
from backend.modules.identity_access.domain.models import Organization, User
from backend.modules.platform_operations.domain.models import SupportAccessGrant
from backend.platform.context import ActorContext
from backend.platform.errors import AuthorizationError, ConflictError, NotFoundError, ValidationAppError
from backend.platform.persistence import TenantQueryGuard

ALLOWED_REASON_CODES: frozenset[str] = frozenset(
    {
        "incident_investigation",
        "onboarding_assistance",
        "data_remediation",
        "compliance_audit",
    }
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class PlatformOperationsService:
    """Enforces separation of powers for Super Admin tenant support access."""

    def request_support_grant(
        self,
        session: Session,
        *,
        requester: User,
        organization_id: uuid.UUID,
        reason_code: str,
        reason_detail: str,
        duration_minutes: int = 60,
        correlation_id: str | None = None,
    ) -> SupportAccessGrant:
        """Create a pending support grant request strictly by an authenticated Platform Super Admin."""
        if not requester.is_super_admin:
            raise AuthorizationError("Platform Super Admin privileges are required to request support access.")
        org = session.get(Organization, organization_id)
        if org is None:
            raise NotFoundError("Target organization not found.")
        if reason_code not in ALLOWED_REASON_CODES:
            raise ValidationAppError(
                f"Unsupported reason_code. Allowed values: {', '.join(sorted(ALLOWED_REASON_CODES))}."
            )
        if duration_minutes < 15 or duration_minutes > 1440:
            raise ValidationAppError("duration_minutes must be between 15 and 1440 minutes.")
        clean_detail = reason_detail.strip()
        if len(clean_detail) < 5:
            raise ValidationAppError("reason_detail must be at least 5 characters.")

        grant = SupportAccessGrant(
            organization_id=organization_id,
            requested_by_user_id=requester.id,
            reason_code=reason_code,
            reason_detail=clean_detail,
            status="pending",
            requested_duration_minutes=duration_minutes,
        )
        session.add(grant)
        session.flush()
        AuditService.record(
            session,
            organization_id=organization_id,
            actor_user_id=requester.id,
            action="support_grant.requested",
            target_type="support_access_grant",
            target_id=str(grant.id),
            correlation_id=correlation_id,
            metadata={
                "reason_code": reason_code,
                "duration_minutes": duration_minutes,
            },
        )
        session.commit()
        return grant

    def list_org_grants(
        self,
        session: Session,
        *,
        actor: ActorContext,
        limit: int = 50,
        offset: int = 0,
    ) -> list[SupportAccessGrant]:
        """List support grants belonging strictly to the active organization."""
        rows = list(
            session.scalars(
                TenantQueryGuard.select_for_org(SupportAccessGrant, actor.organization_id)
                .order_by(SupportAccessGrant.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        now = datetime.now(timezone.utc)
        dirty = False
        for g in rows:
            if g.status == "approved" and g.expires_at is not None and _ensure_utc(g.expires_at) <= now:
                g.status = "expired"
                dirty = True
        if dirty:
            session.commit()
        return rows

    def list_requester_grants(
        self,
        session: Session,
        *,
        requester: User,
        limit: int = 50,
        offset: int = 0,
    ) -> list[SupportAccessGrant]:
        """Allow a Platform Super Admin to view status of their own grant requests (no tenant content)."""
        if not requester.is_super_admin:
            raise AuthorizationError("Platform Super Admin privileges are required.")
        return list(
            session.scalars(
                select(SupportAccessGrant)
                .where(SupportAccessGrant.requested_by_user_id == requester.id)
                .order_by(SupportAccessGrant.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )

    def approve_grant(
        self,
        session: Session,
        *,
        actor: ActorContext,
        grant_id: uuid.UUID,
        duration_minutes: int | None = None,
    ) -> SupportAccessGrant:
        """Approve a pending support grant strictly by an authorized Organization Owner."""
        grant = TenantQueryGuard.get_for_org_or_404(
            session,
            SupportAccessGrant,
            actor.organization_id,
            grant_id,
            resource_name="Support access grant",
        )
        if grant.requested_by_user_id == actor.user_id:
            raise AuthorizationError("Requesters cannot approve their own support access grant.")
        if grant.status != "pending":
            raise ConflictError(f"Cannot approve support grant in '{grant.status}' state.")
        effective_minutes = duration_minutes if duration_minutes is not None else grant.requested_duration_minutes
        if effective_minutes < 15 or effective_minutes > 1440:
            raise ValidationAppError("duration_minutes must be between 15 and 1440 minutes.")

        now = datetime.now(timezone.utc)
        grant.status = "approved"
        grant.approved_by_user_id = actor.user_id
        grant.approved_at = now
        grant.expires_at = now + timedelta(minutes=effective_minutes)

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="support_grant.approved",
            target_type="support_access_grant",
            target_id=str(grant.id),
            correlation_id=actor.correlation_id,
            metadata={"duration_minutes": effective_minutes, "expires_at": grant.expires_at.isoformat()},
        )
        session.commit()
        return grant

    def reject_grant(
        self,
        session: Session,
        *,
        actor: ActorContext,
        grant_id: uuid.UUID,
    ) -> SupportAccessGrant:
        """Reject a pending support access grant."""
        grant = TenantQueryGuard.get_for_org_or_404(
            session,
            SupportAccessGrant,
            actor.organization_id,
            grant_id,
            resource_name="Support access grant",
        )
        if grant.status != "pending":
            raise ConflictError(f"Cannot reject support grant in '{grant.status}' state.")
        grant.status = "rejected"
        grant.revoked_by_user_id = actor.user_id
        grant.revoked_at = datetime.now(timezone.utc)

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="support_grant.rejected",
            target_type="support_access_grant",
            target_id=str(grant.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return grant

    def revoke_grant(
        self,
        session: Session,
        *,
        actor: ActorContext,
        grant_id: uuid.UUID,
    ) -> SupportAccessGrant:
        """Immediately revoke an active or pending support access grant."""
        grant = TenantQueryGuard.get_for_org_or_404(
            session,
            SupportAccessGrant,
            actor.organization_id,
            grant_id,
            resource_name="Support access grant",
        )
        if grant.status in {"revoked", "rejected", "expired"}:
            return grant
        grant.status = "revoked"
        grant.revoked_by_user_id = actor.user_id
        grant.revoked_at = datetime.now(timezone.utc)

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="support_grant.revoked",
            target_type="support_access_grant",
            target_id=str(grant.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return grant
