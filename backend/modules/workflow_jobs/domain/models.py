"""SQLAlchemy model for durable, idempotent, tenant-scoped background job runs."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.platform.persistence.base import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin


class AsyncJobRun(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Durable job ledger preventing duplicate Celery execution and tracking dead-letter states."""

    __tablename__ = "async_job_runs"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_async_job_runs_org_idem"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_async_job_runs_org_status", "organization_id", "status"),
        Index("ix_async_job_runs_target", "organization_id", "target_type", "target_id"),
        Index("ix_async_job_runs_outbox", "status", "dispatch_status", "created_at"),
    )

    job_type: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    queue_name: Mapped[str] = mapped_column(String(80), nullable=False)
    target_type: Mapped[str] = mapped_column(String(60), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    dispatch_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    dispatch_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_dispatch_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    last_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
