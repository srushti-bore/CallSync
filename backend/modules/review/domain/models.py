"""SQLAlchemy models separating human corrections and review decisions from original AI outputs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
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
from sqlalchemy.orm import Mapped, mapped_column

from backend.platform.persistence.base import Base, JSONBType, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class AIReviewRecord(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Tracks human verification status separately from AI processing completion."""

    __tablename__ = "ai_review_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "insight_id", name="uq_ai_review_org_insight"),
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_ai_review_org_rec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "insight_id"],
            ["ai_insights.organization_id", "ai_insights.id"],
            name="fk_ai_review_org_insight",
            ondelete="CASCADE",
        ),
        Index("ix_ai_review_org_status", "organization_id", "review_status"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    insight_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    review_status: Mapped[str] = mapped_column(String(48), nullable=False, default="pending_review")
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AICorrection(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Append-only human correction record preserving original AI value and reviewer provenance."""

    __tablename__ = "ai_corrections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_ai_corrections_org_rec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "insight_id"],
            ["ai_insights.organization_id", "ai_insights.id"],
            name="fk_ai_corrections_org_insight",
            ondelete="CASCADE",
        ),
        Index("ix_ai_corrections_org_rec", "organization_id", "recording_id", "created_at"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    insight_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    target_category: Mapped[str] = mapped_column(String(48), nullable=False)
    field_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    original_value_json: Mapped[Any] = mapped_column(JSONBType, nullable=True)
    corrected_value_json: Mapped[Any] = mapped_column(JSONBType, nullable=False)
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reviewer_membership_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    evidence_reference: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class AISuggestionAcceptance(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Idempotency record tracking human approval of an AI-suggested CRM task."""

    __tablename__ = "ai_suggestion_acceptances"
    __table_args__ = (
        UniqueConstraint("insight_id", "suggestion_index", name="uq_ai_suggest_accept_idx"),
        ForeignKeyConstraint(
            ["organization_id", "insight_id"],
            ["ai_insights.organization_id", "ai_insights.id"],
            name="fk_ai_suggest_accept_insight",
            ondelete="CASCADE",
        ),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    insight_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    suggestion_index: Mapped[int] = mapped_column(Integer, nullable=False)
    task_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    accepted_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
