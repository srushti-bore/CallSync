"""Step 2 tables: org terminology, email deliveries, org hierarchy, invites, CSV import, and CRM.

Revision ID: 0002_step2_org_crm
Revises: 0001_step1_core
Create Date: 2026-12-09
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_step2_org_crm"
down_revision: Union[str, Sequence[str], None] = "0001_step1_core"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "terminology_json",
            sa.JSON(),
            nullable=False,
            server_default="{}",
        ),
    )

    op.create_table(
        "email_deliveries",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("template_key", sa.String(length=80), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False, server_default="brevo"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("provider_message_id", sa.String(length=160), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_email_deliveries_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_email_deliveries")),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_email_deliveries_org_idem"),
    )
    op.create_index(op.f("ix_email_deliveries_organization_id"), "email_deliveries", ["organization_id"], unique=False)
    op.create_index("ix_email_deliveries_org_status", "email_deliveries", ["organization_id", "status"], unique=False)

    op.create_table(
        "org_units",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("parent_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("unit_type", sa.String(length=40), nullable=False, server_default="team"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_org_units_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "parent_id"], ["org_units.organization_id", "org_units.id"], name="fk_org_units_org_parent", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_org_units")),
        sa.UniqueConstraint("organization_id", "id", name="uq_org_units_org_id_id"),
        sa.UniqueConstraint("organization_id", "name", "parent_id", name="uq_org_units_org_name_parent"),
    )
    op.create_index(op.f("ix_org_units_organization_id"), "org_units", ["organization_id"], unique=False)
    op.create_index("ix_org_units_org_parent", "org_units", ["organization_id", "parent_id"], unique=False)

    # Composite uniqueness on organization_memberships(organization_id, id) needed for tenant-safe FKs
    with op.batch_alter_table("organization_memberships") as batch_op:
        batch_op.create_unique_constraint("uq_memberships_org_id_id", ["organization_id", "id"])

    op.create_table(
        "org_unit_members",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("membership_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("is_manager", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_org_unit_members_unit", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_org_unit_members_membership", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_org_unit_members")),
        sa.UniqueConstraint("org_unit_id", "membership_id", name="uq_org_unit_members_unit_mem"),
    )
    op.create_index(op.f("ix_org_unit_members_organization_id"), "org_unit_members", ["organization_id"], unique=False)
    op.create_index("ix_org_unit_members_org_mem", "org_unit_members", ["organization_id", "membership_id"], unique=False)

    op.create_table(
        "invitations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("role_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("invited_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_invitations_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "role_id"], ["roles.organization_id", "roles.id"], name="fk_invitations_org_role", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_invitations_org_unit", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invited_by_user_id"], ["users.id"], name=op.f("fk_invitations_invited_by_user_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invitations")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_invitations_token_hash")),
    )
    op.create_index(op.f("ix_invitations_organization_id"), "invitations", ["organization_id"], unique=False)
    op.create_index("ix_invitations_org_email_status", "invitations", ["organization_id", "email", "status"], unique=False)

    op.create_table(
        "employee_import_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="previewed"),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("committed_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_employee_import_jobs_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name=op.f("fk_employee_import_jobs_created_by_user_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_employee_import_jobs")),
    )
    op.create_index(op.f("ix_employee_import_jobs_organization_id"), "employee_import_jobs", ["organization_id"], unique=False)
    op.create_index("ix_employee_import_jobs_org_status", "employee_import_jobs", ["organization_id", "status"], unique=False)

    op.create_table(
        "employee_import_rows",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("org_unit_name", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("invitation_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_employee_import_rows_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["employee_import_jobs.id"], name=op.f("fk_employee_import_rows_job_id_employee_import_jobs"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_employee_import_rows")),
    )
    op.create_index(op.f("ix_employee_import_rows_organization_id"), "employee_import_rows", ["organization_id"], unique=False)
    op.create_index("ix_employee_import_rows_job", "employee_import_rows", ["job_id", "row_number"], unique=False)

    # --- CRM Tables ---
    op.create_table(
        "crm_pipelines",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False, server_default="opportunity"),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_pipelines_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_pipelines")),
        sa.UniqueConstraint("organization_id", "id", name="uq_crm_pipelines_org_id_id"),
        sa.UniqueConstraint("organization_id", "name", name="uq_crm_pipelines_org_name"),
    )
    op.create_index(op.f("ix_crm_pipelines_organization_id"), "crm_pipelines", ["organization_id"], unique=False)

    op.create_table(
        "crm_pipeline_stages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("pipeline_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_won", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_lost", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("requires_lost_reason", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("required_fields_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "pipeline_id"], ["crm_pipelines.organization_id", "crm_pipelines.id"], name="fk_crm_stages_org_pipeline", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_pipeline_stages")),
        sa.UniqueConstraint("organization_id", "id", name="uq_crm_stages_org_id_id"),
        sa.UniqueConstraint("pipeline_id", "name", name="uq_crm_stages_pipeline_name"),
    )
    op.create_index(op.f("ix_crm_pipeline_stages_organization_id"), "crm_pipeline_stages", ["organization_id"], unique=False)
    op.create_index("ix_crm_stages_pipeline_pos", "crm_pipeline_stages", ["pipeline_id", "position"], unique=False)

    op.create_table(
        "crm_custom_field_definitions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("field_key", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("field_type", sa.String(length=32), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("options_json", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_custom_field_definitions_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_custom_field_definitions")),
        sa.UniqueConstraint("organization_id", "entity_type", "field_key", name="uq_crm_custom_fields_org_entity_key"),
    )
    op.create_index(op.f("ix_crm_custom_field_definitions_organization_id"), "crm_custom_field_definitions", ["organization_id"], unique=False)
    op.create_index("ix_crm_custom_fields_org_entity", "crm_custom_field_definitions", ["organization_id", "entity_type"], unique=False)

    op.create_table(
        "crm_accounts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("custom_fields_json", sa.JSON(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_into_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_accounts_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "owner_membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_crm_accounts_org_owner", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_crm_accounts_org_unit", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_accounts")),
        sa.UniqueConstraint("organization_id", "id", name="uq_crm_accounts_org_id_id"),
    )
    op.create_index(op.f("ix_crm_accounts_organization_id"), "crm_accounts", ["organization_id"], unique=False)
    op.create_index("ix_crm_accounts_org_name", "crm_accounts", ["organization_id", "name"], unique=False)
    op.create_index("ix_crm_accounts_org_owner", "crm_accounts", ["organization_id", "owner_membership_id"], unique=False)

    op.create_table(
        "crm_contacts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("title", sa.String(length=120), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("custom_fields_json", sa.JSON(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_into_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_contacts_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "account_id"], ["crm_accounts.organization_id", "crm_accounts.id"], name="fk_crm_contacts_org_account", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "owner_membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_crm_contacts_org_owner", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_crm_contacts_org_unit", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_contacts")),
        sa.UniqueConstraint("organization_id", "id", name="uq_crm_contacts_org_id_id"),
    )
    op.create_index(op.f("ix_crm_contacts_organization_id"), "crm_contacts", ["organization_id"], unique=False)
    op.create_index("ix_crm_contacts_org_email", "crm_contacts", ["organization_id", "email"], unique=False)
    op.create_index("ix_crm_contacts_org_phone", "crm_contacts", ["organization_id", "phone"], unique=False)
    op.create_index("ix_crm_contacts_org_owner", "crm_contacts", ["organization_id", "owner_membership_id"], unique=False)

    op.create_table(
        "crm_leads",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("company_name", sa.String(length=200), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("source", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="new"),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("converted_account_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("converted_contact_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("converted_opportunity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("custom_fields_json", sa.JSON(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_into_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_leads_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "owner_membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_crm_leads_org_owner", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_crm_leads_org_unit", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_leads")),
        sa.UniqueConstraint("organization_id", "id", name="uq_crm_leads_org_id_id"),
    )
    op.create_index(op.f("ix_crm_leads_organization_id"), "crm_leads", ["organization_id"], unique=False)
    op.create_index("ix_crm_leads_org_email", "crm_leads", ["organization_id", "email"], unique=False)
    op.create_index("ix_crm_leads_org_phone", "crm_leads", ["organization_id", "phone"], unique=False)
    op.create_index("ix_crm_leads_org_owner", "crm_leads", ["organization_id", "owner_membership_id"], unique=False)

    op.create_table(
        "crm_opportunities",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("primary_contact_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("pipeline_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("stage_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("currency", sa.String(length=12), nullable=True),
        sa.Column("expected_close_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("lost_reason", sa.String(length=240), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("custom_fields_json", sa.JSON(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_opportunities_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "account_id"], ["crm_accounts.organization_id", "crm_accounts.id"], name="fk_crm_opps_org_account", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "primary_contact_id"], ["crm_contacts.organization_id", "crm_contacts.id"], name="fk_crm_opps_org_contact", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "pipeline_id"], ["crm_pipelines.organization_id", "crm_pipelines.id"], name="fk_crm_opps_org_pipeline", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "stage_id"], ["crm_pipeline_stages.organization_id", "crm_pipeline_stages.id"], name="fk_crm_opps_org_stage", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "owner_membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_crm_opps_org_owner", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_crm_opps_org_unit", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_opportunities")),
        sa.UniqueConstraint("organization_id", "id", name="uq_crm_opportunities_org_id_id"),
    )
    op.create_index(op.f("ix_crm_opportunities_organization_id"), "crm_opportunities", ["organization_id"], unique=False)
    op.create_index("ix_crm_opps_org_stage", "crm_opportunities", ["organization_id", "stage_id"], unique=False)
    op.create_index("ix_crm_opps_org_owner", "crm_opportunities", ["organization_id", "owner_membership_id"], unique=False)

    op.create_table(
        "crm_opportunity_stage_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("from_stage_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("to_stage_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("changed_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("lost_reason", sa.String(length=240), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "opportunity_id"], ["crm_opportunities.organization_id", "crm_opportunities.id"], name="fk_crm_stage_hist_org_opp", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_opportunity_stage_history")),
    )
    op.create_index(op.f("ix_crm_opportunity_stage_history_organization_id"), "crm_opportunity_stage_history", ["organization_id"], unique=False)
    op.create_index("ix_crm_stage_hist_opp", "crm_opportunity_stage_history", ["opportunity_id", "changed_at"], unique=False)

    op.create_table(
        "crm_activities",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("activity_type", sa.String(length=40), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_activities_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_activities")),
    )
    op.create_index(op.f("ix_crm_activities_organization_id"), "crm_activities", ["organization_id"], unique=False)
    op.create_index("ix_crm_activities_org_entity", "crm_activities", ["organization_id", "entity_type", "entity_id"], unique=False)

    op.create_table(
        "crm_tasks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=True),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_tasks_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "owner_membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_crm_tasks_org_owner", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_tasks")),
    )
    op.create_index(op.f("ix_crm_tasks_organization_id"), "crm_tasks", ["organization_id"], unique=False)
    op.create_index("ix_crm_tasks_org_owner_status", "crm_tasks", ["organization_id", "owner_membership_id", "status"], unique=False)
    op.create_index("ix_crm_tasks_org_entity", "crm_tasks", ["organization_id", "entity_type", "entity_id"], unique=False)

    op.create_table(
        "crm_merge_lineage",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("source_record_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("target_record_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("merged_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("reverted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_crm_merge_lineage_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_merge_lineage")),
    )
    op.create_index(op.f("ix_crm_merge_lineage_organization_id"), "crm_merge_lineage", ["organization_id"], unique=False)
    op.create_index("ix_crm_merge_lineage_org_target", "crm_merge_lineage", ["organization_id", "entity_type", "target_record_id"], unique=False)

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        op.execute("CREATE INDEX ix_crm_accounts_name_trgm ON crm_accounts USING gin (name gin_trgm_ops)")
        op.execute("CREATE INDEX ix_crm_contacts_name_trgm ON crm_contacts USING gin (full_name gin_trgm_ops)")
        op.execute("CREATE INDEX ix_crm_leads_name_trgm ON crm_leads USING gin (full_name gin_trgm_ops)")
        op.execute("CREATE INDEX ix_crm_opps_title_trgm ON crm_opportunities USING gin (title gin_trgm_ops)")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_crm_opps_title_trgm")
        op.execute("DROP INDEX IF EXISTS ix_crm_leads_name_trgm")
        op.execute("DROP INDEX IF EXISTS ix_crm_contacts_name_trgm")
        op.execute("DROP INDEX IF EXISTS ix_crm_accounts_name_trgm")

    op.drop_index("ix_crm_merge_lineage_org_target", table_name="crm_merge_lineage")
    op.drop_index(op.f("ix_crm_merge_lineage_organization_id"), table_name="crm_merge_lineage")
    op.drop_table("crm_merge_lineage")

    op.drop_index("ix_crm_tasks_org_entity", table_name="crm_tasks")
    op.drop_index("ix_crm_tasks_org_owner_status", table_name="crm_tasks")
    op.drop_index(op.f("ix_crm_tasks_organization_id"), table_name="crm_tasks")
    op.drop_table("crm_tasks")

    op.drop_index("ix_crm_activities_org_entity", table_name="crm_activities")
    op.drop_index(op.f("ix_crm_activities_organization_id"), table_name="crm_activities")
    op.drop_table("crm_activities")

    op.drop_index("ix_crm_stage_hist_opp", table_name="crm_opportunity_stage_history")
    op.drop_index(op.f("ix_crm_opportunity_stage_history_organization_id"), table_name="crm_opportunity_stage_history")
    op.drop_table("crm_opportunity_stage_history")

    op.drop_index("ix_crm_opps_org_owner", table_name="crm_opportunities")
    op.drop_index("ix_crm_opps_org_stage", table_name="crm_opportunities")
    op.drop_index(op.f("ix_crm_opportunities_organization_id"), table_name="crm_opportunities")
    op.drop_table("crm_opportunities")

    op.drop_index("ix_crm_leads_org_owner", table_name="crm_leads")
    op.drop_index("ix_crm_leads_org_phone", table_name="crm_leads")
    op.drop_index("ix_crm_leads_org_email", table_name="crm_leads")
    op.drop_index(op.f("ix_crm_leads_organization_id"), table_name="crm_leads")
    op.drop_table("crm_leads")

    op.drop_index("ix_crm_contacts_org_owner", table_name="crm_contacts")
    op.drop_index("ix_crm_contacts_org_phone", table_name="crm_contacts")
    op.drop_index("ix_crm_contacts_org_email", table_name="crm_contacts")
    op.drop_index(op.f("ix_crm_contacts_organization_id"), table_name="crm_contacts")
    op.drop_table("crm_contacts")

    op.drop_index("ix_crm_accounts_org_owner", table_name="crm_accounts")
    op.drop_index("ix_crm_accounts_org_name", table_name="crm_accounts")
    op.drop_index(op.f("ix_crm_accounts_organization_id"), table_name="crm_accounts")
    op.drop_table("crm_accounts")

    op.drop_index("ix_crm_custom_fields_org_entity", table_name="crm_custom_field_definitions")
    op.drop_index(op.f("ix_crm_custom_field_definitions_organization_id"), table_name="crm_custom_field_definitions")
    op.drop_table("crm_custom_field_definitions")

    op.drop_index("ix_crm_stages_pipeline_pos", table_name="crm_pipeline_stages")
    op.drop_index(op.f("ix_crm_pipeline_stages_organization_id"), table_name="crm_pipeline_stages")
    op.drop_table("crm_pipeline_stages")

    op.drop_index(op.f("ix_crm_pipelines_organization_id"), table_name="crm_pipelines")
    op.drop_table("crm_pipelines")

    op.drop_index("ix_employee_import_rows_job", table_name="employee_import_rows")
    op.drop_index(op.f("ix_employee_import_rows_organization_id"), table_name="employee_import_rows")
    op.drop_table("employee_import_rows")

    op.drop_index("ix_employee_import_jobs_org_status", table_name="employee_import_jobs")
    op.drop_index(op.f("ix_employee_import_jobs_organization_id"), table_name="employee_import_jobs")
    op.drop_table("employee_import_jobs")

    op.drop_index("ix_invitations_org_email_status", table_name="invitations")
    op.drop_index(op.f("ix_invitations_organization_id"), table_name="invitations")
    op.drop_table("invitations")

    op.drop_index("ix_org_unit_members_org_mem", table_name="org_unit_members")
    op.drop_index(op.f("ix_org_unit_members_organization_id"), table_name="org_unit_members")
    op.drop_table("org_unit_members")

    with op.batch_alter_table("organization_memberships") as batch_op:
        batch_op.drop_constraint("uq_memberships_org_id_id", type_="unique")

    op.drop_index("ix_org_units_org_parent", table_name="org_units")
    op.drop_index(op.f("ix_org_units_organization_id"), table_name="org_units")
    op.drop_table("org_units")

    op.drop_index("ix_email_deliveries_org_status", table_name="email_deliveries")
    op.drop_index(op.f("ix_email_deliveries_organization_id"), table_name="email_deliveries")
    op.drop_table("email_deliveries")

    op.drop_column("organizations", "terminology_json")
