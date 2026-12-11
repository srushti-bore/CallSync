# CallSync Step 3 Database Schema & 14-State Recording Lifecycle

## Migration History

Centralized Alembic migrations live in `backend/migrations/versions/`:

1. `0001_step1_core_identity_org_audit.py` — Users, organizations, memberships, refresh token families, append-only audit events.
2. `0002_step2_org_notifications_crm.py` — Org units, custom RBAC roles (`uq_memberships_org_id_id` synced in `OrganizationMembership` ORM), invitations, CSV import batches, CRM core.
3. `0003_step3_recording_jobs_ai_review.py` — 14 Step 3 tables (`retention_policies`, `recordings`, `recording_upload_sessions`, `recording_upload_chunks`, `recording_state_history`, `deletion_requests`, `async_job_runs`, `ai_transcripts`, `ai_insights`, `ai_claim_evidence`, `ai_usage_ledger`, `ai_review_records`, `ai_corrections`, `ai_suggestion_acceptances`).
4. `0004_step3_remediation_durability_jsonb.py` — Adds `recording_upload_sessions.status_version`, `async_job_runs` transactional outbox fields (`dispatch_status`, `dispatch_attempts`, `last_dispatch_error`, `dispatched_at`, `ix_async_job_runs_outbox`), `ai_usage_ledger.attempt_number`, and converts all 20 PostgreSQL `JSON` columns to native `JSONB` (preserving SQLite `JSON` compatibility via `JSONBType`).

## Approved 14-State Recording Lifecycle (`SRS §9.3`)

Implemented in `backend/modules/recording/domain/lifecycle.py` (`RecordingLifecycleState` and `ALLOWED_TRANSITIONS`):

1. `selected_locally`
2. `upload_pending`
3. `uploading`
4. `uploaded`
5. `validation_pending`
6. `validated`
7. `queued_for_processing`
8. `processing`
9. `ai_processing_completed`
10. `awaiting_review`
11. `reviewed_or_corrected`
12. `failed`
13. `deletion_pending`
14. `deleted`

Invalid transitions raise `ConflictError`; concurrent transitions on `recordings` use `state_version` and concurrent upload session transitions (`initiated -> in_progress -> completing -> completed` / `abandoned` / `expired`) use `status_version` optimistic locking. Deletion failures (`DELETION_FAILED` / `retention_status='deletion_pending'`) are gated against accidental AI processing replay.
