"""Idempotent, tenant-validated Celery tasks for recording AI processing, outbox recovery, and deletion."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from apps.worker.src.celery_app import celery_app
from backend.modules.ai_orchestration.adapters.gemini_adapter import GeminiAIAdapter
from backend.modules.ai_orchestration.application.service import AIOrchestrationService
from backend.modules.ai_orchestration.ports.ai_provider import AIProviderPort
from backend.modules.identity_access.domain.models import Organization
from backend.modules.recording.adapters.supabase_storage import SupabaseStorageAdapter
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.domain.lifecycle import RecordingLifecycleState
from backend.modules.recording.domain.models import DeletionRequest
from backend.modules.recording.ports.storage import StoragePort
from backend.modules.workflow_jobs.adapters.celery_dispatcher import (
    CeleryJobDispatcher,
    RedisPubSubEventPublisher,
)
from backend.modules.workflow_jobs.application.service import WorkflowJobService
from backend.modules.workflow_jobs.domain.models import AsyncJobRun
from backend.modules.workflow_jobs.ports.dispatcher import EventPublisherPort
from backend.platform.config import Settings, get_settings
from backend.platform.errors import (
    ConflictError,
    DependencyError,
    NotFoundError,
    RateLimitError,
    ValidationAppError,
)
from backend.platform.observability import get_logger
from backend.platform.observability.logging import correlation_id_var, organization_id_var
from backend.platform.persistence import TenantQueryGuard, create_db_engine, create_session_factory

logger = get_logger(__name__)


@dataclass
class WorkerRuntime:
    """Dependency bundle injectable in tests and initialized lazily in live workers."""

    settings: Settings
    session_factory: sessionmaker[Session]
    storage: StoragePort
    ai_provider: AIProviderPort
    event_publisher: EventPublisherPort


_RUNTIME: WorkerRuntime | None = None


def configure_worker_runtime(runtime: WorkerRuntime | None) -> None:
    """Override or reset the worker runtime dependencies (used in tests)."""
    global _RUNTIME
    _RUNTIME = runtime


def get_worker_runtime() -> WorkerRuntime:
    """Return active WorkerRuntime, building default production adapters on first use."""
    global _RUNTIME
    if _RUNTIME is not None:
        return _RUNTIME

    cfg = get_settings()
    engine = create_db_engine(cfg)
    _RUNTIME = WorkerRuntime(
        settings=cfg,
        session_factory=create_session_factory(engine),
        storage=SupabaseStorageAdapter(
            supabase_url=cfg.supabase_url,
            service_role_key=cfg.supabase_service_role_key,
            bucket_name=cfg.supabase_storage_bucket,
        ),
        ai_provider=GeminiAIAdapter(
            api_key=cfg.gemini_api_key,
            timeout_seconds=cfg.gemini_timeout_seconds,
            inline_audio_max_bytes=cfg.gemini_inline_audio_max_bytes,
        ),
        event_publisher=RedisPubSubEventPublisher(cfg.redis_url),
    )
    return _RUNTIME


def _build_services(
    runtime: WorkerRuntime,
) -> tuple[RecordingService, AIOrchestrationService, WorkflowJobService]:
    rec_service = RecordingService(runtime.settings, runtime.storage)
    ai_service = AIOrchestrationService(
        runtime.settings, runtime.ai_provider, runtime.storage, rec_service
    )
    job_service = WorkflowJobService(CeleryJobDispatcher(), runtime.event_publisher)
    return rec_service, ai_service, job_service


@celery_app.task(
    bind=True,
    name="callsync.process_recording_pipeline",
    acks_late=True,
)
def process_recording_pipeline_task(self, job_run_id: str, organization_id: str) -> dict[str, str]:
    """Validate and process a recording through Gemini STT & analysis idempotently."""
    runtime = get_worker_runtime()
    org_uuid = uuid.UUID(organization_id)
    job_uuid = uuid.UUID(job_run_id)

    tok_org = organization_id_var.set(str(org_uuid))
    tok_corr = correlation_id_var.set(f"job_{job_uuid.hex}")
    try:
        with runtime.session_factory() as session:
            org = session.get(Organization, org_uuid)
            if org is None or org.status != "active":
                return {"status": "aborted", "reason": "invalid_or_inactive_organization"}

            job = TenantQueryGuard.get_for_org_or_404(
                session, AsyncJobRun, org_uuid, job_uuid, resource_name="Async job"
            )
            if job.status == "completed":
                return {"status": "completed", "idempotent_skip": "true"}

            _, ai_service, job_service = _build_services(runtime)
            job = job_service.mark_running(session, organization_id=org_uuid, job_run_id=job_uuid)
            attempt_num = max(job.attempt_count, 1)

            try:
                insight = ai_service.process_recording(
                    session,
                    organization_id=org_uuid,
                    recording_id=job.target_id,
                    job_run_id=job.id,
                    attempt_number=attempt_num,
                    actor_user_id=job.requested_by_user_id,
                    correlation_id=f"job_{job_uuid.hex}",
                )
                job_service.mark_completed(session, organization_id=org_uuid, job_run_id=job_uuid)
                return {"status": "completed", "insight_id": str(insight.id)}
            except (DependencyError, RateLimitError) as exc:
                updated_job = job_service.mark_failure(
                    session,
                    organization_id=org_uuid,
                    job_run_id=job_uuid,
                    error_code=exc.code,
                    error_message=exc.message,
                    retryable=True,
                )
                if updated_job.status == "retry_scheduled":
                    countdown = min(2 ** updated_job.attempt_count * 5, 300)
                    raise self.retry(
                        exc=exc, countdown=countdown, max_retries=updated_job.max_attempts
                    )
                return {"status": updated_job.status, "error_code": exc.code}
            except (ValidationAppError, ConflictError, NotFoundError) as exc:
                updated_job = job_service.mark_failure(
                    session,
                    organization_id=org_uuid,
                    job_run_id=job_uuid,
                    error_code=exc.code,
                    error_message=exc.message,
                    retryable=False,
                )
                return {"status": updated_job.status, "error_code": exc.code}
    finally:
        correlation_id_var.reset(tok_corr)
        organization_id_var.reset(tok_org)


@celery_app.task(
    bind=True,
    name="callsync.execute_recording_deletion",
    acks_late=True,
)
def execute_recording_deletion_task(
    self, job_run_id: str, organization_id: str, deletion_request_id: str
) -> dict[str, str]:
    """Idempotently delete private storage audio and derived AI artifacts."""
    runtime = get_worker_runtime()
    org_uuid = uuid.UUID(organization_id)
    job_uuid = uuid.UUID(job_run_id)
    del_uuid = uuid.UUID(deletion_request_id)

    tok_org = organization_id_var.set(str(org_uuid))
    tok_corr = correlation_id_var.set(f"job_{job_uuid.hex}")
    try:
        with runtime.session_factory() as session:
            org = session.get(Organization, org_uuid)
            if org is None:
                return {"status": "aborted", "reason": "organization_not_found"}

            job = TenantQueryGuard.get_for_org_or_404(
                session, AsyncJobRun, org_uuid, job_uuid, resource_name="Async job"
            )
            if job.status == "completed":
                return {"status": "completed", "idempotent_skip": "true"}

            rec_service, _, job_service = _build_services(runtime)
            job = job_service.mark_running(session, organization_id=org_uuid, job_run_id=job_uuid)
            try:
                req = rec_service.execute_deletion(
                    session,
                    organization_id=org_uuid,
                    deletion_request_id=del_uuid,
                    actor_user_id=job.requested_by_user_id,
                    correlation_id=f"job_{job_uuid.hex}",
                )
                job_service.mark_completed(session, organization_id=org_uuid, job_run_id=job_uuid)
                return {"status": req.status, "deletion_request_id": str(req.id)}
            except DependencyError as exc:
                updated_job = job_service.mark_failure(
                    session,
                    organization_id=org_uuid,
                    job_run_id=job_uuid,
                    error_code=exc.code,
                    error_message=exc.message,
                    retryable=True,
                )
                if updated_job.status == "retry_scheduled":
                    countdown = min(2 ** updated_job.attempt_count * 5, 300)
                    raise self.retry(
                        exc=exc, countdown=countdown, max_retries=updated_job.max_attempts
                    )
                return {"status": updated_job.status, "error_code": exc.code}
            except (ValidationAppError, ConflictError, NotFoundError) as exc:
                del_req = TenantQueryGuard.get_for_org_or_none(
                    session, DeletionRequest, org_uuid, del_uuid
                )
                if del_req is not None:
                    try:
                        rec_service.transition_state(
                            session,
                            organization_id=org_uuid,
                            recording_id=del_req.recording_id,
                            to_state=RecordingLifecycleState.FAILED,
                            actor_user_id=job.requested_by_user_id,
                            failure_is_retryable=False,
                            failure_code="DELETION_FAILED",
                            failure_reason=exc.message,
                            correlation_id=f"job_{job_uuid.hex}",
                            commit=False,
                        )
                    except ConflictError:
                        pass
                updated_job = job_service.mark_failure(
                    session,
                    organization_id=org_uuid,
                    job_run_id=job_uuid,
                    error_code=exc.code,
                    error_message=exc.message,
                    retryable=False,
                )
                return {"status": updated_job.status, "error_code": exc.code}
    finally:
        correlation_id_var.reset(tok_corr)
        organization_id_var.reset(tok_org)


@celery_app.task(name="callsync.recover_unpublished_jobs")
def recover_unpublished_jobs_task() -> dict[str, int]:
    """Periodic outbox recovery dispatching queued jobs orphaned by transient broker outages."""
    runtime = get_worker_runtime()
    with runtime.session_factory() as session:
        _, _, job_service = _build_services(runtime)
        return job_service.recover_unpublished_jobs(session)


@celery_app.task(name="callsync.cleanup_abandoned_uploads")
def cleanup_abandoned_uploads_task() -> dict[str, int]:
    """Periodic cleanup of expired resumable upload sessions and temporary chunks."""
    runtime = get_worker_runtime()
    with runtime.session_factory() as session:
        rec_service, _, _ = _build_services(runtime)
        return {"cleaned_sessions": rec_service.cleanup_abandoned_uploads(session)}
