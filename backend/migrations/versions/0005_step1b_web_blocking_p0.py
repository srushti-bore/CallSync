"""Step 1B: password reset tokens, recording match candidates, match_status, and support access grants.

Revision ID: 0005_step1b_web_blocking_p0
Revises: 0004_step3_remediation
Create Date: 2026-12-11
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_step1b_web_blocking_p0"
down_revision: Union[str, Sequence[str], None] = "0004_step3_remediation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_password_reset_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_password_reset_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_password_reset_tokens_token_hash")),
    )
    op.create_index(
        "ix_password_reset_tokens_user_used",
        "password_reset_tokens",
        ["user_id", "used_at"],
        unique=False,
    )

    op.add_column(
        "recordings",
        sa.Column("match_status", sa.String(length=32), nullable=False, server_default="unlinked"),
    )

    op.create_table(
        "recording_match_candidates",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("match_reason", sa.String(length=240), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("decided_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "recording_id"],
            ["recordings.organization_id", "recordings.id"],
            name="fk_rec_match_candidates_org_rec",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recording_match_candidates")),
    )
    op.create_index(
        op.f("ix_recording_match_candidates_organization_id"),
        "recording_match_candidates",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_rec_match_candidates_org_rec",
        "recording_match_candidates",
        ["organization_id", "recording_id"],
        unique=False,
    )
    op.create_index(
        "ix_rec_match_candidates_org_status",
        "recording_match_candidates",
        ["organization_id", "status"],
        unique=False,
    )

    op.create_table(
        "support_access_grants",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("revoked_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("reason_detail", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("requested_duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_support_access_grants_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name=op.f("fk_support_access_grants_requested_by_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name=op.f("fk_support_access_grants_approved_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name=op.f("fk_support_access_grants_revoked_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_support_access_grants")),
    )
    op.create_index(
        op.f("ix_support_access_grants_organization_id"),
        "support_access_grants",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_support_grants_org_status",
        "support_access_grants",
        ["organization_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_support_grants_requester",
        "support_access_grants",
        ["requested_by_user_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_support_grants_requester", table_name="support_access_grants")
    op.drop_index("ix_support_grants_org_status", table_name="support_access_grants")
    op.drop_index(op.f("ix_support_access_grants_organization_id"), table_name="support_access_grants")
    op.drop_table("support_access_grants")

    op.drop_index("ix_rec_match_candidates_org_status", table_name="recording_match_candidates")
    op.drop_index("ix_rec_match_candidates_org_rec", table_name="recording_match_candidates")
    op.drop_index(op.f("ix_recording_match_candidates_organization_id"), table_name="recording_match_candidates")
    op.drop_table("recording_match_candidates")

    op.drop_column("recordings", "match_status")

    op.drop_index("ix_password_reset_tokens_user_used", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
