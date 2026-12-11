"""Workflow job orchestration, idempotency, bounded retry state, and dead-letter handling."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.application.service import AuditService
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.domain.models import DeletionRequest, Recording
from backend.modules.workflow_jobs.domain.models import AsyncJobRun
from backend.modules.workflow_jobs.ports.dispatcher import EventPublisherPort, JobDispatcherPort
from backend.platform.context import ActorContext
from backend.platform.errors import AuthorizationError, ConflictError, NotFoundError
from backend.platform.persistence import TenantQueryGuard
from backend.platform.persistence.base import utcnow


class WorkflowJobService:
    """Tracks durable background jobs with idempotency and dead-letter visibility."""

    def __init__(
        self,
        dispatcher: JobDispatcherPort,
        event_publisher: EventPublisherPort | None = None,
    ) -> None:
        self._dispatcher = dispatcher
        self._events = event_publisher

    @staticmethod
    def _get_by_idempotency_key(
        session: Session, organization_id: uuid.UUID, idempotency_key: str
    ) -> AsyncJobRun | None:
        return session.scalar(
            select(AsyncJobRun).where(
                AsyncJobRun.organization_id == organization_id,
                AsyncJobRun.idempotency_key == idempotency_key,
            )
        )

    def _get_or_create_outbox_job(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        job_type: str,
        idempotency_key: str,
        queue_name: str,
        target_type: str,
        target_id: uuid.UUID,
        requested_by_user_id: uuid.UUID | None,
        audit_action: str,
        audit_metadata: dict[str, Any],
        max_attempts: int,
        correlation_id: str | None,
    ) -> AsyncJobRun:
        """Fetch or atomically persist an outbox job safely under concurrent requests."""
        existing = self._get_by_idempotency_key(session, organization_id, idempotency_key)
        if existing is not None:
            return existing

        try:
            with session.begin_nested():
                job = AsyncJobRun(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    job_type=job_type,
                    idempotency_key=idempotency_key,
                    queue_name=queue_name,
                    target_type=target_type,
                    target_id=target_id,
                    requested_by_user_id=requested_by_user_id,
                    status="queued",
                    dispatch_status="pending",
                    dispatch_attempts=0,
                    max_attempts=max_attempts,
                )
                session.add(job)
                AuditService.record(
                    session,
                    organization_id=organization_id,
                    actor_user_id=requested_by_user_id,
                    action=audit_action,
                    target_type="async_job_run",
                    target_id=str(job.id),
                    correlation_id=correlation_id,
                    metadata=audit_metadata,
                )
                session.flush()
            session.commit()
            return job
        except IntegrityError:
            # First re-query inside current txn (PostgreSQL READ COMMITTED after savepoint rollback);
            # if unseen (SQLite stale read snapshot), clear read txn and re-query before re-raising.
            existing = self._get_by_idempotency_key(session, organization_id, idempotency_key)
            if existing is not None:
                return existing
            session.rollback()
            existing = self._get_by_idempotency_key(session, organization_id, idempotency_key)
            if existing is not None:
                return existing
            raise

    def _enqueue_and_dispatch(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        job_type: str,
        idempotency_key: str,
        queue_name: str,
        target_type: str,
        target_id: uuid.UUID,
        requested_by_user_id: uuid.UUID | None,
        audit_action: str,
        audit_metadata: dict[str, Any],
        max_attempts: int,
        correlation_id: str | None,
        event_type: str | None,
        recording_id: uuid.UUID,
    ) -> AsyncJobRun:
        job = self._get_or_create_outbox_job(
            session,
            organization_id=organization_id,
            job_type=job_type,
            idempotency_key=idempotency_key,
            queue_name=queue_name,
            target_type=target_type,
            target_id=target_id,
            requested_by_user_id=requested_by_user_id,
            audit_action=audit_action,
            audit_metadata=audit_metadata,
            max_attempts=max_attempts,
            correlation_id=correlation_id,
        )
        if job.status == "queued" and (
            job.celery_task_id is None or job.dispatch_status != "dispatched"
        ):
            return self._dispatch_outbox_job(
                session, job, event_type=event_type, recording_id=recording_id
            )
        return job

    def enqueue_recording_pipeline(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        recording_id: uuid.UUID,
        requested_by_user_id: uuid.UUID | None,
        idempotency_key: str,
        max_attempts: int = 5,
        correlation_id: str | None = None,
    ) -> AsyncJobRun:
        return self._enqueue_and_dispatch(
            session,
            organization_id=organization_id,
            job_type="recording_ai_pipeline",
            idempotency_key=idempotency_key,
            queue_name="ai_processing",
            target_type="recording",
            target_id=recording_id,
            requested_by_user_id=requested_by_user_id,
            audit_action="workflow_job.queued",
            audit_metadata={"job_type": "recording_ai_pipeline", "recording_id": str(recording_id)},
            max_attempts=max_attempts,
            correlation_id=correlation_id,
            event_type="recording.job_queued",
            recording_id=recording_id,
        )

    def _dispatch_outbox_job(
        self,
        session: Session,
        job: AsyncJobRun,
        *,
        event_type: str | None = None,
        recording_id: uuid.UUID | None = None,
        allow_stale_before: datetime | None = None,
    ) -> AsyncJobRun:
        """Atomically claim and dispatch a queued outbox job without duplicate broker publishes."""
        now = utcnow()
        eligible_states = [
            AsyncJobRun.dispatch_status.in_(["pending", "dispatch_failed"]),
        ]
        if allow_stale_before is not None:
            eligible_states.append(
                (AsyncJobRun.dispatch_status == "dispatching")
                & (AsyncJobRun.updated_at <= allow_stale_before)
            )

        claim = session.execute(
            update(AsyncJobRun)
            .where(
                AsyncJobRun.id == job.id,
                AsyncJobRun.organization_id == job.organization_id,
                AsyncJobRun.status == "queued",
                AsyncJobRun.celery_task_id.is_(None),
                or_(*eligible_states),
            )
            .values(
                dispatch_status="dispatching",
                dispatch_attempts=AsyncJobRun.dispatch_attempts + 1,
                updated_at=now,
            )
            .execution_options(synchronize_session=False)
        )
        session.commit()

        if claim.rowcount != 1:
            # Another caller holds the dispatching claim (or already completed dispatch); wait briefly.
            for _ in range(100):
                session.expire_all()
                current = TenantQueryGuard.get_for_org_or_404(
                    session, AsyncJobRun, job.organization_id, job.id, resource_name="Async job"
                )
                if current.dispatch_status != "dispatching" or current.status != "queued":
                    return current
                time.sleep(0.05)
            session.expire_all()
            return TenantQueryGuard.get_for_org_or_404(
                session, AsyncJobRun, job.organization_id, job.id, resource_name="Async job"
            )

        try:
            if job.job_type == "recording_ai_pipeline":
                task_id = self._dispatcher.dispatch_recording_pipeline(
                    job_run_id=job.id,
                    organization_id=job.organization_id,
                )
            elif job.job_type == "recording_deletion":
                task_id = self._dispatcher.dispatch_recording_deletion(
                    job_run_id=job.id,
                    organization_id=job.organization_id,
                    deletion_request_id=job.target_id,
                )
            else:
                raise ConflictError(f"Unsupported async job type: {job.job_type}")
        except Exception as exc:
            session.execute(
                update(AsyncJobRun)
                .where(AsyncJobRun.id == job.id, AsyncJobRun.organization_id == job.organization_id)
                .values(
                    dispatch_status="dispatch_failed",
                    last_dispatch_error=str(exc)[:500],
                    updated_at=utcnow(),
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            session.refresh(job)
            return job

        dispatched_at = utcnow()
        session.execute(
            update(AsyncJobRun)
            .where(AsyncJobRun.id == job.id, AsyncJobRun.organization_id == job.organization_id)
            .values(
                celery_task_id=task_id,
                dispatch_status="dispatched",
                dispatched_at=dispatched_at,
                last_dispatch_error=None,
                updated_at=dispatched_at,
            )
            .execution_options(synchronize_session=False)
        )
        session.commit()
        session.refresh(job)
        if event_type is not None:
            resolved_rec = recording_id or self._resolve_job_recording_id(session, job) or job.target_id
            self._publish(
                job.organization_id,
                event_type,
                {"job_run_id": str(job.id), "recording_id": str(resolved_rec)},
            )
        return job

    def recover_unpublished_jobs(
        self,
        session: Session,
        *,
        limit: int = 100,
        stale_dispatch_seconds: int = 60,
    ) -> dict[str, int]:
        """Re-dispatch persisted queued jobs whose initial broker publication failed or went stale."""
        stale_cutoff = utcnow() - timedelta(seconds=stale_dispatch_seconds)
        candidates = list(
            session.scalars(
                select(AsyncJobRun)
                .where(
                    AsyncJobRun.status == "queued",
                    AsyncJobRun.celery_task_id.is_(None),
                    or_(
                        AsyncJobRun.dispatch_status.in_(["pending", "dispatch_failed"]),
                        (AsyncJobRun.dispatch_status == "dispatching")
                        & (AsyncJobRun.updated_at <= stale_cutoff),
                    ),
                )
                .order_by(AsyncJobRun.created_at.asc())
                .limit(limit)
            ).all()
        )
        dispatched = 0
        failed = 0
        for job in candidates:
            evt = "recording.job_queued" if job.job_type == "recording_ai_pipeline" else None
            updated = self._dispatch_outbox_job(
                session, job, event_type=evt, allow_stale_before=stale_cutoff
            )
            if updated.dispatch_status == "dispatched" or updated.status == "completed":
                dispatched += 1
            else:
                failed += 1
        return {"scanned": len(candidates), "dispatched": dispatched, "failed": failed}

    @staticmethod
    def _resolve_job_recording_id(session: Session, job: AsyncJobRun) -> uuid.UUID | None:
        if job.target_type == "recording":
            return job.target_id
        if job.target_type == "deletion_request":
            req = TenantQueryGuard.get_for_org_or_none(
                session, DeletionRequest, job.organization_id, job.target_id
            )
            return req.recording_id if req is not None else None
        return None

    @staticmethod
    def list_for_actor(
        session: Session,
        *,
        actor: ActorContext,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AsyncJobRun]:
        """List async jobs strictly scoped to the actor's tenant and recording visibility."""
        stmt = TenantQueryGuard.select_for_org(AsyncJobRun, actor.organization_id)
        if status:
            stmt = stmt.where(AsyncJobRun.status == status)

        if actor.scope != "organization":
            rec_cond = RecordingService.scope_filter_condition(session, actor)
            visible_rec_ids = select(Recording.id).where(
                Recording.organization_id == actor.organization_id, rec_cond
            )
            visible_del_ids = (
                select(DeletionRequest.id)
                .join(
                    Recording,
                    (DeletionRequest.organization_id == Recording.organization_id)
                    & (DeletionRequest.recording_id == Recording.id),
                )
                .where(DeletionRequest.organization_id == actor.organization_id, rec_cond)
            )
            from sqlalchemy import or_

            stmt = stmt.where(
                or_(
                    (AsyncJobRun.target_type == "recording")
                    & (AsyncJobRun.target_id.in_(visible_rec_ids)),
                    (AsyncJobRun.target_type == "deletion_request")
                    & (AsyncJobRun.target_id.in_(visible_del_ids)),
                )
            )

        return list(
            session.scalars(
                stmt.order_by(AsyncJobRun.created_at.desc()).offset(offset).limit(min(limit, 100))
            ).all()
        )

    @staticmethod
    def get_for_actor_or_404(
        session: Session, *, actor: ActorContext, job_run_id: uuid.UUID
    ) -> AsyncJobRun:
        """Fetch an async job enforcing both tenant isolation and actor recording scope."""
        job = TenantQueryGuard.get_for_org_or_404(
            session, AsyncJobRun, actor.organization_id, job_run_id, resource_name="Async job"
        )
        if actor.scope != "organization":
            rec_id = WorkflowJobService._resolve_job_recording_id(session, job)
            if rec_id is None or not RecordingService.is_recording_visible_to_actor(
                session, actor=actor, recording_id=rec_id, include_deleted=True
            ):
                raise AuthorizationError("Async job is outside your authorized scope.")
        return job

    def enqueue_recording_deletion(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        deletion_request_id: uuid.UUID,
        recording_id: uuid.UUID,
        requested_by_user_id: uuid.UUID | None,
        idempotency_key: str,
        max_attempts: int = 5,
        correlation_id: str | None = None,
    ) -> AsyncJobRun:
        return self._enqueue_and_dispatch(
            session,
            organization_id=organization_id,
            job_type="recording_deletion",
            idempotency_key=idempotency_key,
            queue_name="retention_deletion",
            target_type="deletion_request",
            target_id=deletion_request_id,
            requested_by_user_id=requested_by_user_id,
            audit_action="workflow_job.deletion_queued",
            audit_metadata={"recording_id": str(recording_id)},
            max_attempts=max_attempts,
            correlation_id=correlation_id,
            event_type=None,
            recording_id=recording_id,
        )

    @staticmethod
    def list_for_organization(
        session: Session,
        *,
        organization_id: uuid.UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AsyncJobRun]:
        stmt = TenantQueryGuard.select_for_org(AsyncJobRun, organization_id)
        if status:
            stmt = stmt.where(AsyncJobRun.status == status)
        return list(
            session.scalars(
                stmt.order_by(AsyncJobRun.created_at.desc()).offset(offset).limit(min(limit, 100))
            ).all()
        )

    @staticmethod
    def mark_running(
        session: Session, *, organization_id: uuid.UUID, job_run_id: uuid.UUID
    ) -> AsyncJobRun:
        job = TenantQueryGuard.get_for_org_or_404(
            session, AsyncJobRun, organization_id, job_run_id, resource_name="Async job"
        )
        job.status = "running"
        job.attempt_count += 1
        if job.started_at is None:
            job.started_at = datetime.now(timezone.utc)
        session.commit()
        return job

    def mark_completed(
        self, session: Session, *, organization_id: uuid.UUID, job_run_id: uuid.UUID
    ) -> AsyncJobRun:
        job = TenantQueryGuard.get_for_org_or_404(
            session, AsyncJobRun, organization_id, job_run_id, resource_name="Async job"
        )
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        job.last_error_code = None
        job.last_error_message = None
        session.commit()
        rec_id = self._resolve_job_recording_id(session, job)
        self._publish(
            organization_id,
            "recording.job_completed",
            {
                "job_run_id": str(job.id),
                "recording_id": str(rec_id or job.target_id),
                "target_id": str(job.target_id),
            },
        )
        return job

    def mark_failure(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        job_run_id: uuid.UUID,
        error_code: str,
        error_message: str,
        retryable: bool,
    ) -> AsyncJobRun:
        job = TenantQueryGuard.get_for_org_or_404(
            session, AsyncJobRun, organization_id, job_run_id, resource_name="Async job"
        )
        job.last_error_code = error_code[:80]
        job.last_error_message = error_message[:500]
        if retryable and job.attempt_count < job.max_attempts:
            job.status = "retry_scheduled"
        elif retryable:
            job.status = "dead_lettered"
            job.completed_at = datetime.now(timezone.utc)
        else:
            job.status = "failed"
            job.completed_at = datetime.now(timezone.utc)
        session.commit()
        rec_id = self._resolve_job_recording_id(session, job)
        self._publish(
            organization_id,
            "recording.job_failed",
            {
                "job_run_id": str(job.id),
                "recording_id": str(rec_id or job.target_id),
                "target_id": str(job.target_id),
                "status": job.status,
                "error_code": job.last_error_code or "",
            },
        )
        return job

    def replay_dead_letter_or_failed(
        self,
        session: Session,
        *,
        actor: ActorContext,
        job_run_id: uuid.UUID,
    ) -> AsyncJobRun:
        job = self.get_for_actor_or_404(session, actor=actor, job_run_id=job_run_id)
        if job.status not in {"failed", "dead_lettered"}:
            raise ConflictError(f"Only failed or dead-lettered jobs can be replayed (got '{job.status}').")
        if job.job_type != "recording_ai_pipeline":
            raise ConflictError("Deletion failures cannot be replayed as AI processing jobs.")

        rec = TenantQueryGuard.get_for_org_or_404(
            session, Recording, actor.organization_id, job.target_id, resource_name="Recording"
        )
        if rec.retention_status in {"deletion_pending", "deleted"} or rec.failure_code == "DELETION_FAILED":
            raise ConflictError("Deletion failures cannot be replayed as AI processing jobs.")

        replay_key = f"replay:{job.target_id}:{uuid.uuid4().hex}"
        return self.enqueue_recording_pipeline(
            session,
            organization_id=actor.organization_id,
            recording_id=job.target_id,
            requested_by_user_id=actor.user_id,
            idempotency_key=replay_key,
            max_attempts=job.max_attempts,
            correlation_id=actor.correlation_id,
        )

    def _publish(
        self, organization_id: uuid.UUID, event_type: str, payload: dict[str, str]
    ) -> None:
        if self._events is not None:
            self._events.publish_org_event(
                organization_id=organization_id,
                event_type=event_type,
                payload=payload,
            )
