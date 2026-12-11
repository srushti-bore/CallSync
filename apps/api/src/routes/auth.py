"""Custom FastAPI authentication and organization-context endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from apps.api.src.dependencies import (
    enforce_auth_rate_limit,
    get_auth_service,
    get_authenticated_principal,
    get_db,
)
from apps.api.src.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    MembershipSummary,
    MeResponse,
    PasswordResetAcceptedResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterOrganizationRequest,
    StatusMessageResponse,
    SwitchOrganizationRequest,
    SwitchOrganizationResponse,
    TokenResponse,
)
from backend.modules.identity_access.application.service import AuthService, TokenBundle
from backend.modules.identity_access.domain.models import User
from backend.platform.errors import AuthorizationError

router = APIRouter(prefix="/auth", tags=["authentication"])


def _to_token_response(bundle: TokenBundle) -> TokenResponse:
    return TokenResponse(
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        expires_in=bundle.expires_in_seconds,
        user_id=bundle.user.id,
        active_organization_id=bundle.active_organization_id,
    )


@router.post("/register-organization", response_model=TokenResponse, status_code=201)
def register_organization(
    payload: RegisterOrganizationRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Create a new isolated tenant organization and its initial owner account."""
    bundle = auth_service.register_organization_owner(
        session,
        organization_name=payload.organization_name,
        organization_slug=payload.organization_slug,
        industry_type=payload.industry_type,
        owner_full_name=payload.owner_full_name,
        owner_email=payload.owner_email,
        password=payload.password,
        device_info=payload.device_info,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return _to_token_response(bundle)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit("login")),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Authenticate an existing user via Argon2id and issue short-lived JWT + refresh token."""
    bundle = auth_service.login(
        session,
        email=payload.email,
        password=payload.password,
        organization_id=payload.organization_id,
        device_info=payload.device_info,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return _to_token_response(bundle)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    payload: RefreshRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Rotate refresh token and issue a fresh token pair."""
    bundle = auth_service.refresh_session(
        session,
        raw_refresh_token=payload.refresh_token,
        organization_id=payload.organization_id,
        device_info=payload.device_info,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return _to_token_response(bundle)


@router.post("/logout", status_code=204)
def logout(
    payload: LogoutRequest,
    request: Request,
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    """Revoke current session or all sessions immediately."""
    user, token_org_id = principal
    auth_service.logout(
        session,
        user=user,
        raw_refresh_token=payload.refresh_token,
        revoke_all_sessions=payload.revoke_all_sessions,
        organization_id=token_org_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.post("/switch-organization", response_model=SwitchOrganizationResponse)
def switch_organization(
    payload: SwitchOrganizationRequest,
    request: Request,
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> SwitchOrganizationResponse:
    """Validate membership in target organization and return an org-scoped access token."""
    user, _ = principal
    access_token, expires_in, actor = auth_service.switch_organization(
        session,
        user=user,
        target_organization_id=payload.organization_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return SwitchOrganizationResponse(
        access_token=access_token,
        expires_in=expires_in,
        active_organization_id=actor.organization_id,
        role=actor.role_name,
        scope=actor.scope,
        permissions=sorted(actor.permissions),
    )


@router.get("/me", response_model=MeResponse)
def get_me(
    request: Request,
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> MeResponse:
    """Return authenticated user profile, memberships, and active organization permissions."""
    user, token_org_id = principal
    memberships = auth_service.list_user_memberships(session, user_id=user.id)

    effective_org_id: uuid.UUID | None = None
    if x_organization_id is not None:
        try:
            effective_org_id = uuid.UUID(x_organization_id.strip())
        except ValueError as exc:
            raise AuthorizationError("Invalid organization identifier.") from exc
    elif token_org_id is not None:
        effective_org_id = token_org_id

    active_role: str | None = None
    active_scope: str | None = None
    permissions: list[str] = []
    if effective_org_id is not None:
        actor = auth_service.resolve_actor_context(
            session,
            user=user,
            organization_id=effective_org_id,
            correlation_id=getattr(request.state, "correlation_id", ""),
        )
        active_role = actor.role_name
        active_scope = actor.scope
        permissions = sorted(actor.permissions)

    return MeResponse(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        active_organization_id=effective_org_id,
        active_role=active_role,
        active_scope=active_scope,
        permissions=permissions,
        memberships=[
            MembershipSummary(
                organization_id=m.organization_id,
                organization_name=m.organization.name,
                organization_slug=m.organization.slug,
                role_name=m.role.name,
                scope=m.role.scope,
                status=m.status,
            )
            for m in memberships
        ],
    )


@router.post(
    "/password-reset/request",
    response_model=PasswordResetAcceptedResponse,
    status_code=202,
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit("password_reset_request")),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> PasswordResetAcceptedResponse:
    """Request password reset email with uniform 202 response (anti-enumeration)."""
    client_ip = request.client.host if request.client is not None else None
    auth_service.request_password_reset(
        session,
        email=payload.email,
        requested_ip=client_ip,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return PasswordResetAcceptedResponse(
        status="accepted",
        message="If an active account exists for that email address, a password reset link has been sent.",
    )


@router.post("/password-reset/confirm", response_model=StatusMessageResponse)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit("password_reset_confirm")),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> StatusMessageResponse:
    """Confirm single-use reset token, update password, and revoke all existing sessions."""
    auth_service.confirm_password_reset(
        session,
        raw_token=payload.token,
        new_password=payload.new_password,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return StatusMessageResponse(
        status="ok",
        message="Password has been reset and all existing sessions have been revoked.",
    )


@router.post("/change-password", response_model=StatusMessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> StatusMessageResponse:
    """Change authenticated user's password and revoke existing sessions."""
    user, token_org_id = principal
    auth_service.change_password(
        session,
        user=user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        organization_id=token_org_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return StatusMessageResponse(
        status="ok",
        message="Password changed successfully. Please sign in again.",
    )
