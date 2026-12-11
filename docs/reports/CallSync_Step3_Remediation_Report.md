# CallSync — Step 3 Remediation Report

**Date:** 2026-12-10  
**Governing Spec:** [CallSync_SRS_Consolidated_Final.md](file:///d:/CallSync/docs/CallSync_SRS_Consolidated_Final.md), [CallSync_TDD_v0.1.md](file:///d:/CallSync/docs/architecture/CallSync_TDD_v0.1.md), [ADR-006](file:///d:/CallSync/docs/adr/ADR-006-gemini-ai-provider-and-models.md), [AGENTS.md](file:///d:/CallSync/AGENTS.md)  
**Baseline Audit:** [CallSync_Step3_Production_Readiness_Audit.md](file:///d:/CallSync/docs/reports/CallSync_Step3_Production_Readiness_Audit.md)  
**Remediation Prompt:** [step3-production-readiness-remediation-prompt.md](file:///d:/CallSync/prompt/step3-production-readiness-remediation-prompt.md)

---

## 1. Executive Summary

All code, authorization, durability, memory, Gemini schema/segmentation, and PostgreSQL schema/ORM defects identified in the Step 3 Production Readiness Audit (`SEC-01` through `SEC-04`, `PERF-01` through `PERF-08`) have been remediated within the approved architectural boundaries.

- **Offline Automated Suite:** `38 passed in 33.50s` (`pytest -v`), up from `31 passed`, with zero skipped or weakened tests.
- **Real PostgreSQL 18 Verification:** Migrations `0001`–`0004`, `pg_trgm 1.6`, 4 GIN indexes, 43 composite tenant FKs, 20 `JSON -> JSONB` conversions, cross-tenant FK `IntegrityError`, data preservation across `0003 -> 0004 -> 0003`, and `downgrade base -> upgrade head` all passed (`PG18_REMEDIATION_DATA_PRESERVE_SUCCESS`).
- **Measured Upload Heap Memory:** 100 MB upload completion peak `tracemalloc` dropped **34x** (`218.41 MiB -> 6.43 MiB`), 4x25 MB concurrent completions dropped **80.5x** (`200.43 MiB -> 2.49 MiB`), and duplicate concurrent `/complete` calls became 100% idempotent (`200 OK` on both requests).
- **Overall Remediation Verdict:** **`CONDITIONAL PASS`** for advancing to live integration staging tests (Redis + Celery worker process, Supabase Storage/Postgres, and Gemini API pilot evaluation); **`FAIL`** for immediate unsupervised production rollout until those external live gates are executed and verified.

---

## 2. Approved Changes Implemented

1. **Tenant Isolation & Authorization (`B1`, `B2`, `B3`):**
   - `GET /api/v1/recordings/jobs`, new `GET /api/v1/recordings/jobs/{job_run_id}`, and `POST /api/v1/recordings/jobs/{job_run_id}/replay` now enforce recording visibility scope inside `WorkflowJobService.list_for_actor`, `WorkflowJobService.get_for_actor_or_404`, and `replay_dead_letter_or_failed` (`self`/`assigned` cannot see or replay coworkers' jobs).
   - `GET /api/v1/ai/usage` now routes through `AIOrchestrationService.list_usage_for_actor`, joining `Recording` and applying `RecordingService.scope_filter_condition` so `Supervisor` (`scope="team"`) sees only their team/self usage rows without introducing a new permission.
   - `GET /api/v1/events/stream` (`apps/api/src/routes/events.py`) preserves the `org:{organization_id}:events` Pub/Sub channel while enforcing per-subscriber RBAC visibility (`authorize_and_filter_sse_event`), stripping internal fields, closing streams immediately when a member is deactivated/suspended (`SubscriberRevokedError`), and emitting SSE `: keepalive` heartbeats.
2. **Recording Lifecycle & Session Concurrency (`A`):**
   - Added `status_version` optimistic locking on `RecordingUploadSession` for `initiated -> in_progress -> completing -> completed` / `abandoned` / `expired` transitions.
   - Gated `FAILED -> QUEUED_FOR_PROCESSING` and `process_recording()` against deletion failures (`retention_status in {'deletion_pending', 'deleted'}` or `failure_code == 'DELETION_FAILED'`) and marked worker deletion errors with `DELETION_FAILED`.
   - Preserved all 14 SRS §9.3 lifecycle states and `RecordingStateHistory` / `AuditService` records.
3. **Background Job Outbox Durability & Delivery Semantics (`C`):**
   - Added outbox columns on `AsyncJobRun` (`dispatch_status`, `dispatch_attempts`, `last_dispatch_error`, `dispatched_at`, `ix_async_job_runs_outbox`).
   - Committed `AsyncJobRun` intent transactionally prior to broker dispatch; transient broker errors persist `dispatch_status="dispatch_failed"` without discarding upload state, re-dispatch cleanly on retry, and recover automatically via `WorkflowJobService.recover_unpublished_jobs()` / Celery Beat `callsync.recover_unpublished_jobs` (every 60s).
   - **Delivery Semantics:** CallSync provides **at-least-once** task delivery (`task_acks_late=True`, `task_reject_on_worker_lost=True`). Duplicate deliveries are prevented from causing duplicate side effects by `AsyncJobRun.status == "completed"` short-circuiting, `(organization_id, idempotency_key)` uniqueness, `AIInsight.job_run_id`, and `Recording.state_version` optimistic locking.
4. **AI Usage Ledger Retry Accounting (`D`):**
   - Added `AIUsageLedger.attempt_number` and per-attempt idempotency keys (`usage:{job_run_id}:attempt:{attempt_number}:{category}`), preserving failed initial attempts (`input_tokens=None`) alongside completed retry usage rows while preventing duplicate delivery double-counting.
5. **Upload Validation, Idempotency & Memory Reduction (`E1`–`E4`):**
   - Added `CALLSYNC_MAX_CHUNK_SIZE_BYTES` (`10,485,760` bytes default), enforced via request `Content-Length` + streaming accumulator before buffering in `upload_chunk` and validated inside `RecordingService.initiate_upload` and `upload_chunk`.
   - Implemented atomic `"completing"` claim lock + bounded completion wait so simultaneous duplicate `/complete` requests return idempotently without `409 ConflictError`.
   - Replaced `bytearray()` + `bytes(assembled)` full-file RAM assembly with temporary disk-file streaming assembly + `StoragePort.upload_file` / `download_to_file` (`httpx` streaming iterator in `SupabaseStorageAdapter`).
   - Added Celery Beat task `callsync.cleanup_abandoned_uploads` (`900s` interval).
6. **Gemini 3.8 Flash, Files API, Timeout & 120-Minute Segmentation (`F1`–`F4`):**
   - Verified `gemini-3.8-flash` against `ai.google.dev` docs (multimodal audio/text inputs, structured output, `usage_metadata`). Also uncovered & fixed a `google-genai 3.8.0` Developer API blocker where `CallAnalysisOutputSchema` `dict[...]` raised `ValueError: additionalProperties is only supported in Gemini Enterprise Agent Platform mode` by adding strict `_GeminiCallAnalysisWireSchema` (key/value entry lists).
   - Added Gemini Files API support (`client.files.upload` + `finally: client.files.delete`) when audio exceeds `CALLSYNC_GEMINI_INLINE_AUDIO_MAX_BYTES` (`18,000,000` bytes).
   - Preserved CallSync's `7,200,000 ms` (120-min) limit via [segmentation.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/segmentation.py) (`25 min` batches, `5 s` overlap, lossless Python `wave` slicing + `ffmpeg` container path, global timestamp offset merging, overlap deduplication, and fail-closed behavior on partial failures). **Limitation documented:** because stateless segmented API batches cannot guarantee global speaker clustering across 25-minute windows, segmented runs scope labels (`segN:speaker`) and mark `speaker_attribution_reliable=False` + flag `segmented_multi_batch_diarization`.
   - Wired `gemini_timeout_seconds` into `genai.Client(http_options=types.HttpOptions(timeout=...))` in milliseconds and mapped timeouts cleanly to retryable `DependencyError(code="AI_PROVIDER_TIMEOUT")`.

---

## 3. Changed File Inventory

### Created Files
- [prompt/step3-production-readiness-remediation-prompt.md](file:///d:/CallSync/prompt/step3-production-readiness-remediation-prompt.md)
- [backend/modules/ai_orchestration/application/segmentation.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/segmentation.py)
- [backend/migrations/versions/0004_step3_remediation_durability_jsonb.py](file:///d:/CallSync/backend/migrations/versions/0004_step3_remediation_durability_jsonb.py)
- [docs/reports/CallSync_Step3_Remediation_Report.md](file:///d:/CallSync/docs/reports/CallSync_Step3_Remediation_Report.md)

### Modified Files
- Platform & ORM: [settings.py](file:///d:/CallSync/backend/platform/config/settings.py), [base.py](file:///d:/CallSync/backend/platform/persistence/base.py), [__init__.py](file:///d:/CallSync/backend/platform/persistence/__init__.py), [tenant_guard.py](file:///d:/CallSync/backend/platform/persistence/tenant_guard.py)
- Domain Models (ORM drift fix + `JSONBType` + new remediation fields): [identity_access/models.py](file:///d:/CallSync/backend/modules/identity_access/domain/models.py), [audit/models.py](file:///d:/CallSync/backend/modules/audit/domain/models.py), [crm/models.py](file:///d:/CallSync/backend/modules/crm/domain/models.py), [recording/models.py](file:///d:/CallSync/backend/modules/recording/domain/models.py), [workflow_jobs/models.py](file:///d:/CallSync/backend/modules/workflow_jobs/domain/models.py), [ai_orchestration/models.py](file:///d:/CallSync/backend/modules/ai_orchestration/domain/models.py), [review/models.py](file:///d:/CallSync/backend/modules/review/domain/models.py)
- Ports, Adapters & Application Services: [storage.py](file:///d:/CallSync/backend/modules/recording/ports/storage.py), [supabase_storage.py](file:///d:/CallSync/backend/modules/recording/adapters/supabase_storage.py), [recording/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py), [workflow_jobs/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py), [ai_provider.py](file:///d:/CallSync/backend/modules/ai_orchestration/ports/ai_provider.py), [gemini_adapter.py](file:///d:/CallSync/backend/modules/ai_orchestration/adapters/gemini_adapter.py), [ai_orchestration/service.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/service.py)
- API & Worker Transport: [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py), [review.py](file:///d:/CallSync/apps/api/src/routes/review.py), [events.py](file:///d:/CallSync/apps/api/src/routes/events.py), [recording.py (schemas)](file:///d:/CallSync/apps/api/src/schemas/recording.py), [celery_app.py](file:///d:/CallSync/apps/worker/src/celery_app.py), [tasks.py](file:///d:/CallSync/apps/worker/src/tasks.py)
- Config & Docs: [apps/api/.env.example](file:///d:/CallSync/apps/api/.env.example), [apps/worker/.env.example](file:///d:/CallSync/apps/worker/.env.example), [ADR-006](file:///d:/CallSync/docs/adr/ADR-006-gemini-ai-provider-and-models.md), [step3-api-reference.md](file:///d:/CallSync/docs/api/step3-api-reference.md), [step3-schema-and-lifecycle.md](file:///d:/CallSync/docs/data/step3-schema-and-lifecycle.md), [worker-deployment.md](file:///d:/CallSync/docs/operations/worker-deployment.md), [step3-testing-guide.md](file:///d:/CallSync/docs/testing/step3-testing-guide.md), [CallSync_Step3_Production_Readiness_Audit.md](file:///d:/CallSync/docs/reports/CallSync_Step3_Production_Readiness_Audit.md)
- Tests: [conftest.py](file:///d:/CallSync/apps/api/tests/conftest.py), [test_step3_recording_and_workers.py](file:///d:/CallSync/apps/api/tests/test_step3_recording_and_workers.py), [test_step3_ai_security_review_analytics.py](file:///d:/CallSync/apps/api/tests/test_step3_ai_security_review_analytics.py), [test_step3_isolation.py](file:///d:/CallSync/tests/tenant-isolation/test_step3_isolation.py)

---

## 4. Database Migration Details & 20-Column JSONB Inventory

### 4.1 Evaluated 20-Column Inventory Summary
All 20 `JSON` columns (`audit_events.metadata_json`, `organizations.terminology_json`, `crm_custom_field_definitions.options_json`, `crm_pipeline_stages.required_fields_json`, `crm_{accounts,contacts,leads,opportunities}.custom_fields_json`, `crm_merge_lineage.snapshot_json`, `deletion_requests.derived_cleanup_json`, `ai_transcripts.segments_json`, `ai_insights.*_json` x7, `ai_corrections.{original,corrected}_value_json`) were inventoried via Python AST/SQLAlchemy inspection and string search. None depend on raw key order or byte serialization.

### 4.2 ORM Drift & Migration `0004`
- **ORM Drift Fix:** Added `UniqueConstraint("organization_id", "id", name="uq_memberships_org_id_id")` to `OrganizationMembership.__table_args__` to match existing migration `0002`. Historical migrations `0001`–`0003` remain untouched.
- **Migration `0004_step3_remediation_durability_jsonb.py`:** Adds `recording_upload_sessions.status_version`, `async_job_runs` outbox columns/index, `ai_usage_ledger.attempt_number`, and converts all 20 PostgreSQL `json` columns to `jsonb` (`USING col::jsonb`), with full `downgrade()` restoration to `json` + column drops. SQLite keeps `JSON` via `JSONBType`.

---

## 5. Test Evidence (By Verification Tier)

| Tier | Command / Tool | Outcome | Scope & Boundaries |
|---|---|---|---|
| **Unit & Mocked Integration (`pytest`)** | `d:\CallSync\.venv\Scripts\pytest.exe -v` | **`38 passed in 33.50s`** | Covers Steps 1–3 + all remediation tests (`B1`–`B3`, `A`, `C`, `D`, `E1`–`E3`, `F1`–`F4`, Alembic roundtrip) using SQLite, Celery eager mode, `InMemoryStorageAdapter` / `httpx.MockTransport`, `FakeEmailAdapter`, fake async pubsub stream, and mocked Gemini SDK. |
| **SDK Schema Check (`google-genai 3.8.0`)** | `_transformers.t_schema(dummy_client._api_client, _GeminiCallAnalysisWireSchema)` | **PASS** (inside pytest) | Confirmed Developer API schema compatibility without `additionalProperties` error. |
| **Real PostgreSQL 18.0** | `pg_audit_test.py` (`PostgreSQL 18.0` on `127.0.0.1:54399`) | **PASS (`PG18_REMEDIATION_DATA_PRESERVE_SUCCESS`)** | Tested `0003` seed -> `upgrade head` (`0004`) -> verified `20` `jsonb` columns, `6` new `0004` columns, JSON data integrity -> `downgrade 0003` -> `downgrade base` -> `upgrade head`. |
| **Live Redis + Standalone Worker** | `check_worker_health(..., check_redis=True)` | **UNVERIFIED** (`redis: unreachable`) | No `redis-server`, `memurai`, or `docker` binary available on host. |
| **Live Supabase Storage / Hosted PG / Gemini / Brevo** | `.env` absent | **UNVERIFIED** | No live cloud credentials or pilot audio dataset in environment. |

---

## 6. Performance Measurements (`upload_bench.py`)

Measured on Windows Python 3.13.5 against `RecordingService` + disk-backed storage (`DiskBackedBenchStorage`, 5 MiB chunks, 0.05s simulated chunk latency in concurrency test):

| Workload | Before Remediation (`complete_tracemalloc_peak`) | After Remediation (`complete_tracemalloc_peak`) | After `complete_time` / RSS | Outcome |
|---|---|---|---|---|
| **10 MB WAV** (2 chunks) | `26.37 MiB` (2.64x) | **`6.88 MiB`** (0.69x) | `0.122 s` / `94.5 -> 93.7 MiB` | Passed |
| **50 MB WAV** (10 chunks) | `106.49 MiB` (2.13x) | **`6.37 MiB`** (0.13x) | `1.951 s` / `138.6 -> 95.1 MiB` | Passed |
| **100 MB WAV** (20 chunks) | `218.41 MiB` (2.18x) | **`6.43 MiB`** (0.06x) | `8.088 s` / `190.1 -> 95.9 MiB` | Passed |
| **Concurrent `4 x 25 MB`** | `200.43 MiB` | **`2.49 MiB`** | `0.746 s` elapsed / `95.4 -> 96.4 MiB` | All 4 `validation_pending` |
| **Duplicate 2x `/complete` Race** | `['err:ConflictError:...', 'ok:validation_pending']` | **`['ok:validation_pending', 'ok:validation_pending']`** | — | **100% Idempotent (`0` conflicts)** |
| **Interrupted Upload Cleanup** | `cleaned=1, leftover=0` | **`cleaned=1, leftover=0`** | — | Passed + Beat scheduled |

---

## 7. Remaining Risks & Unverified Integrations

1. **Live Google Gemini API (`CALLSYNC_GEMINI_API_KEY`):** Live responses from `gemini-3.5-transcribe` & `gemini-3.8-flash`, Files API upload/delete latency, long-audio Indian-accent transcription WER, and real cost metrics remain **UNVERIFIED**.
2. **Live Redis + Standalone Celery Worker Process (`CALLSYNC_REDIS_URL`):** Real multi-process queue dispatch, Celery Beat execution, crash/restart mid-task recovery, and Redis Pub/Sub SSE reconnect under load remain **UNVERIFIED**.
3. **Live Private Supabase Storage & Hosted PostgreSQL:** Real Supabase bucket private ACLs, streaming PUT latency, and `CREATE EXTENSION pg_trgm` permissions under Supabase DB roles remain **UNVERIFIED**.
4. **Live Brevo Transactional Email:** Remains **UNVERIFIED**.
5. **Diarization Limitation Note:** Calls >25 min segmented into overlapping batches cannot preserve global speaker IDs across batches without voice-embedding clustering (`speaker_attribution_reliable=False` is persisted transparently).
6. **Platform Disk Headroom:** Disk-spooled chunk assembly shifts memory pressure from RAM to `/tmp` disk (`~2x` active recording size temporarily during assembly); Render ephemeral `/tmp` capacity should be sized accordingly, and multi-replica API workers sharing `completing` state rely on PostgreSQL DB waits cleanly.

---

## 8. Final Recommendation

- **Verdict for Controlled Live Staging Verification:** **`CONDITIONAL PASS`** — All remediated software defects pass automated unit/mocked integration tests (`38 passed`), security regressions, upload memory targets, and real PostgreSQL 18 migrations (`0001`–`0004`).
- **Action Required Before Production Rollout or Step 4 Approval:** Provision staging credentials for Redis, Supabase PostgreSQL/Storage, Google Gemini, and Brevo, run the live verification checklist in [step3-testing-guide.md](file:///d:/CallSync/docs/testing/step3-testing-guide.md), and obtain **Product Owner sign-off** before starting Step 4 (Next.js / Android).
