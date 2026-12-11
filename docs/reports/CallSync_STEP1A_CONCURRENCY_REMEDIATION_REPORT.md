# CallSync — Step 1A Concurrency Remediation Report

**Report Date:** 2026-12-10  
**Authorized Scope:** Step 1A `WorkflowJobService` concurrency remediation and deterministic regression tests only (`0` Step 1B features, `0` CRM/auth/recording governance/matching changes, `0` schema/migration edits, `0` `.env` changes, `0` Web/Android files touched).  
**Governing Baseline:** [CallSync_STEP1A_FINALIZATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1A_FINALIZATION_REPORT.md), [step1a-concurrency-remediation-prompt.md](file:///d:/CallSync/prompt/step1a-concurrency-remediation-prompt.md).

---

## 1. Executive Summary

The concurrency race on `AsyncJobRun` outbox creation and broker dispatching has been **fully remediated and verified**:

- **Root Cause Fixed:** Both `WorkflowJobService.enqueue_recording_pipeline()` and `WorkflowJobService.enqueue_recording_deletion()` now share an atomic savepoint-guarded outbox creation path (`_get_or_create_outbox_job` + `_enqueue_and_dispatch`) paired with atomic conditional dispatch claiming (`dispatch_status="dispatching"`) and stale-claim outbox recovery in `recover_unpublished_jobs()`.
- **Constraints Preserved:** `UniqueConstraint("organization_id", "idempotency_key", name="uq_async_job_runs_org_idem")` and tenant isolation remain completely intact; unrelated `IntegrityError` exceptions are never swallowed.
- **Deterministic Concurrency Verification:** `test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion` + `test_oversized_chunk_rejected_and_concurrent_completion_idempotent` passed **10 / 10 consecutive iterations**.
- **Full Backend Regression Suite:** `.\.venv\Scripts\pytest.exe -v` passed **39 / 39 tests in 36.70s** (`0` failures, `0` skips).
- **Database & Alembic Integrity:** Live Supabase Development DB verified unchanged at `0004_step3_remediation (head)`, `39` tables, `uq_async_job_runs_org_idem` (`'u'`), and `ix_async_job_runs_outbox`.

---

## 2. Changed-File Details

| File | Exact Changes Made |
|---|---|
| [backend/modules/workflow_jobs/application/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py) | 1. Extracted `_get_by_idempotency_key()` and shared `_get_or_create_outbox_job()` using `with session.begin_nested():` around `AsyncJobRun` + `AuditService.record(...)` + `session.flush()`. On `IntegrityError`, rolls back only the savepoint first (re-querying `(organization_id, idempotency_key)` under PostgreSQL `READ COMMITTED`), falling back to `session.rollback()` + re-query only if needed to clear a SQLite read snapshot, and **re-raising** any `IntegrityError` where no matching row exists.<br>2. Extracted `_enqueue_and_dispatch()` unifying both `enqueue_recording_pipeline()` and `enqueue_recording_deletion()` without duplication.<br>3. Updated `_dispatch_outbox_job()` to perform an atomic conditional `UPDATE ... WHERE status='queued' AND celery_task_id IS NULL AND dispatch_status IN ('pending', 'dispatch_failed') [OR stale 'dispatching']` setting `dispatch_status='dispatching'`, `dispatch_attempts = dispatch_attempts + 1`, `updated_at=now` with `.execution_options(synchronize_session=False)`. Non-winning concurrent callers wait briefly (`<= 5s`) and return the persisted canonical row without double-publishing or double-incrementing attempts.<br>4. Updated `recover_unpublished_jobs(..., stale_dispatch_seconds=60)` to reclaim stale `"dispatching"` claims (`updated_at <= utcnow() - 60s` and `celery_task_id IS NULL`) while leaving active in-flight `"dispatching"` claims untouched. |
| [apps/api/tests/test_step3_recording_and_workers.py](file:///d:/CallSync/apps/api/tests/test_step3_recording_and_workers.py) | Added `test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion()` using `threading.Barrier(2)` and slow dispatcher timing (`0.08s`) to prove:<br>- Concurrent `enqueue_recording_pipeline` creates **1** `AsyncJobRun`, **1** `workflow_job.queued` `AuditEvent`, **1** Celery dispatch (`dispatch_attempts == 1`), and **1** SSE event.<br>- Concurrent `enqueue_recording_deletion` creates **1** `AsyncJobRun`, **1** `workflow_job.deletion_queued` `AuditEvent`, and **1** deletion dispatch.<br>- Unrelated `IntegrityError` (missing FK org ID) re-raises `IntegrityError` without suppression.<br>- `recover_unpublished_jobs(..., stale_dispatch_seconds=60)` recovers stale `"dispatching"` claims (`120s` old) while ignoring fresh `"dispatching"` claims (`0s` old). |
| [prompt/step1a-concurrency-remediation-prompt.md](file:///d:/CallSync/prompt/step1a-concurrency-remediation-prompt.md) | Archived approved remediation prompt. |
| [docs/reports/CallSync_STEP1A_CONCURRENCY_REMEDIATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1A_CONCURRENCY_REMEDIATION_REPORT.md) | This remediation verification report. |

---

## 3. Database Constraints, Transaction Semantics & Stale Recovery Design

- **Transaction Scope Safety:** `with session.begin_nested():` isolates `AsyncJobRun` + `AuditEvent` insertion in a database `SAVEPOINT`. On duplicate insert race, the savepoint rollback discards both the losing `AsyncJobRun` and duplicate `AuditEvent` without corrupting prior outer state. Because PostgreSQL `READ COMMITTED` sees newly committed rows immediately on re-query inside the same transaction, re-querying immediately succeeds; if unseen in SQLite due to an opened `DEFERRED` read snapshot, `session.rollback()` clears the read snapshot before re-querying, and any unresolved `IntegrityError` is re-raised directly.
- **SQLite Evaluator Fix Caught During Testing:** Conditional bulk `UPDATE` statements using `AsyncJobRun.updated_at <= allow_stale_before` use `.execution_options(synchronize_session=False)` so SQLAlchemy evaluates `updated_at` comparisons strictly in SQL rather than throwing `TypeError: can't compare offset-naive and offset-aware datetimes` inside Python's ORM session evaluator.
- **PostgreSQL SQL Compilation Confirmed:** Compiled `pg_stmt` against `postgresql.dialect()` verifying typed `VARCHAR` / `INTEGER` / `TIMESTAMP WITH TIME ZONE` casts and valid `WHERE` clause syntax matching live schema column types (`async_job_runs.updated_at`, `async_job_runs.dispatch_status`, `async_job_runs.celery_task_id`).

---

## 4. Test & Verification Evidence

| Check Executed | Command / Method | Exact Result |
|---|---|---|
| **Targeted Concurrency Tests** | `.\.venv\Scripts\pytest.exe apps/api/tests/test_step3_recording_and_workers.py -k "test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion or test_oversized_chunk_rejected_and_concurrent_completion_idempotent" -v` (`BypassSandbox: true`) | **`2 passed, 8 deselected in 2.18s`** |
| **10x Repeated Concurrency Loop** | 10 sequential `pytest` runs (`test_oversized_chunk_rejected_and_concurrent_completion_idempotent` + `test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion`) | **`ALL 10 CONCURRENCY ITERATIONS PASSED`** (`10/10` exit code `0`, `1.98s`–`2.21s` per run) |
| **Complete Backend Regression Suite** | `.\.venv\Scripts\pytest.exe -v` (`BypassSandbox: true`) | **`39 passed in 36.70s`** (Steps 1–3 API, Auth, RBAC, CRM, Recordings, Workers, Gemini mocked SDK, Security, Review, Analytics, Tenant Isolation `tests/tenant-isolation/`) |
| **Alembic State & Live Supabase Dev DB** | `.\.venv\Scripts\alembic.exe current` + `pg_tables` / `pg_constraint` / `pg_indexes` + `postgresql.dialect()` compile check | `0004_step3_remediation (head)`, `Tables count: 39`, `uq_async_job_runs_org_idem present: [('uq_async_job_runs_org_idem', 'u')]`, `ix_async_job_runs_outbox present: [('ix_async_job_runs_outbox',)]`, PG SQL compiled cleanly |

---

## 5. Remaining Non-Code Host Prerequisite to Close Step 1A

- All Python/backend concurrency items for Step 1A are **complete and verified**.
- **Still pending host manual action (from Step 1A Finalization Plan):** Administrator PowerShell execution of `wsl.exe --install` + Ubuntu `redis-server` startup, followed by live verification of Windows-to-Redis, Celery Worker/Beat, and SSE `/api/v1/events/stream`.

---

**Scope Boundary Confirmation:** Zero Step 1B features (`CRM PATCH/archive`, `Password Reset`, `legal_hold` API, recording match candidates), zero migrations, zero `.env` edits, and zero Step 4 (`apps/web/` / `apps/android/`) work were touched. Stopped here for Product Owner review.
