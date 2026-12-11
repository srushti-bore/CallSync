"""SQLAlchemy models for recordings, chunked uploads, lifecycle history, and retention/deletion."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.modules.recording.domain.lifecycle import RecordingLifecycleState
from backend.platform.persistence.base import Base, JSONBType, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class Recording(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Governed call recording metadata, state machine, and private storage pointer."""

    __tablename__ = "recordings"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_recordings_org_id_id"),
        UniqueConstraint("organization_id", "client_upload_id", name="uq_recordings_org_client_upload"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "uploader_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_recordings_org_uploader",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_recordings_org_unit",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["crm_accounts.organization_id", "crm_accounts.id"],
            name="fk_recordings_org_account",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["crm_contacts.organization_id", "crm_contacts.id"],
            name="fk_recordings_org_contact",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "lead_id"],
            ["crm_leads.organization_id", "crm_leads.id"],
            name="fk_recordings_org_lead",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "opportunity_id"],
            ["crm_opportunities.organization_id", "crm_opportunities.id"],
            name="fk_recordings_org_opp",
            ondelete="SET NULL",
        ),
        Index("ix_recordings_org_sha256", "organization_id", "sha256_checksum"),
        Index("ix_recordings_org_state", "organization_id", "lifecycle_state"),
        Index("ix_recordings_org_uploader", "organization_id", "uploader_membership_id"),
    )

    uploader_membership_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    client_upload_id: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, default="manual_android_import")
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)

    storage_bucket: Mapped[str] = mapped_column(String(120), nullable=False)
    storage_object_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)

    lifecycle_state: Mapped[str] = mapped_column(
        String(40), nullable=False, default=RecordingLifecycleState.SELECTED_LOCALLY.value
    )
    upload_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    ai_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_started")
    retention_status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    match_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unlinked")

    failure_is_retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    failure_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    legal_hold: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    state_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    upload_sessions: Mapped[list[RecordingUploadSession]] = relationship(
        back_populates="recording",
        cascade="all, delete-orphan",
    )


class RecordingUploadSession(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Chunked/resumable upload session for a recording."""

    __tablename__ = "recording_upload_sessions"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_rec_upload_sessions_org_id_id"),
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_rec_upload_sessions_org_rec",
            ondelete="CASCADE",
        ),
        Index("ix_rec_upload_sessions_rec_status", "recording_id", "status"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    uploader_membership_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    total_chunks: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expected_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="initiated")
    status_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    recording: Mapped[Recording] = relationship(back_populates="upload_sessions")
    chunks: Mapped[list[RecordingUploadChunk]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="RecordingUploadChunk.chunk_index",
    )


class RecordingUploadChunk(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Individual verified chunk within a resumable upload session."""

    __tablename__ = "recording_upload_chunks"
    __table_args__ = (
        UniqueConstraint("session_id", "chunk_index", name="uq_rec_upload_chunks_session_idx"),
        ForeignKeyConstraint(
            ["organization_id", "session_id"],
            ["recording_upload_sessions.organization_id", "recording_upload_sessions.id"],
            name="fk_rec_upload_chunks_session",
            ondelete="CASCADE",
        ),
        Index("ix_rec_upload_chunks_session", "session_id", "chunk_index"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_chunk_key: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    session: Mapped[RecordingUploadSession] = relationship(back_populates="chunks")


class RecordingStateHistory(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Append-only state transition history for recording lifecycle traceability."""

    __tablename__ = "recording_state_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_rec_state_hist_org_rec",
            ondelete="CASCADE",
        ),
        Index("ix_rec_state_hist_rec", "recording_id", "created_at"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_state: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class RetentionPolicy(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Organization-configurable recording retention policy."""

    __tablename__ = "retention_policies"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_retention_policies_org"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    )

    retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    auto_delete_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class DeletionRequest(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Tracks recording and derived-data deletion lifecycle and completion status."""

    __tablename__ = "deletion_requests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_deletion_requests_org_rec",
            ondelete="CASCADE",
        ),
        Index("ix_deletion_requests_org_status", "organization_id", "status"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued")
    derived_cleanup_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RecordingMatchCandidate(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Proposed CRM entity match candidate for unmatched/ambiguous recordings pending human review."""

    __tablename__ = "recording_match_candidates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_rec_match_candidates_org_rec",
            ondelete="CASCADE",
        ),
        Index("ix_rec_match_candidates_org_rec", "organization_id", "recording_id"),
        Index("ix_rec_match_candidates_org_status", "organization_id", "status"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_reason: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
