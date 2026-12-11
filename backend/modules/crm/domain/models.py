"""SQLAlchemy models for CallSync universal CRM entities, pipelines, custom fields, and merge lineage."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.platform.persistence.base import Base, JSONBType, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class Pipeline(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Configurable sales/service pipeline per organization."""

    __tablename__ = "crm_pipelines"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_crm_pipelines_org_id_id"),
        UniqueConstraint("organization_id", "name", name="uq_crm_pipelines_org_name"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False, default="opportunity")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    stages: Mapped[list[PipelineStage]] = relationship(
        back_populates="pipeline",
        cascade="all, delete-orphan",
        order_by="PipelineStage.position",
    )


class PipelineStage(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Ordered stage within a pipeline with configurable required fields and outcome flags."""

    __tablename__ = "crm_pipeline_stages"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_crm_stages_org_id_id"),
        UniqueConstraint("pipeline_id", "name", name="uq_crm_stages_pipeline_name"),
        ForeignKeyConstraint(
            ["organization_id", "pipeline_id"],
            ["crm_pipelines.organization_id", "crm_pipelines.id"],
            name="fk_crm_stages_org_pipeline",
            ondelete="CASCADE",
        ),
        Index("ix_crm_stages_pipeline_pos", "pipeline_id", "position"),
    )

    pipeline_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    is_won: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_lost: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_lost_reason: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    required_fields_json: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)

    pipeline: Mapped[Pipeline] = relationship(back_populates="stages")


class CustomFieldDefinition(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Tenant-scoped custom field definition for universal industry adaptability."""

    __tablename__ = "crm_custom_field_definitions"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "entity_type", "field_key", name="uq_crm_custom_fields_org_entity_key"
        ),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_crm_custom_fields_org_entity", "organization_id", "entity_type"),
    )

    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    field_key: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    field_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    options_json: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Account(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Customer or company entity."""

    __tablename__ = "crm_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_crm_accounts_org_id_id"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_crm_accounts_org_owner",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_crm_accounts_org_unit",
            ondelete="SET NULL",
        ),
        Index("ix_crm_accounts_org_name", "organization_id", "name"),
        Index("ix_crm_accounts_org_owner", "organization_id", "owner_membership_id"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    owner_membership_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Contact(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Person associated with a customer/account."""

    __tablename__ = "crm_contacts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_crm_contacts_org_id_id"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["crm_accounts.organization_id", "crm_accounts.id"],
            name="fk_crm_contacts_org_account",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_crm_contacts_org_owner",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_crm_contacts_org_unit",
            ondelete="SET NULL",
        ),
        Index("ix_crm_contacts_org_email", "organization_id", "email"),
        Index("ix_crm_contacts_org_phone", "organization_id", "phone"),
        Index("ix_crm_contacts_org_owner", "organization_id", "owner_membership_id"),
    )

    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    owner_membership_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Lead(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Prospective customer or inquiry prior to conversion."""

    __tablename__ = "crm_leads"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_crm_leads_org_id_id"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_crm_leads_org_owner",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_crm_leads_org_unit",
            ondelete="SET NULL",
        ),
        Index("ix_crm_leads_org_email", "organization_id", "email"),
        Index("ix_crm_leads_org_phone", "organization_id", "phone"),
        Index("ix_crm_leads_org_owner", "organization_id", "owner_membership_id"),
    )

    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="new")
    owner_membership_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    converted_account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    converted_contact_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    converted_opportunity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Opportunity(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Commercial or outcome-oriented engagement tracked through a configurable pipeline."""

    __tablename__ = "crm_opportunities"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_crm_opportunities_org_id_id"),
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["crm_accounts.organization_id", "crm_accounts.id"],
            name="fk_crm_opps_org_account",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "primary_contact_id"],
            ["crm_contacts.organization_id", "crm_contacts.id"],
            name="fk_crm_opps_org_contact",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "pipeline_id"],
            ["crm_pipelines.organization_id", "crm_pipelines.id"],
            name="fk_crm_opps_org_pipeline",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "stage_id"],
            ["crm_pipeline_stages.organization_id", "crm_pipeline_stages.id"],
            name="fk_crm_opps_org_stage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_crm_opps_org_owner",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id", "org_unit_id"],
            ["org_units.organization_id", "org_units.id"],
            name="fk_crm_opps_org_unit",
            ondelete="SET NULL",
        ),
        Index("ix_crm_opps_org_stage", "organization_id", "stage_id"),
        Index("ix_crm_opps_org_owner", "organization_id", "owner_membership_id"),
    )

    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    primary_contact_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    pipeline_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    stage_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(12), nullable=True)
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    lost_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    owner_membership_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    custom_fields_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OpportunityStageHistory(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Immutable stage transition log for opportunities."""

    __tablename__ = "crm_opportunity_stage_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "opportunity_id"],
            ["crm_opportunities.organization_id", "crm_opportunities.id"],
            name="fk_crm_stage_hist_org_opp",
            ondelete="CASCADE",
        ),
        Index("ix_crm_stage_hist_opp", "opportunity_id", "changed_at"),
    )

    opportunity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_stage_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    to_stage_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    lost_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class Activity(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Interaction log (call, meeting, email, note, visit) linked to a CRM record."""

    __tablename__ = "crm_activities"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_crm_activities_org_entity", "organization_id", "entity_type", "entity_id"),
    )

    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    owner_membership_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Task(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin):
    """Owned follow-up task with explicit nullable due date (never fabricated)."""

    __tablename__ = "crm_tasks"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_crm_tasks_org_owner",
            ondelete="SET NULL",
        ),
        Index("ix_crm_tasks_org_owner_status", "organization_id", "owner_membership_id", "status"),
        Index("ix_crm_tasks_org_entity", "organization_id", "entity_type", "entity_id"),
    )

    entity_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    owner_membership_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MergeLineage(Base, UUIDPrimaryKeyMixin, TenantScopedMixin):
    """Preserves full pre-merge record snapshot and child re-linking history."""

    __tablename__ = "crm_merge_lineage"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        Index("ix_crm_merge_lineage_org_target", "organization_id", "entity_type", "target_record_id"),
    )

    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_record_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    target_record_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    merged_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    reverted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
