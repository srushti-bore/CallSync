"""Step 3 remediation: upload session optimistic locking, job outbox, usage attempt tracking, and PG JSONB.

Revision ID: 0004_step3_remediation
Revises: 0003_step3_rec_ai_review
Create Date: 2026-12-10
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_step3_remediation"
down_revision: Union[str, Sequence[str], None] = "0003_step3_rec_ai_review"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSONB_COLUMNS_NO_DEFAULT: list[tuple[str, str]] = [
    ("audit_events", "metadata_json"),
    ("crm_pipeline_stages", "required_fields_json"),
    ("crm_custom_field_definitions", "options_json"),
    ("crm_accounts", "custom_fields_json"),
    ("crm_contacts", "custom_fields_json"),
    ("crm_leads", "custom_fields_json"),
    ("crm_opportunities", "custom_fields_json"),
    ("crm_merge_lineage", "snapshot_json"),
    ("deletion_requests", "derived_cleanup_json"),
    ("ai_transcripts", "segments_json"),
    ("ai_insights", "extracted_fields_json"),
    ("ai_insights", "objections_json"),
    ("ai_insights", "commitments_json"),
    ("ai_insights", "recommended_next_steps_json"),
    ("ai_insights", "industry_evaluation_json"),
    ("ai_insights", "insufficient_evidence_flags_json"),
    ("ai_insights", "security_flags_json"),
    ("ai_corrections", "original_value_json"),
    ("ai_corrections", "corrected_value_json"),
]


def upgrade() -> None:
    op.add_column(
        "recording_upload_sessions",
        sa.Column("status_version", sa.Integer(), nullable=False, server_default="1"),
    )

    op.add_column(
        "async_job_runs",
        sa.Column("dispatch_status", sa.String(length=32), nullable=False, server_default="pending"),
    )
    op.add_column(
        "async_job_runs",
        sa.Column("dispatch_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "async_job_runs",
        sa.Column("last_dispatch_error", sa.Text(), nullable=True),
    )
    op.add_column(
        "async_job_runs",
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_async_job_runs_outbox",
        "async_job_runs",
        ["status", "dispatch_status", "created_at"],
        unique=False,
    )

    op.add_column(
        "ai_usage_ledger",
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "ALTER TABLE organizations "
            "ALTER COLUMN terminology_json DROP DEFAULT, "
            "ALTER COLUMN terminology_json TYPE jsonb USING terminology_json::jsonb, "
            "ALTER COLUMN terminology_json SET DEFAULT '{}'::jsonb"
        )
        for table_name, col_name in _JSONB_COLUMNS_NO_DEFAULT:
            op.execute(
                f"ALTER TABLE {table_name} "
                f"ALTER COLUMN {col_name} TYPE jsonb USING {col_name}::jsonb"
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table_name, col_name in reversed(_JSONB_COLUMNS_NO_DEFAULT):
            op.execute(
                f"ALTER TABLE {table_name} "
                f"ALTER COLUMN {col_name} TYPE json USING {col_name}::json"
            )
        op.execute(
            "ALTER TABLE organizations "
            "ALTER COLUMN terminology_json DROP DEFAULT, "
            "ALTER COLUMN terminology_json TYPE json USING terminology_json::json, "
            "ALTER COLUMN terminology_json SET DEFAULT '{}'::json"
        )

    op.drop_column("ai_usage_ledger", "attempt_number")

    op.drop_index("ix_async_job_runs_outbox", table_name="async_job_runs")
    op.drop_column("async_job_runs", "dispatched_at")
    op.drop_column("async_job_runs", "last_dispatch_error")
    op.drop_column("async_job_runs", "dispatch_attempts")
    op.drop_column("async_job_runs", "dispatch_status")

    op.drop_column("recording_upload_sessions", "status_version")
