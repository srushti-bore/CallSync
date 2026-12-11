"""Step 3 tables: recordings, chunked uploads, state history, retention/deletion, jobs, AI, and review.

Revision ID: 0003_step3_rec_ai_review
Revises: 0002_step2_org_crm
Create Date: 2026-12-09
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_step3_rec_ai_review"
down_revision: Union[str, Sequence[str], None] = "0002_step2_org_crm"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "retention_policies",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("auto_delete_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_retention_policies_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_retention_policies")),
        sa.UniqueConstraint("organization_id", name="uq_retention_policies_org"),
    )
    op.create_index(op.f("ix_retention_policies_organization_id"), "retention_policies", ["organization_id"], unique=False)

    op.create_table(
        "recordings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("uploader_membership_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("org_unit_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("account_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("contact_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("lead_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("opportunity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("client_upload_id", sa.String(length=120), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False, server_default="manual_android_import"),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("storage_bucket", sa.String(length=120), nullable=False),
        sa.Column("storage_object_key", sa.String(length=512), nullable=False),
        sa.Column("lifecycle_state", sa.String(length=40), nullable=False, server_default="selected_locally"),
        sa.Column("upload_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("processing_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("ai_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="not_started"),
        sa.Column("retention_status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("failure_is_retryable", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("legal_hold", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("state_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_recordings_organization_id_organizations"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "uploader_membership_id"], ["organization_memberships.organization_id", "organization_memberships.id"], name="fk_recordings_org_uploader", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "org_unit_id"], ["org_units.organization_id", "org_units.id"], name="fk_recordings_org_unit", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "account_id"], ["crm_accounts.organization_id", "crm_accounts.id"], name="fk_recordings_org_account", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "contact_id"], ["crm_contacts.organization_id", "crm_contacts.id"], name="fk_recordings_org_contact", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "lead_id"], ["crm_leads.organization_id", "crm_leads.id"], name="fk_recordings_org_lead", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id", "opportunity_id"], ["crm_opportunities.organization_id", "crm_opportunities.id"], name="fk_recordings_org_opp", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recordings")),
        sa.UniqueConstraint("organization_id", "id", name="uq_recordings_org_id_id"),
        sa.UniqueConstraint("organization_id", "client_upload_id", name="uq_recordings_org_client_upload"),
        sa.UniqueConstraint("storage_object_key", name=op.f("uq_recordings_storage_object_key")),
    )
    op.create_index(op.f("ix_recordings_organization_id"), "recordings", ["organization_id"], unique=False)
    op.create_index("ix_recordings_org_sha256", "recordings", ["organization_id", "sha256_checksum"], unique=False)
    op.create_index("ix_recordings_org_state", "recordings", ["organization_id", "lifecycle_state"], unique=False)
    op.create_index("ix_recordings_org_uploader", "recordings", ["organization_id", "uploader_membership_id"], unique=False)

    op.create_table(
        "recording_upload_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("uploader_membership_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("chunk_size_bytes", sa.Integer(), nullable=False),
        sa.Column("total_chunks", sa.Integer(), nullable=False),
        sa.Column("expected_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("expected_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="initiated"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_rec_upload_sessions_org_rec", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recording_upload_sessions")),
        sa.UniqueConstraint("organization_id", "id", name="uq_rec_upload_sessions_org_id_id"),
    )
    op.create_index(op.f("ix_recording_upload_sessions_organization_id"), "recording_upload_sessions", ["organization_id"], unique=False)
    op.create_index("ix_rec_upload_sessions_rec_status", "recording_upload_sessions", ["recording_id", "status"], unique=False)

    op.create_table(
        "recording_upload_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_size_bytes", sa.Integer(), nullable=False),
        sa.Column("chunk_sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_chunk_key", sa.String(length=512), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "session_id"], ["recording_upload_sessions.organization_id", "recording_upload_sessions.id"], name="fk_rec_upload_chunks_session", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recording_upload_chunks")),
        sa.UniqueConstraint("session_id", "chunk_index", name="uq_rec_upload_chunks_session_idx"),
    )
    op.create_index(op.f("ix_recording_upload_chunks_organization_id"), "recording_upload_chunks", ["organization_id"], unique=False)
    op.create_index("ix_rec_upload_chunks_session", "recording_upload_chunks", ["session_id", "chunk_index"], unique=False)

    op.create_table(
        "recording_state_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("from_state", sa.String(length=40), nullable=True),
        sa.Column("to_state", sa.String(length=40), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_rec_state_hist_org_rec", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recording_state_history")),
    )
    op.create_index(op.f("ix_recording_state_history_organization_id"), "recording_state_history", ["organization_id"], unique=False)
    op.create_index("ix_rec_state_hist_rec", "recording_state_history", ["recording_id", "created_at"], unique=False)

    op.create_table(
        "deletion_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="queued"),
        sa.Column("derived_cleanup_json", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_deletion_requests_org_rec", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deletion_requests")),
    )
    op.create_index(op.f("ix_deletion_requests_organization_id"), "deletion_requests", ["organization_id"], unique=False)
    op.create_index("ix_deletion_requests_org_status", "deletion_requests", ["organization_id", "status"], unique=False)

    op.create_table(
        "async_job_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_type", sa.String(length=80), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("queue_name", sa.String(length=80), nullable=False),
        sa.Column("target_type", sa.String(length=60), nullable=False),
        sa.Column("target_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("celery_task_id", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("last_error_code", sa.String(length=80), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_async_job_runs_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_async_job_runs")),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_async_job_runs_org_idem"),
    )
    op.create_index(op.f("ix_async_job_runs_organization_id"), "async_job_runs", ["organization_id"], unique=False)
    op.create_index("ix_async_job_runs_org_status", "async_job_runs", ["organization_id", "status"], unique=False)
    op.create_index("ix_async_job_runs_target", "async_job_runs", ["organization_id", "target_type", "target_id"], unique=False)

    op.create_table(
        "ai_transcripts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("provider_name", sa.String(length=40), nullable=False),
        sa.Column("model_id", sa.String(length=120), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("language_code", sa.String(length=24), nullable=True),
        sa.Column("speaker_attribution_reliable", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("full_text", sa.Text(), nullable=False),
        sa.Column("segments_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_ai_transcripts_org_rec", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_transcripts")),
        sa.UniqueConstraint("organization_id", "id", name="uq_ai_transcripts_org_id_id"),
    )
    op.create_index(op.f("ix_ai_transcripts_organization_id"), "ai_transcripts", ["organization_id"], unique=False)
    op.create_index("ix_ai_transcripts_org_rec", "ai_transcripts", ["organization_id", "recording_id"], unique=False)

    op.create_table(
        "ai_insights",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("transcript_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("provider_name", sa.String(length=40), nullable=False),
        sa.Column("model_id", sa.String(length=120), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("industry_context", sa.String(length=80), nullable=False, server_default="universal"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("customer_intent", sa.String(length=240), nullable=True),
        sa.Column("sentiment_signal", sa.String(length=40), nullable=False, server_default="insufficient_evidence"),
        sa.Column("sentiment_confidence", sa.String(length=24), nullable=False, server_default="insufficient"),
        sa.Column("extracted_fields_json", sa.JSON(), nullable=False),
        sa.Column("objections_json", sa.JSON(), nullable=False),
        sa.Column("commitments_json", sa.JSON(), nullable=False),
        sa.Column("recommended_next_steps_json", sa.JSON(), nullable=False),
        sa.Column("industry_evaluation_json", sa.JSON(), nullable=False),
        sa.Column("insufficient_evidence_flags_json", sa.JSON(), nullable=False),
        sa.Column("security_flags_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_ai_insights_org_rec", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "transcript_id"], ["ai_transcripts.organization_id", "ai_transcripts.id"], name="fk_ai_insights_org_transcript", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_insights")),
        sa.UniqueConstraint("organization_id", "id", name="uq_ai_insights_org_id_id"),
    )
    op.create_index(op.f("ix_ai_insights_organization_id"), "ai_insights", ["organization_id"], unique=False)
    op.create_index("ix_ai_insights_org_rec", "ai_insights", ["organization_id", "recording_id"], unique=False)

    op.create_table(
        "ai_claim_evidence",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("insight_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("classification", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.String(length=24), nullable=False),
        sa.Column("transcript_start_ms", sa.Integer(), nullable=True),
        sa.Column("transcript_end_ms", sa.Integer(), nullable=True),
        sa.Column("transcript_excerpt", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_ai_claims_org_rec", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "insight_id"], ["ai_insights.organization_id", "ai_insights.id"], name="fk_ai_claims_org_insight", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_claim_evidence")),
    )
    op.create_index(op.f("ix_ai_claim_evidence_organization_id"), "ai_claim_evidence", ["organization_id"], unique=False)
    op.create_index("ix_ai_claims_insight", "ai_claim_evidence", ["insight_id"], unique=False)

    op.create_table(
        "ai_usage_ledger",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("provider_name", sa.String(length=40), nullable=False),
        sa.Column("model_id", sa.String(length=120), nullable=False),
        sa.Column("processing_category", sa.String(length=40), nullable=False),
        sa.Column("audio_duration_ms", sa.Integer(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("redacted_error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_ai_usage_ledger_organization_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_usage_ledger")),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_ai_usage_org_idem"),
    )
    op.create_index(op.f("ix_ai_usage_ledger_organization_id"), "ai_usage_ledger", ["organization_id"], unique=False)
    op.create_index("ix_ai_usage_org_created", "ai_usage_ledger", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_ai_usage_org_rec", "ai_usage_ledger", ["organization_id", "recording_id"], unique=False)

    op.create_table(
        "ai_review_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("insight_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("review_status", sa.String(length=48), nullable=False, server_default="pending_review"),
        sa.Column("reviewed_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_ai_review_org_rec", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "insight_id"], ["ai_insights.organization_id", "ai_insights.id"], name="fk_ai_review_org_insight", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_review_records")),
        sa.UniqueConstraint("organization_id", "insight_id", name="uq_ai_review_org_insight"),
    )
    op.create_index(op.f("ix_ai_review_records_organization_id"), "ai_review_records", ["organization_id"], unique=False)
    op.create_index("ix_ai_review_org_status", "ai_review_records", ["organization_id", "review_status"], unique=False)

    op.create_table(
        "ai_corrections",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("insight_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("transcript_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("target_category", sa.String(length=48), nullable=False),
        sa.Column("field_key", sa.String(length=80), nullable=True),
        sa.Column("original_value_json", sa.JSON(), nullable=True),
        sa.Column("corrected_value_json", sa.JSON(), nullable=False),
        sa.Column("reviewer_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reviewer_membership_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("evidence_reference", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "recording_id"], ["recordings.organization_id", "recordings.id"], name="fk_ai_corrections_org_rec", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id", "insight_id"], ["ai_insights.organization_id", "ai_insights.id"], name="fk_ai_corrections_org_insight", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_corrections")),
    )
    op.create_index(op.f("ix_ai_corrections_organization_id"), "ai_corrections", ["organization_id"], unique=False)
    op.create_index("ix_ai_corrections_org_rec", "ai_corrections", ["organization_id", "recording_id", "created_at"], unique=False)

    op.create_table(
        "ai_suggestion_acceptances",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recording_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("insight_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("suggestion_index", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("accepted_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id", "insight_id"], ["ai_insights.organization_id", "ai_insights.id"], name="fk_ai_suggest_accept_insight", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_suggestion_acceptances")),
        sa.UniqueConstraint("insight_id", "suggestion_index", name="uq_ai_suggest_accept_idx"),
    )
    op.create_index(op.f("ix_ai_suggestion_acceptances_organization_id"), "ai_suggestion_acceptances", ["organization_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_suggestion_acceptances_organization_id"), table_name="ai_suggestion_acceptances")
    op.drop_table("ai_suggestion_acceptances")

    op.drop_index("ix_ai_corrections_org_rec", table_name="ai_corrections")
    op.drop_index(op.f("ix_ai_corrections_organization_id"), table_name="ai_corrections")
    op.drop_table("ai_corrections")

    op.drop_index("ix_ai_review_org_status", table_name="ai_review_records")
    op.drop_index(op.f("ix_ai_review_records_organization_id"), table_name="ai_review_records")
    op.drop_table("ai_review_records")

    op.drop_index("ix_ai_usage_org_rec", table_name="ai_usage_ledger")
    op.drop_index("ix_ai_usage_org_created", table_name="ai_usage_ledger")
    op.drop_index(op.f("ix_ai_usage_ledger_organization_id"), table_name="ai_usage_ledger")
    op.drop_table("ai_usage_ledger")

    op.drop_index("ix_ai_claims_insight", table_name="ai_claim_evidence")
    op.drop_index(op.f("ix_ai_claim_evidence_organization_id"), table_name="ai_claim_evidence")
    op.drop_table("ai_claim_evidence")

    op.drop_index("ix_ai_insights_org_rec", table_name="ai_insights")
    op.drop_index(op.f("ix_ai_insights_organization_id"), table_name="ai_insights")
    op.drop_table("ai_insights")

    op.drop_index("ix_ai_transcripts_org_rec", table_name="ai_transcripts")
    op.drop_index(op.f("ix_ai_transcripts_organization_id"), table_name="ai_transcripts")
    op.drop_table("ai_transcripts")

    op.drop_index("ix_async_job_runs_target", table_name="async_job_runs")
    op.drop_index("ix_async_job_runs_org_status", table_name="async_job_runs")
    op.drop_index(op.f("ix_async_job_runs_organization_id"), table_name="async_job_runs")
    op.drop_table("async_job_runs")

    op.drop_index("ix_deletion_requests_org_status", table_name="deletion_requests")
    op.drop_index(op.f("ix_deletion_requests_organization_id"), table_name="deletion_requests")
    op.drop_table("deletion_requests")

    op.drop_index("ix_rec_state_hist_rec", table_name="recording_state_history")
    op.drop_index(op.f("ix_recording_state_history_organization_id"), table_name="recording_state_history")
    op.drop_table("recording_state_history")

    op.drop_index("ix_rec_upload_chunks_session", table_name="recording_upload_chunks")
    op.drop_index(op.f("ix_recording_upload_chunks_organization_id"), table_name="recording_upload_chunks")
    op.drop_table("recording_upload_chunks")

    op.drop_index("ix_rec_upload_sessions_rec_status", table_name="recording_upload_sessions")
    op.drop_index(op.f("ix_recording_upload_sessions_organization_id"), table_name="recording_upload_sessions")
    op.drop_table("recording_upload_sessions")

    op.drop_index("ix_recordings_org_uploader", table_name="recordings")
    op.drop_index("ix_recordings_org_state", table_name="recordings")
    op.drop_index("ix_recordings_org_sha256", table_name="recordings")
    op.drop_index(op.f("ix_recordings_organization_id"), table_name="recordings")
    op.drop_table("recordings")

    op.drop_index(op.f("ix_retention_policies_organization_id"), table_name="retention_policies")
    op.drop_table("retention_policies")
