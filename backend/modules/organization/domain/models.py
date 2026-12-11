"""SQLAlchemy models for configurable org hierarchy, invitations, and employee CSV imports."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.platform.persistence.base import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin


class OrgUnit(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Configurable organizational unit (business unit, region, branch, or team)."""

    __tablename__ = "org_units"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_org_units_org_id_id"),
        UniqueConstraint("organization_id", "name", "parent_id", name="uq_org_units_org_name_parent"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "parent_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_org_units_org_parent",
            ondelete="RESTRICT",
        ),
        Index("ix_org_units_org_parent", "organization_id", "parent_id"),
    )

    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    unit_type: Mapped[str] = mapped_column(String(40), nullable=False, default="team")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class OrgUnitMember(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Explicit assignment of an organization member to a team/org unit."""

    __tablename__ = "org_unit_members"
    __table_args__ = (
        UniqueConstraint("org_unit_id", "membership_id", name="uq_org_unit_members_unit_mem"),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_org_unit_members_unit",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_org_unit_members_membership",
            ondelete="CASCADE",
        ),
        Index("ix_org_unit_members_org_mem", "organization_id", "membership_id"),
    )

    org_unit_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    is_manager: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Invitation(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Verified organization membership invitation with hashed token and strict lifecycle."""

    __tablename__ = "invitations"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "role_id"],
            ["roles.organization_id", "roles.id"],
            name="fk_invitations_org_role",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_invitations_org_unit",
            ondelete="SET NULL",
        ),
        Index("ix_invitations_org_email_status", "organization_id", "email", "status"),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    invited_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EmployeeImportJob(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Tracks bulk employee CSV preview and commit outcomes."""

    __tablename__ = "employee_import_jobs"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_employee_import_jobs_org_status", "organization_id", "status"),
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="previewed")
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    committed_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    rows: Mapped[list[EmployeeImportRow]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="EmployeeImportRow.row_number",
    )


class EmployeeImportRow(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Per-row validation and commit outcome for bulk employee CSV import."""

    __tablename__ = "employee_import_rows"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["job_id"], ["employee_import_jobs.id"], ondelete="CASCADE"),
        Index("ix_employee_import_rows_job", "job_id", "row_number"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_name: Mapped[str] = mapped_column(String(80), nullable=False)
    org_unit_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    invitation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    job: Mapped[EmployeeImportJob] = relationship(back_populates="rows")
