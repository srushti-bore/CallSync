"""Custom FastAPI authentication, session revocation, and actor-context services."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from backend.modules.audit.application.service import AuditService
from backend.modules.identity_access.domain.models import (
    Organization,
    OrganizationMembership,
    PasswordResetToken,
    RefreshToken,
    Role,
    RolePermission,
    User,
)
from backend.modules.notifications.application.service import NotificationService
from backend.modules.notifications.ports.email import EmailPort, EmailSendRequest
from backend.platform.authorization import DEFAULT_ROLE_DEFINITIONS
from backend.platform.config import Settings
from backend.platform.context import ActorContext
from backend.platform.errors import AuthenticationError, AuthorizationError, ConflictError, ValidationAppError
from backend.platform.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


@dataclass(frozen=True)
class TokenBundle:
    """Issued access and refresh tokens plus active organization metadata."""

    access_token: str
    refresh_token: str
    expires_in_seconds: int
    user: User
    active_organization_id: uuid.UUID | None


def _normalize_slug(name: str, explicit_slug: str | None = None) -> str:
    base = (explicit_slug or name).strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    if len(slug) < 2:
        raise ValidationAppError("Organization slug must contain at least 2 alphanumeric characters.")
    return slug


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AuthService:
    """Implements custom FastAPI auth (Argon2id, short-lived JWT, DB refresh rotation)."""

    def __init__(
        self,
        settings: Settings,
        notification_service: NotificationService | None = None,
        email_port: EmailPort | None = None,
    ) -> None:
        self._settings = settings
        self._notification_service = notification_service
        self._email_port = email_port

    def register_organization_owner(
        self,
        session: Session,
        *,
        organization_name: str,
        owner_email: str,
        owner_full_name: str,
        password: str,
        organization_slug: str | None = None,
        industry_type: str | None = None,
        device_info: str | None = None,
        correlation_id: str | None = None,
    ) -> TokenBundle:
        """Create a new isolated tenant, seed system roles, and onboard its owner."""
        normalized_email = owner_email.strip().lower()
        slug = _normalize_slug(organization_name, organization_slug)

        if session.scalar(select(User).where(User.email == normalized_email)) is not None:
            raise ConflictError("An account with this email already exists.")
        if session.scalar(select(Organization).where(Organization.slug == slug)) is not None:
            raise ConflictError("An organization with this slug already exists.")

        try:
            password_digest = hash_password(password)
        except ValueError as exc:
            raise ValidationAppError(str(exc)) from exc

        org = Organization(
            name=organization_name.strip(),
            slug=slug,
            status="active",
            industry_type=industry_type.strip() if industry_type else None,
        )
        session.add(org)
        session.flush()

        owner_role: Role | None = None
        for role_name, definition in DEFAULT_ROLE_DEFINITIONS.items():
            role = Role(
                organization_id=org.id,
                name=role_name,
                scope=str(definition["scope"]),
                is_system=bool(definition["is_system"]),
            )
            session.add(role)
            session.flush()
            for perm in definition["permissions"]:  # type: ignore[attr-defined]
                session.add(
                    RolePermission(
                        organization_id=org.id,
                        role_id=role.id,
                        permission=str(perm),
                    )
                )
            if role_name == "Organization Owner":
                owner_role = role

        assert owner_role is not None

        user = User(
            email=normalized_email,
            full_name=owner_full_name.strip(),
            password_hash=password_digest,
            is_active=True,
            auth_epoch=1,
        )
        session.add(user)
        session.flush()

        membership = OrganizationMembership(
            organization_id=org.id,
            user_id=user.id,
            role_id=owner_role.id,
            status="active",
        )
        session.add(membership)
        session.flush()

        bundle = self._issue_tokens(
            session,
            user=user,
            organization_id=org.id,
            device_info=device_info,
        )
        AuditService.record(
            session,
            organization_id=org.id,
            actor_user_id=user.id,
            action="organization.created",
            target_type="organization",
            target_id=str(org.id),
            correlation_id=correlation_id,
            metadata={"slug": org.slug, "owner_membership_id": str(membership.id)},
        )
        session.commit()
        return bundle

    def login(
        self,
        session: Session,
        *,
        email: str,
        password: str,
        organization_id: uuid.UUID | None = None,
        device_info: str | None = None,
        correlation_id: str | None = None,
    ) -> TokenBundle:
        """Verify credentials via Argon2id and issue short-lived JWT + refresh token."""
        normalized_email = email.strip().lower()
        user = session.scalar(select(User).where(User.email == normalized_email))
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        if not user.is_active:
            raise AuthorizationError("User account is deactivated.")

        active_org_id = self._resolve_login_organization(
            session, user_id=user.id, requested_org_id=organization_id
        )
        bundle = self._issue_tokens(
            session,
            user=user,
            organization_id=active_org_id,
            device_info=device_info,
        )
        if active_org_id is not None:
            AuditService.record(
                session,
                organization_id=active_org_id,
                actor_user_id=user.id,
                action="auth.login",
                target_type="user",
                target_id=str(user.id),
                correlation_id=correlation_id,
            )
        session.commit()
        return bundle

    def refresh_session(
        self,
        session: Session,
        *,
        raw_refresh_token: str,
        organization_id: uuid.UUID | None = None,
        device_info: str | None = None,
        correlation_id: str | None = None,
    ) -> TokenBundle:
        """Rotate an opaque refresh token and detect revoked-token reuse."""
        token_digest = hash_refresh_token(raw_refresh_token)
        existing = session.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_digest))
        if existing is None:
            raise AuthenticationError("Invalid refresh token.")

        now = datetime.now(timezone.utc)
        user = session.get(User, existing.user_id)
        if user is None or not user.is_active:
            raise AuthorizationError("User account is inactive.")

        if existing.revoked_at is not None:
            # Reuse of a rotated/revoked token indicates potential theft: revoke entire family.
            self._revoke_token_family(session, family_id=existing.family_id, now=now)
            first_org = self._first_active_org_id(session, user_id=user.id)
            if first_org is not None:
                AuditService.record(
                    session,
                    organization_id=first_org,
                    actor_user_id=user.id,
                    action="auth.refresh_reuse_detected",
                    target_type="refresh_token",
                    target_id=str(existing.id),
                    outcome="revoked",
                    correlation_id=correlation_id,
                    metadata={"family_id": str(existing.family_id)},
                )
            session.commit()
            raise AuthenticationError("Refresh token has been revoked; session family invalidated.")

        if _ensure_utc(existing.expires_at) <= now:
            existing.revoked_at = now
            session.commit()
            raise AuthenticationError("Refresh token has expired.")

        active_org_id = self._resolve_login_organization(
            session, user_id=user.id, requested_org_id=organization_id
        )
        new_bundle, new_token_row = self._issue_tokens_with_record(
            session,
            user=user,
            organization_id=active_org_id,
            family_id=existing.family_id,
            device_info=device_info or existing.device_info,
        )
        existing.revoked_at = now
        existing.replaced_by_id = new_token_row.id
        session.commit()
        return new_bundle

    def logout(
        self,
        session: Session,
        *,
        user: User,
        raw_refresh_token: str | None = None,
        revoke_all_sessions: bool = False,
        organization_id: uuid.UUID | None = None,
        correlation_id: str | None = None,
    ) -> None:
        """Revoke current refresh token family or all user sessions immediately."""
        now = datetime.now(timezone.utc)
        if revoke_all_sessions:
            self.revoke_all_user_sessions(
                session,
                user=user,
                reason="logout_all",
                organization_id=organization_id,
                correlation_id=correlation_id,
            )
            return

        if raw_refresh_token:
            token_digest = hash_refresh_token(raw_refresh_token)
            existing = session.scalar(
                select(RefreshToken).where(
                    RefreshToken.token_hash == token_digest,
                    RefreshToken.user_id == user.id,
                )
            )
            if existing is not None:
                self._revoke_token_family(session, family_id=existing.family_id, now=now)
        user.auth_epoch += 1

        audit_org = organization_id or self._first_active_org_id(session, user_id=user.id)
        if audit_org is not None:
            AuditService.record(
                session,
                organization_id=audit_org,
                actor_user_id=user.id,
                action="auth.logout",
                target_type="user",
                target_id=str(user.id),
                correlation_id=correlation_id,
            )
        session.commit()

    def revoke_all_user_sessions(
        self,
        session: Session,
        *,
        user: User,
        reason: str,
        organization_id: uuid.UUID | None = None,
        correlation_id: str | None = None,
    ) -> None:
        """Invalidate all access and refresh tokens for a user (password change/deactivation/role change)."""
        now = datetime.now(timezone.utc)
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        user.auth_epoch += 1
        audit_org = organization_id or self._first_active_org_id(session, user_id=user.id)
        if audit_org is not None:
            AuditService.record(
                session,
                organization_id=audit_org,
                actor_user_id=user.id,
                action="auth.sessions_revoked",
                target_type="user",
                target_id=str(user.id),
                correlation_id=correlation_id,
                metadata={"reason": reason},
            )
        session.commit()

    def request_password_reset(
        self,
        session: Session,
        *,
        email: str,
        requested_ip: str | None = None,
        correlation_id: str | None = None,
    ) -> None:
        """Issue a single-use password reset token if account exists and is active (anti-enumeration)."""
        normalized_email = email.strip().lower()
        user = session.scalar(select(User).where(User.email == normalized_email))
        if user is None or not user.is_active:
            return

        now = datetime.now(timezone.utc)
        # Invalidate any previously issued unused tokens for this user.
        session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )

        raw_token = generate_refresh_token()
        token_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_token),
            expires_at=now + timedelta(minutes=self._settings.password_reset_token_ttl_minutes),
            requested_ip=requested_ip[:64] if requested_ip else None,
        )
        session.add(token_row)
        session.flush()

        reset_url = f"{self._settings.web_app_url.rstrip('/')}/reset-password?token={raw_token}"
        subject = "Reset your CallSync password"
        text_body = (
            f"Hello {user.full_name},\n\n"
            f"Use this single-use link to reset your CallSync password (valid for "
            f"{self._settings.password_reset_token_ttl_minutes} minutes): {reset_url}\n\n"
            "If you did not request this reset, you can safely ignore this message."
        )
        html_body = (
            f"<p>Hello {user.full_name},</p>"
            f"<p>Reset your CallSync password using this single-use link: "
            f'<a href="{reset_url}">Reset Password</a></p>'
            f"<p>Expires in {self._settings.password_reset_token_ttl_minutes} minutes.</p>"
        )

        primary_org = self._first_active_org_id(session, user_id=user.id)
        idempotency_key = f"pwreset:{token_row.id}"
        if primary_org is not None:
            if self._notification_service is not None:
                self._notification_service.send_transactional_email(
                    session,
                    organization_id=primary_org,
                    template_key="password_reset",
                    recipient_email=user.email,
                    recipient_name=user.full_name,
                    subject=subject,
                    html_body=html_body,
                    text_body=text_body,
                    idempotency_key=idempotency_key,
                )
            elif self._email_port is not None:
                self._email_port.send_email(
                    EmailSendRequest(
                        recipient_email=user.email,
                        recipient_name=user.full_name,
                        subject=subject,
                        html_body=html_body,
                        text_body=text_body,
                        idempotency_key=idempotency_key,
                    )
                )
            AuditService.record(
                session,
                organization_id=primary_org,
                actor_user_id=user.id,
                action="auth.password_reset_requested",
                target_type="user",
                target_id=str(user.id),
                correlation_id=correlation_id,
                metadata={"token_id": str(token_row.id)},
            )
        elif self._email_port is not None:
            self._email_port.send_email(
                EmailSendRequest(
                    recipient_email=user.email,
                    recipient_name=user.full_name,
                    subject=subject,
                    html_body=html_body,
                    text_body=text_body,
                    idempotency_key=idempotency_key,
                )
            )
        session.commit()

    def confirm_password_reset(
        self,
        session: Session,
        *,
        raw_token: str,
        new_password: str,
        correlation_id: str | None = None,
    ) -> None:
        """Verify single-use reset token, update password, and revoke all active sessions."""
        if len(new_password) < 8:
            raise ValidationAppError("Password must be at least 8 characters long.")
        now = datetime.now(timezone.utc)
        token_digest = hash_refresh_token(raw_token)
        token_row = session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
        )
        if token_row is None or token_row.used_at is not None:
            raise AuthenticationError("Password reset token is invalid or has already been used.")
        if _ensure_utc(token_row.expires_at) <= now:
            raise AuthenticationError("Password reset token has expired.")

        claimed = session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.id == token_row.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        if getattr(claimed, "rowcount", 0) != 1:
            raise AuthenticationError("Password reset token has already been used.")

        user = session.get(User, token_row.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User account is invalid or inactive.")

        user.password_hash = hash_password(new_password)
        primary_org = self._first_active_org_id(session, user_id=user.id)
        if primary_org is not None:
            AuditService.record(
                session,
                organization_id=primary_org,
                actor_user_id=user.id,
                action="auth.password_reset_completed",
                target_type="user",
                target_id=str(user.id),
                correlation_id=correlation_id,
                metadata={"token_id": str(token_row.id)},
            )
        self.revoke_all_user_sessions(
            session,
            user=user,
            reason="password_reset",
            organization_id=primary_org,
            correlation_id=correlation_id,
        )

    def change_password(
        self,
        session: Session,
        *,
        user: User,
        current_password: str,
        new_password: str,
        organization_id: uuid.UUID | None = None,
        correlation_id: str | None = None,
    ) -> None:
        """Verify current password, set new password, and revoke active sessions."""
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Current password is incorrect.")
        if len(new_password) < 8:
            raise ValidationAppError("Password must be at least 8 characters long.")
        user.password_hash = hash_password(new_password)
        audit_org = organization_id or self._first_active_org_id(session, user_id=user.id)
        if audit_org is not None:
            AuditService.record(
                session,
                organization_id=audit_org,
                actor_user_id=user.id,
                action="auth.password_changed",
                target_type="user",
                target_id=str(user.id),
                correlation_id=correlation_id,
            )
        self.revoke_all_user_sessions(
            session,
            user=user,
            reason="password_changed",
            organization_id=audit_org,
            correlation_id=correlation_id,
        )

    def authenticate_user_from_token(self, session: Session, *, access_token: str) -> tuple[User, uuid.UUID | None]:
        """Validate JWT signature, expiry, active user status, and auth_epoch."""
        claims = decode_access_token(
            access_token,
            secret=self._settings.jwt_secret,
            algorithm=self._settings.jwt_algorithm,
        )
        user = session.get(User, claims.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User account is invalid or inactive.")
        if claims.auth_epoch != user.auth_epoch:
            raise AuthenticationError("Token has been revoked.")
        return user, claims.organization_id

    def resolve_actor_context(
        self,
        session: Session,
        *,
        user: User,
        organization_id: uuid.UUID | None,
        correlation_id: str = "",
    ) -> ActorContext:
        """Strictly validate explicit organization membership; deny on missing or inactive context."""
        if organization_id is None:
            raise AuthorizationError("Active organization context is required.")

        membership = session.scalar(
            select(OrganizationMembership)
            .options(
                selectinload(OrganizationMembership.role).selectinload(Role.permissions),
                selectinload(OrganizationMembership.organization),
            )
            .where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.organization_id == organization_id,
            )
        )
        if membership is None or membership.status != "active":
            raise AuthorizationError("You do not have active membership in this organization.")
        if membership.organization.status != "active":
            raise AuthorizationError("Organization is not active.")

        permissions = frozenset(p.permission for p in membership.role.permissions)
        return ActorContext(
            user_id=user.id,
            organization_id=organization_id,
            membership_id=membership.id,
            role_id=membership.role.id,
            role_name=membership.role.name,
            scope=membership.role.scope,
            permissions=permissions,
            is_super_admin=user.is_super_admin,
            correlation_id=correlation_id,
        )

    def switch_organization(
        self,
        session: Session,
        *,
        user: User,
        target_organization_id: uuid.UUID,
        correlation_id: str | None = None,
    ) -> tuple[str, int, ActorContext]:
        """Validate target org membership and issue a newly scoped access token."""
        actor = self.resolve_actor_context(
            session,
            user=user,
            organization_id=target_organization_id,
            correlation_id=correlation_id or "",
        )
        access_token = create_access_token(
            user_id=user.id,
            auth_epoch=user.auth_epoch,
            secret=self._settings.jwt_secret,
            algorithm=self._settings.jwt_algorithm,
            expire_minutes=self._settings.access_token_expire_minutes,
            organization_id=target_organization_id,
        )
        AuditService.record(
            session,
            organization_id=target_organization_id,
            actor_user_id=user.id,
            action="auth.organization_switched",
            target_type="organization",
            target_id=str(target_organization_id),
            correlation_id=correlation_id,
        )
        session.commit()
        return access_token, self._settings.access_token_expire_minutes * 60, actor

    def list_user_memberships(
        self, session: Session, *, user_id: uuid.UUID
    ) -> list[OrganizationMembership]:
        """List active organization memberships belonging strictly to the authenticated user."""
        stmt = (
            select(OrganizationMembership)
            .options(
                selectinload(OrganizationMembership.organization),
                selectinload(OrganizationMembership.role),
            )
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == "active",
            )
        )
        return list(session.scalars(stmt).all())

    def _resolve_login_organization(
        self,
        session: Session,
        *,
        user_id: uuid.UUID,
        requested_org_id: uuid.UUID | None,
    ) -> uuid.UUID | None:
        if requested_org_id is not None:
            membership = session.scalar(
                select(OrganizationMembership)
                .join(Organization, Organization.id == OrganizationMembership.organization_id)
                .where(
                    OrganizationMembership.user_id == user_id,
                    OrganizationMembership.organization_id == requested_org_id,
                    OrganizationMembership.status == "active",
                    Organization.status == "active",
                )
            )
            if membership is None:
                raise AuthorizationError("No active membership for the requested organization.")
            return requested_org_id

        memberships = list(
            session.scalars(
                select(OrganizationMembership.organization_id)
                .join(Organization, Organization.id == OrganizationMembership.organization_id)
                .where(
                    OrganizationMembership.user_id == user_id,
                    OrganizationMembership.status == "active",
                    Organization.status == "active",
                )
                .limit(2)
            ).all()
        )
        if len(memberships) == 1:
            return memberships[0]
        return None

    def _first_active_org_id(self, session: Session, *, user_id: uuid.UUID) -> uuid.UUID | None:
        return session.scalar(
            select(OrganizationMembership.organization_id)
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == "active",
            )
            .limit(1)
        )

    def _revoke_token_family(
        self, session: Session, *, family_id: uuid.UUID, now: datetime
    ) -> None:
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    def _issue_tokens(
        self,
        session: Session,
        *,
        user: User,
        organization_id: uuid.UUID | None,
        device_info: str | None = None,
    ) -> TokenBundle:
        bundle, _ = self._issue_tokens_with_record(
            session,
            user=user,
            organization_id=organization_id,
            family_id=uuid.uuid4(),
            device_info=device_info,
        )
        return bundle

    def _issue_tokens_with_record(
        self,
        session: Session,
        *,
        user: User,
        organization_id: uuid.UUID | None,
        family_id: uuid.UUID,
        device_info: str | None,
    ) -> tuple[TokenBundle, RefreshToken]:
        access_token = create_access_token(
            user_id=user.id,
            auth_epoch=user.auth_epoch,
            secret=self._settings.jwt_secret,
            algorithm=self._settings.jwt_algorithm,
            expire_minutes=self._settings.access_token_expire_minutes,
            organization_id=organization_id,
        )
        raw_refresh = generate_refresh_token()
        refresh_row = RefreshToken(
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_refresh_token(raw_refresh),
            device_info=device_info[:160] if device_info else None,
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=self._settings.refresh_token_expire_days),
        )
        session.add(refresh_row)
        session.flush()
        return (
            TokenBundle(
                access_token=access_token,
                refresh_token=raw_refresh,
                expires_in_seconds=self._settings.access_token_expire_minutes * 60,
                user=user,
                active_organization_id=organization_id,
            ),
            refresh_row,
        )
