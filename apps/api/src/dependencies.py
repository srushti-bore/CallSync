"""FastAPI dependency wiring for DB sessions, authentication, tenant scope, and RBAC."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Generator

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.modules.analytics.application.service import AnalyticsService
from backend.modules.crm.application.service import CRMService
from backend.modules.identity_access.application.service import AuthService
from backend.modules.identity_access.domain.models import User
from backend.modules.notifications.adapters.brevo import BrevoEmailAdapter
from backend.modules.notifications.application.service import NotificationService
from backend.modules.notifications.ports.email import EmailPort
from backend.modules.organization.application.service import OrganizationService
from backend.modules.platform_operations.application.service import PlatformOperationsService
from backend.modules.recording.adapters.supabase_storage import SupabaseStorageAdapter
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.ports.storage import StoragePort
from backend.modules.review.application.service import ReviewService
from backend.modules.workflow_jobs.adapters.celery_dispatcher import (
    CeleryJobDispatcher,
    RedisPubSubEventPublisher,
)
from backend.modules.workflow_jobs.application.service import WorkflowJobService
from backend.modules.workflow_jobs.ports.dispatcher import EventPublisherPort, JobDispatcherPort
from backend.platform.authorization import require_permission
from backend.platform.config import Settings
from backend.platform.context import ActorContext
from backend.platform.errors import AuthenticationError, AuthorizationError
from backend.platform.observability.logging import actor_user_id_var, organization_id_var
from backend.platform.persistence import get_db_session
from backend.platform.security import SlidingWindowRateLimiter

_BEARER = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    """Return app-bound Settings instance."""
    return request.app.state.settings


def get_db(request: Request) -> Generator[Session, None, None]:
    """Provide a transactional database session per request."""
    yield from get_db_session(request.app.state.session_factory)


def get_email_port(settings: Settings = Depends(get_app_settings)) -> EmailPort:
    """Provide the configured Brevo email adapter."""
    return BrevoEmailAdapter(
        api_key=settings.brevo_api_key,
        sender_email=settings.brevo_sender_email,
        sender_name=settings.brevo_sender_name,
        base_url=settings.brevo_base_url,
    )


def get_notification_service(
    email_port: EmailPort = Depends(get_email_port),
) -> NotificationService:
    """Instantiate NotificationService with the configured EmailPort."""
    return NotificationService(email_port)


def get_auth_service(
    settings: Settings = Depends(get_app_settings),
    notification_service: NotificationService = Depends(get_notification_service),
    email_port: EmailPort = Depends(get_email_port),
) -> AuthService:
    """Instantiate AuthService using app Settings and notification port."""
    return AuthService(
        settings,
        notification_service=notification_service,
        email_port=email_port,
    )


def get_rate_limiter(request: Request) -> SlidingWindowRateLimiter:
    """Return app-scoped rate limiter."""
    limiter = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        settings = get_app_settings(request)
        limiter = SlidingWindowRateLimiter(
            max_attempts=settings.auth_rate_limit_max_attempts,
            window_seconds=settings.auth_rate_limit_window_seconds,
        )
        request.app.state.rate_limiter = limiter
    return limiter


def enforce_auth_rate_limit(bucket: str) -> Callable[[Request, SlidingWindowRateLimiter], None]:
    """Dependency factory enforcing per-IP sliding-window rate limits on auth endpoints."""

    def _dependency(
        request: Request,
        limiter: SlidingWindowRateLimiter = Depends(get_rate_limiter),
    ) -> None:
        client_host = request.client.host if request.client is not None else "unknown"
        limiter.check(f"{bucket}:{client_host}")

    return _dependency


def get_organization_service(
    settings: Settings = Depends(get_app_settings),
    auth_service: AuthService = Depends(get_auth_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> OrganizationService:
    """Instantiate OrganizationService."""
    return OrganizationService(settings, auth_service, notification_service)


def get_crm_service() -> CRMService:
    """Instantiate CRMService."""
    return CRMService()


def get_storage_port(settings: Settings = Depends(get_app_settings)) -> StoragePort:
    """Provide the configured private Supabase Storage adapter."""
    return SupabaseStorageAdapter(
        supabase_url=settings.supabase_url,
        service_role_key=settings.supabase_service_role_key,
        bucket_name=settings.supabase_storage_bucket,
    )


def get_recording_service(
    settings: Settings = Depends(get_app_settings),
    storage: StoragePort = Depends(get_storage_port),
) -> RecordingService:
    """Instantiate RecordingService."""
    return RecordingService(settings, storage)


def get_job_dispatcher() -> JobDispatcherPort:
    """Provide the Celery job dispatcher."""
    return CeleryJobDispatcher()


def get_event_publisher(settings: Settings = Depends(get_app_settings)) -> EventPublisherPort:
    """Provide the tenant-scoped SSE event publisher."""
    return RedisPubSubEventPublisher(settings.redis_url)


def get_workflow_job_service(
    dispatcher: JobDispatcherPort = Depends(get_job_dispatcher),
    event_publisher: EventPublisherPort = Depends(get_event_publisher),
) -> WorkflowJobService:
    """Instantiate WorkflowJobService."""
    return WorkflowJobService(dispatcher, event_publisher)


def get_review_service(
    recording_service: RecordingService = Depends(get_recording_service),
) -> ReviewService:
    """Instantiate ReviewService."""
    return ReviewService(recording_service)


def get_analytics_service() -> AnalyticsService:
    """Instantiate AnalyticsService."""
    return AnalyticsService()


def get_platform_operations_service() -> PlatformOperationsService:
    """Instantiate PlatformOperationsService."""
    return PlatformOperationsService()


def get_authenticated_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> tuple[User, uuid.UUID | None]:
    """Authenticate Bearer JWT and bind actor_user_id for structured logging."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication credentials were not provided.")
    user, token_org_id = auth_service.authenticate_user_from_token(
        session, access_token=credentials.credentials
    )
    actor_user_id_var.set(str(user.id))
    return user, token_org_id


def get_actor_context(
    request: Request,
    principal: tuple[User, uuid.UUID | None] = Depends(get_authenticated_principal),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-ID"),
    session: Session = Depends(get_db),
    auth_service: AuthService = Depends(get_auth_service),
) -> ActorContext:
    """Resolve and validate explicit organization membership; never trust unverified headers."""
    user, token_org_id = principal
    effective_org_id: uuid.UUID | None = None
    if x_organization_id is not None:
        try:
            effective_org_id = uuid.UUID(x_organization_id.strip())
        except ValueError as exc:
            raise AuthorizationError("Invalid organization identifier.") from exc
    elif token_org_id is not None:
        effective_org_id = token_org_id

    correlation_id = getattr(request.state, "correlation_id", "")
    actor = auth_service.resolve_actor_context(
        session,
        user=user,
        organization_id=effective_org_id,
        correlation_id=correlation_id,
    )
    organization_id_var.set(str(actor.organization_id))
    return actor


def require_perm(permission: str) -> Callable[[ActorContext], ActorContext]:
    """Return a FastAPI dependency enforcing an explicit RBAC permission."""

    def _dependency(actor: ActorContext = Depends(get_actor_context)) -> ActorContext:
        require_permission(actor, permission)
        return actor

    return _dependency
