"""Pydantic schemas for recordings, chunked uploads, jobs, retention, AI review, and analytics."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class InitiateUploadRequest(BaseModel):
    client_upload_id: str = Field(min_length=4, max_length=120)
    filename: str = Field(min_length=3, max_length=255)
    mime_type: str = Field(min_length=3, max_length=120)
    file_size_bytes: int = Field(ge=1)
    sha256_checksum: str = Field(min_length=64, max_length=64)
    duration_ms: int | None = Field(default=None, ge=1)
    chunk_size_bytes: int = Field(default=1_048_576, ge=1024)
    source_type: str = Field(default="manual_android_import", max_length=40)
    account_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None


class InitiateUploadResponse(BaseModel):
    recording_id: uuid.UUID
    session_id: uuid.UUID
    total_chunks: int
    chunk_size_bytes: int
    lifecycle_state: str
    expires_at: datetime


class ChunkUploadResponse(BaseModel):
    chunk_index: int
    chunk_size_bytes: int
    chunk_sha256: str


class RecordingResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    uploader_membership_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    duration_ms: int | None
    sha256_checksum: str
    org_unit_id: uuid.UUID | None = None
    account_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    source_type: str = "manual_android_import"
    match_status: str = "unlinked"
    legal_hold: bool = False
    retention_expires_at: datetime | None = None
    deleted_at: datetime | None = None
    lifecycle_state: str
    upload_status: str
    processing_status: str
    ai_status: str
    review_status: str
    retention_status: str
    failure_is_retryable: bool
    failure_code: str | None
    failure_reason: str | None
    created_at: datetime


class RecordingCompleteResponse(BaseModel):
    recording: RecordingResponse
    job_run_id: uuid.UUID
    job_status: str


class PlaybackUrlResponse(BaseModel):
    url: str
    expires_in_seconds: int


class RetentionPolicyRequest(BaseModel):
    retention_days: int = Field(ge=1, le=3650)
    auto_delete_enabled: bool = False


class RetentionPolicyResponse(BaseModel):
    organization_id: uuid.UUID
    retention_days: int
    auto_delete_enabled: bool


class DeletionRequestBody(BaseModel):
    reason: str = Field(min_length=3, max_length=240)


class DeletionRequestResponse(BaseModel):
    id: uuid.UUID
    recording_id: uuid.UUID
    status: str
    job_run_id: uuid.UUID | None = None


class AsyncJobRunResponse(BaseModel):
    id: uuid.UUID
    job_type: str
    status: str
    dispatch_status: str = "dispatched"
    dispatch_attempts: int = 0
    queue_name: str
    target_id: uuid.UUID
    attempt_count: int
    max_attempts: int
    last_error_code: str | None
    last_error_message: str | None
    created_at: datetime


class CorrectionRequest(BaseModel):
    target_category: str
    field_key: str | None = Field(default=None, max_length=80)
    corrected_value: Any
    reason: str = Field(min_length=2, max_length=240)
    evidence_reference: str | None = Field(default=None, max_length=240)


class CorrectionResponse(BaseModel):
    id: uuid.UUID
    target_category: str
    field_key: str | None
    original_value: Any
    corrected_value: Any
    reviewer_user_id: uuid.UUID
    reason: str
    evidence_reference: str | None
    created_at: datetime


class CompleteReviewRequest(BaseModel):
    review_status: str
    reviewer_notes: str | None = Field(default=None, max_length=1000)


class ReviewRecordResponse(BaseModel):
    id: uuid.UUID
    recording_id: uuid.UUID
    insight_id: uuid.UUID
    review_status: str
    reviewed_by_user_id: uuid.UUID | None
    reviewer_notes: str | None
    reviewed_at: datetime | None


class AcceptSuggestedTaskRequest(BaseModel):
    title_override: str | None = Field(default=None, max_length=200)
    due_at: datetime | None = None


class AIUsageLedgerResponse(BaseModel):
    id: uuid.UUID
    recording_id: uuid.UUID
    attempt_number: int = 1
    provider_name: str
    model_id: str
    processing_category: str
    audio_duration_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    status: str
    error_code: str | None
    created_at: datetime


class LegalHoldRequest(BaseModel):
    legal_hold: bool
    reason: str = Field(min_length=3, max_length=240)


class MatchCandidateCreateRequest(BaseModel):
    entity_type: str = Field(pattern="^(account|contact|lead|opportunity)$")
    entity_id: uuid.UUID
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    match_reason: str = Field(min_length=2, max_length=240)


class MatchCandidateReviewRequest(BaseModel):
    decision: str = Field(pattern="^(select|reject)$")


class MatchCandidateResponse(BaseModel):
    id: uuid.UUID
    recording_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    confidence_score: float | None
    match_reason: str
    status: str
    decided_by_user_id: uuid.UUID | None
    decided_at: datetime | None
    created_at: datetime


class RecordingCrmLinkRequest(BaseModel):
    account_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    reason: str = Field(default="Manual CRM re-link", min_length=2, max_length=240)
