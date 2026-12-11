"""SQLAlchemy models for AI transcripts, evidence-linked insights, and usage accounting."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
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

from backend.platform.persistence.base import Base, JSONBType, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class AITranscript(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Immutable original machine transcript produced for a recording."""

    __tablename__ = "ai_transcripts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_ai_transcripts_org_id_id"),
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_ai_transcripts_org_rec",
            ondelete="CASCADE",
        ),
        Index("ix_ai_transcripts_org_rec", "organization_id", "recording_id"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    job_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    provider_name: Mapped[str] = mapped_column(String(40), nullable=False)
    model_id: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    language_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    speaker_attribution_reliable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    full_text: Mapped[str] = mapped_column(Text, nullable=False)
    segments_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, nullable=False, default=list)


class AIInsight(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Immutable original AI call-intelligence output separated from human corrections."""

    __tablename__ = "ai_insights"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_ai_insights_org_id_id"),
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_ai_insights_org_rec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "transcript_id"],
            ["ai_transcripts.organization_id", "ai_transcripts.id"],
            name="fk_ai_insights_org_transcript",
            ondelete="CASCADE",
        ),
        Index("ix_ai_insights_org_rec", "organization_id", "recording_id"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    transcript_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    job_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    provider_name: Mapped[str] = mapped_column(String(40), nullable=False)
    model_id: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    industry_context: Mapped[str] = mapped_column(String(80), nullable=False, default="universal")

    summary: Mapped[str] = mapped_column(Text, nullable=False)
    customer_intent: Mapped[str | None] = mapped_column(String(240), nullable=True)
    sentiment_signal: Mapped[str] = mapped_column(String(40), nullable=False, default="insufficient_evidence")
    sentiment_confidence: Mapped[str] = mapped_column(String(24), nullable=False, default="insufficient")

    extracted_fields_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    objections_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, nullable=False, default=list)
    commitments_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, nullable=False, default=list)
    recommended_next_steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, nullable=False, default=list)
    industry_evaluation_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    insufficient_evidence_flags_json: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    security_flags_json: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)

    claims: Mapped[list[AIClaimEvidence]] = relationship(
        back_populates="insight",
        cascade="all, delete-orphan",
    )


class AIClaimEvidence(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Links individual AI claims to classification, confidence, and transcript timestamps."""

    __tablename__ = "ai_claim_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_ai_claims_org_rec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "insight_id"],
            ["ai_insights.organization_id", "ai_insights.id"],
            name="fk_ai_claims_org_insight",
            ondelete="CASCADE",
        ),
        Index("ix_ai_claims_insight", "insight_id"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    insight_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[str] = mapped_column(String(24), nullable=False)
    transcript_start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transcript_end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transcript_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    insight: Mapped[AIInsight] = relationship(back_populates="claims")


class AIUsageLedger(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Idempotent tenant-scoped AI usage ledger (never fabricates missing token counts)."""

    __tablename__ = "ai_usage_ledger"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_ai_usage_org_idem"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_ai_usage_org_created", "organization_id", "created_at"),
        Index("ix_ai_usage_org_rec", "organization_id", "recording_id"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    job_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(40), nullable=False)
    model_id: Mapped[str] = mapped_column(String(120), nullable=False)
    processing_category: Mapped[str] = mapped_column(String(40), nullable=False)
    audio_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    redacted_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
