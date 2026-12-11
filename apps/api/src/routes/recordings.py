"""Recording upload, lifecycle status, private playback URL, retention, and job endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy.orm import Session

from apps.api.src.dependencies import (
    get_db,
    get_recording_service,
    get_workflow_job_service,
    require_perm,
)
from apps.api.src.schemas.recording import (
    AsyncJobRunResponse,
    ChunkUploadResponse,
    DeletionRequestBody,
    DeletionRequestResponse,
    InitiateUploadRequest,
    InitiateUploadResponse,
    LegalHoldRequest,
    MatchCandidateCreateRequest,
    MatchCandidateResponse,
    MatchCandidateReviewRequest,
    PlaybackUrlResponse,
    RecordingCompleteResponse,
    RecordingCrmLinkRequest,
    RecordingResponse,
    RetentionPolicyRequest,
    RetentionPolicyResponse,
)
from backend.modules.recording.application.service import RecordingService
from backend.modules.workflow_jobs.application.service import WorkflowJobService
from backend.platform.context import ActorContext
from backend.platform.errors import ValidationAppError

router = APIRouter(prefix="/recordings", tags=["recordings"])


def _to_rec_response(rec) -> RecordingResponse:
    return RecordingResponse(
        id=rec.id,
        organization_id=rec.organization_id,
        uploader_membership_id=rec.uploader_membership_id,
        original_filename=rec.original_filename,
        mime_type=rec.mime_type,
        file_size_bytes=rec.file_size_bytes,
        duration_ms=rec.duration_ms,
        sha256_checksum=rec.sha256_checksum,
        org_unit_id=rec.org_unit_id,
        account_id=rec.account_id,
        contact_id=rec.contact_id,
        lead_id=rec.lead_id,
        opportunity_id=rec.opportunity_id,
        source_type=rec.source_type,
        match_status=rec.match_status,
        legal_hold=rec.legal_hold,
        retention_expires_at=rec.retention_expires_at,
        deleted_at=rec.deleted_at,
        lifecycle_state=rec.lifecycle_state,
        upload_status=rec.upload_status,
        processing_status=rec.processing_status,
        ai_status=rec.ai_status,
        review_status=rec.review_status,
        retention_status=rec.retention_status,
        failure_is_retryable=rec.failure_is_retryable,
        failure_code=rec.failure_code,
        failure_reason=rec.failure_reason,
        created_at=rec.created_at,
    )


@router.post("/upload-sessions", response_model=InitiateUploadResponse, status_code=201)
def initiate_upload(
    payload: InitiateUploadRequest,
    actor: ActorContext = Depends(require_perm("recordings:upload")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> InitiateUploadResponse:
    rec, up_session = rec_service.initiate_upload(
        session,
        actor=actor,
        client_upload_id=payload.client_upload_id,
        filename=payload.filename,
        mime_type=payload.mime_type,
        file_size_bytes=payload.file_size_bytes,
        sha256_checksum=payload.sha256_checksum,
        duration_ms=payload.duration_ms,
        chunk_size_bytes=payload.chunk_size_bytes,
        source_type=payload.source_type,
        account_id=payload.account_id,
        contact_id=payload.contact_id,
        lead_id=payload.lead_id,
        opportunity_id=payload.opportunity_id,
    )
    return InitiateUploadResponse(
        recording_id=rec.id,
        session_id=up_session.id,
        total_chunks=up_session.total_chunks,
        chunk_size_bytes=up_session.chunk_size_bytes,
        lifecycle_state=rec.lifecycle_state,
        expires_at=up_session.expires_at,
    )


@router.put("/upload-sessions/{session_id}/chunks/{chunk_index}", response_model=ChunkUploadResponse)
async def upload_chunk(
    session_id: uuid.UUID,
    chunk_index: int,
    request: Request,
    x_chunk_sha256: str = Header(..., alias="X-Chunk-SHA256"),
    actor: ActorContext = Depends(require_perm("recordings:upload")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> ChunkUploadResponse:
    if len(x_chunk_sha256.strip()) != 64:
        raise ValidationAppError("X-Chunk-SHA256 must be a 64-character hex digest.")
    max_chunk = rec_service._settings.max_chunk_size_bytes
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            declared = int(content_length)
        except ValueError as exc:
            raise ValidationAppError("Invalid Content-Length header.") from exc
        if declared > max_chunk:
            raise ValidationAppError(
                f"Chunk size {declared} bytes exceeds maximum permitted chunk size of {max_chunk} bytes."
            )

    buf = bytearray()
    async for part in request.stream():
        if len(buf) + len(part) > max_chunk:
            raise ValidationAppError(
                f"Chunk payload exceeds maximum permitted chunk size of {max_chunk} bytes."
            )
        buf.extend(part)
    raw = bytes(buf)
    del buf

    chunk = rec_service.upload_chunk(
        session,
        actor=actor,
        session_id=session_id,
        chunk_index=chunk_index,
        chunk_bytes=raw,
        chunk_sha256=x_chunk_sha256,
    )
    return ChunkUploadResponse(
        chunk_index=chunk.chunk_index,
        chunk_size_bytes=chunk.chunk_size_bytes,
        chunk_sha256=chunk.chunk_sha256,
    )


@router.post("/upload-sessions/{session_id}/complete", response_model=RecordingCompleteResponse)
def complete_upload(
    session_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("recordings:upload")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
    job_service: WorkflowJobService = Depends(get_workflow_job_service),
) -> RecordingCompleteResponse:
    rec = rec_service.complete_upload(session, actor=actor, session_id=session_id)
    job = job_service.enqueue_recording_pipeline(
        session,
        organization_id=actor.organization_id,
        recording_id=rec.id,
        requested_by_user_id=actor.user_id,
        idempotency_key=f"rec_pipeline:{rec.id}:{rec.sha256_checksum}",
        correlation_id=actor.correlation_id,
    )
    return RecordingCompleteResponse(
        recording=_to_rec_response(rec),
        job_run_id=job.id,
        job_status=job.status,
    )


@router.get("", response_model=list[RecordingResponse])
def list_recordings(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("recordings:read")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> list[RecordingResponse]:
    return [
        _to_rec_response(r)
        for r in rec_service.list_recordings(session, actor=actor, limit=limit, offset=offset)
    ]


@router.get("/jobs", response_model=list[AsyncJobRunResponse])
def list_recording_jobs(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("recordings:read")),
    session: Session = Depends(get_db),
) -> list[AsyncJobRunResponse]:
    jobs = WorkflowJobService.list_for_actor(
        session,
        actor=actor,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [
        AsyncJobRunResponse(
            id=j.id,
            job_type=j.job_type,
            status=j.status,
            dispatch_status=j.dispatch_status,
            dispatch_attempts=j.dispatch_attempts,
            queue_name=j.queue_name,
            target_id=j.target_id,
            attempt_count=j.attempt_count,
            max_attempts=j.max_attempts,
            last_error_code=j.last_error_code,
            last_error_message=j.last_error_message,
            created_at=j.created_at,
        )
        for j in jobs
    ]


@router.get("/jobs/{job_run_id}", response_model=AsyncJobRunResponse)
def get_recording_job(
    job_run_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("recordings:read")),
    session: Session = Depends(get_db),
) -> AsyncJobRunResponse:
    j = WorkflowJobService.get_for_actor_or_404(session, actor=actor, job_run_id=job_run_id)
    return AsyncJobRunResponse(
        id=j.id,
        job_type=j.job_type,
        status=j.status,
        dispatch_status=j.dispatch_status,
        dispatch_attempts=j.dispatch_attempts,
        queue_name=j.queue_name,
        target_id=j.target_id,
        attempt_count=j.attempt_count,
        max_attempts=j.max_attempts,
        last_error_code=j.last_error_code,
        last_error_message=j.last_error_message,
        created_at=j.created_at,
    )


@router.post("/jobs/{job_run_id}/replay", response_model=AsyncJobRunResponse)
def replay_job(
    job_run_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("recordings:upload")),
    session: Session = Depends(get_db),
    job_service: WorkflowJobService = Depends(get_workflow_job_service),
) -> AsyncJobRunResponse:
    replayed = job_service.replay_dead_letter_or_failed(
        session,
        actor=actor,
        job_run_id=job_run_id,
    )
    return AsyncJobRunResponse(
        id=replayed.id,
        job_type=replayed.job_type,
        status=replayed.status,
        dispatch_status=replayed.dispatch_status,
        dispatch_attempts=replayed.dispatch_attempts,
        queue_name=replayed.queue_name,
        target_id=replayed.target_id,
        attempt_count=replayed.attempt_count,
        max_attempts=replayed.max_attempts,
        last_error_code=replayed.last_error_code,
        last_error_message=replayed.last_error_message,
        created_at=replayed.created_at,
    )


@router.put("/retention-policy", response_model=RetentionPolicyResponse)
def configure_retention_policy(
    payload: RetentionPolicyRequest,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> RetentionPolicyResponse:
    policy = rec_service.configure_retention_policy(
        session,
        actor=actor,
        retention_days=payload.retention_days,
        auto_delete_enabled=payload.auto_delete_enabled,
    )
    return RetentionPolicyResponse(
        organization_id=policy.organization_id,
        retention_days=policy.retention_days,
        auto_delete_enabled=policy.auto_delete_enabled,
    )


@router.get("/{recording_id}", response_model=RecordingResponse)
def get_recording(
    recording_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("recordings:read")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> RecordingResponse:
    return _to_rec_response(
        rec_service.get_recording_or_404(session, actor=actor, recording_id=recording_id)
    )


@router.get("/{recording_id}/playback-url", response_model=PlaybackUrlResponse)
def get_playback_url(
    recording_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("recordings:read")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> PlaybackUrlResponse:
    signed = rec_service.get_authorized_playback_url(
        session, actor=actor, recording_id=recording_id
    )
    return PlaybackUrlResponse(url=signed.url, expires_in_seconds=signed.expires_in_seconds)


@router.post("/{recording_id}/delete", response_model=DeletionRequestResponse, status_code=202)
def delete_recording(
    recording_id: uuid.UUID,
    payload: DeletionRequestBody,
    actor: ActorContext = Depends(require_perm("recordings:delete")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
    job_service: WorkflowJobService = Depends(get_workflow_job_service),
) -> DeletionRequestResponse:
    del_req = rec_service.request_deletion(
        session, actor=actor, recording_id=recording_id, reason=payload.reason
    )
    job_run_id: uuid.UUID | None = None
    if del_req.status == "queued":
        job = job_service.enqueue_recording_deletion(
            session,
            organization_id=actor.organization_id,
            deletion_request_id=del_req.id,
            recording_id=recording_id,
            requested_by_user_id=actor.user_id,
            idempotency_key=f"rec_delete:{del_req.id}",
            correlation_id=actor.correlation_id,
        )
        job_run_id = job.id
    return DeletionRequestResponse(
        id=del_req.id,
        recording_id=del_req.recording_id,
        status=del_req.status,
        job_run_id=job_run_id,
    )


def _to_candidate_response(c) -> MatchCandidateResponse:
    return MatchCandidateResponse(
        id=c.id,
        recording_id=c.recording_id,
        entity_type=c.entity_type,
        entity_id=c.entity_id,
        confidence_score=c.confidence_score,
        match_reason=c.match_reason,
        status=c.status,
        decided_by_user_id=c.decided_by_user_id,
        decided_at=c.decided_at,
        created_at=c.created_at,
    )


@router.put("/{recording_id}/legal-hold", response_model=RecordingResponse)
def set_recording_legal_hold(
    recording_id: uuid.UUID,
    payload: LegalHoldRequest,
    actor: ActorContext = Depends(require_perm("recordings:delete")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> RecordingResponse:
    rec = rec_service.set_legal_hold(
        session,
        actor=actor,
        recording_id=recording_id,
        legal_hold=payload.legal_hold,
        reason=payload.reason,
    )
    return _to_rec_response(rec)


@router.get("/{recording_id}/match-candidates", response_model=list[MatchCandidateResponse])
def list_match_candidates(
    recording_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("recordings:read")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> list[MatchCandidateResponse]:
    return [
        _to_candidate_response(c)
        for c in rec_service.list_match_candidates(
            session, actor=actor, recording_id=recording_id
        )
    ]


@router.post("/{recording_id}/match-candidates", response_model=MatchCandidateResponse, status_code=201)
def create_match_candidate(
    recording_id: uuid.UUID,
    payload: MatchCandidateCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> MatchCandidateResponse:
    cand = rec_service.create_match_candidate(
        session,
        actor=actor,
        recording_id=recording_id,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        match_reason=payload.match_reason,
        confidence_score=payload.confidence_score,
    )
    return _to_candidate_response(cand)


@router.post(
    "/{recording_id}/match-candidates/{candidate_id}/review",
    response_model=MatchCandidateResponse,
)
def review_match_candidate(
    recording_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: MatchCandidateReviewRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> MatchCandidateResponse:
    cand = rec_service.review_match_candidate(
        session,
        actor=actor,
        recording_id=recording_id,
        candidate_id=candidate_id,
        decision=payload.decision,
    )
    return _to_candidate_response(cand)


@router.patch("/{recording_id}/crm-link", response_model=RecordingResponse)
def relink_recording_crm(
    recording_id: uuid.UUID,
    payload: RecordingCrmLinkRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    rec_service: RecordingService = Depends(get_recording_service),
) -> RecordingResponse:
    rec = rec_service.relink_crm(
        session,
        actor=actor,
        recording_id=recording_id,
        account_id=payload.account_id,
        contact_id=payload.contact_id,
        lead_id=payload.lead_id,
        opportunity_id=payload.opportunity_id,
        reason=payload.reason,
    )
    return _to_rec_response(rec)
