# CallSync — Step 3 Production Readiness Audit Report

**Audit Date:** 2026-12-10  
**Scope:** Independent deep technical verification of Step 0, Step 1, Step 2, and Step 3 prior to live integration testing and Step 4 (Next.js / Android).  
**Mode:** Audit-first; no source code or database contracts were modified during this audit.

---

## 1. Executive Summary

While all 31 offline automated tests in `pytest` pass against SQLite, Celery eager mode, and mocked external adapters, this deep audit uncovered **multiple concrete architecture, security, concurrency, memory, and model-compatibility defects** alongside **unverified live runtime dependencies** (Redis + standalone Celery worker, Google Gemini API, Supabase PostgreSQL/Storage, and Brevo).

### Audit Area Verdict Summary

| Audit Domain | Verdict | Key Summary |
|---|---|---|
| Audit 1 — SRS 14-State Recording Lifecycle | **CONDITIONAL PASS** | All 14 SRS §9.3 states match `lifecycle.py` with `state_version` optimistic locking and audit logging; `FAILED -> QUEUED_FOR_PROCESSING` could theoretically re-queue a recording that failed during `DELETION_PENDING`, and concurrent `/complete` lacks session-level locking. |
| Audit 2 — Gemini Model & Audio Compatibility | **FAIL** | `gemini-3.7-flash` is deprecated (since Oct 8, 2026, rerouted to `gemini-3.8-flash`); `GeminiAIAdapter` only uses inline `types.Part.from_bytes` (capped at Gemini's ~20 MB inline limit) vs CallSync's 100 MB cap; `gemini-3.5-transcribe` diarization batch limit (30 min) conflicts with CallSync's 120-min limit; `gemini_timeout_seconds` is ignored in `GeminiAIAdapter`; live Gemini structured schema compatibility with `dict[str, ...]` is `UNVERIFIED`. |
| Audit 3 — Tenant Isolation & Storage Security | **FAIL** | Cross-tenant isolation (`404`/`403`) and suspended-token rejection (`403`) hold across tested endpoints; however, intra-tenant RBAC scope is bypassed on `GET /api/v1/recordings/jobs`, `POST /api/v1/recordings/jobs/{job_run_id}/replay`, `GET /api/v1/ai/usage`, and `GET /api/v1/events/stream`. |
| Audit 4 — Real PostgreSQL 18 Migrations | **CONDITIONAL PASS** | Tested against real PostgreSQL 18.0 (`upgrade head` -> schema/constraint checks -> `downgrade base` -> `upgrade head`): all 39 tables, `pg_trgm 1.6`, 4 GIN indexes, 43 composite FKs, and cross-tenant FK rejection passed. Drift found: `20` columns use `JSON` instead of `JSONB`, and `OrganizationMembership` ORM `__table_args__` omits `uq_memberships_org_id_id` created in `0002`. |
| Audit 5 — Redis & Celery Real Processes | **UNVERIFIED** (+ **FAIL** on durability gap) | No `redis-server`, `memurai`, or `docker` binary exists in this environment (`check_worker_health(..., check_redis=True)` returned `redis: unreachable`). Code inspection proved two durability/correctness defects: post-commit Redis dispatch failures strand `AsyncJobRun` permanently without outbox recovery, and `AIUsageLedger` keyed only by `job_run_id` drops successful retry token metrics after an initial failed attempt. |
| Audit 6 — Upload Memory & Concurrency | **FAIL** | Measured heap allocations in `complete_upload` hit **218.41 MiB** (`2.18x`) for a single 100 MB recording and **200.43 MiB** across 4 concurrent 25 MB uploads; `upload_chunk` has no chunk-size upper bound; duplicate concurrent `/complete` calls on the same session hit `409 ConflictError: Storage object already exists.` instead of idempotent success. |

**Overall Step 3 Production Readiness Verdict:** **`FAIL — Defects prevent readiness.`**  
Step 3 must remediate the High/Medium findings in Section 11 and execute live PostgreSQL/Redis/Storage/Gemini pilot verification before production or Step 4 launch.

---

## 2. Audit Scope and Methodology

1. **Governance & Design Inspection:** Reviewed `AGENTS.md`, `docs/CallSync_SRS_Consolidated_Final.md` (§9.3, §11, §12), `docs/architecture/CallSync_TDD_v0.1.md`, and `docs/adr/ADR-006-gemini-ai-provider-and-models.md`.
2. **Code & Migration Inspection:** Audited `backend/modules/recording/`, `backend/modules/workflow_jobs/`, `backend/modules/ai_orchestration/`, `backend/modules/review/`, `backend/modules/analytics/`, `backend/platform/authorization/permissions.py`, `apps/api/src/`, `apps/worker/src/`, and `backend/migrations/versions/0001`–`0003`.
3. **Official Gemini Docs & Installed SDK Inspection:** Verified `google-genai==3.8.0` runtime classes (`types.GenerateContentConfig`, `types.AudioTranscriptionConfig`, `types.HttpOptions`) and cross-checked `ai.google.dev` documentation via `search_web`.
4. **Live Negative Security Tests:** Executed a multi-tenant / multi-role script exercising cross-tenant upload/replay/SSE spoofing, intra-org scope boundaries (`Employee`, `Supervisor`), and suspended-member token reuse.
5. **Real PostgreSQL 18 Verification:** Initialized and started a disposable local PostgreSQL 18 cluster (`C:\Program Files\PostgreSQL\18\bin`), executed `alembic upgrade head`, verified `pg_trgm`, GIN indexes, composite FKs, transaction rollback, `alembic downgrade base`, and re-`upgrade head`.
6. **Upload Memory & Concurrency Benchmarking:** Benchmarked `RecordingService` across 10 MB, 50 MB, and 100 MB recordings, 4 simultaneous 25 MB completions, concurrent duplicate session completion race conditions, and abandoned upload cleanup using `tracemalloc` and Windows `GetProcessMemoryInfo`.

---

## 3. SRS 14-State Lifecycle Verification

### 3.1 SRS-to-Code State Comparison Table

| # | SRS §9.3 State | Code Enum (`RecordingLifecycleState`) | Match |
|---|---|---|---|
| 1 | Selected or created locally | `selected_locally` | Exact |
| 2 | Upload pending | `upload_pending` | Exact |
| 3 | Uploading | `uploading` | Exact |
| 4 | Uploaded | `uploaded` | Exact |
| 5 | Validation pending | `validation_pending` | Exact |
| 6 | Validated | `validated` | Exact |
| 7 | Queued for processing | `queued_for_processing` | Exact |
| 8 | Processing | `processing` | Exact |
| 9 | AI processing completed | `ai_processing_completed` | Exact |
| 10 | Awaiting review, where review is required | `awaiting_review` | Exact |
| 11 | Reviewed or corrected | `reviewed_or_corrected` | Exact |
| 12 | Failed, with a recoverable or terminal reason | `failed` | Exact |
| 13 | Deletion pending | `deletion_pending` | Exact |
| 14 | Deleted or retention-expired | `deleted` | Exact |

### 3.2 Complete Transition Matrix (`ALLOWED_TRANSITIONS`)

Source: `backend/modules/recording/domain/lifecycle.py`

| From State | Allowed Next States |
|---|---|
| `selected_locally` | `upload_pending`, `failed`, `deletion_pending` |
| `upload_pending` | `uploading`, `failed`, `deletion_pending` |
| `uploading` | `uploaded`, `failed` |
| `uploaded` | `validation_pending`, `failed`, `deletion_pending` |
| `validation_pending` | `validated`, `failed`, `deletion_pending` |
| `validated` | `queued_for_processing`, `failed`, `deletion_pending` |
| `queued_for_processing` | `processing`, `failed`, `deletion_pending` |
| `processing` | `ai_processing_completed`, `failed` |
| `ai_processing_completed` | `awaiting_review`, `reviewed_or_corrected`, `queued_for_processing`, `deletion_pending` |
| `awaiting_review` | `reviewed_or_corrected`, `queued_for_processing`, `deletion_pending` |
| `reviewed_or_corrected` | `reviewed_or_corrected`, `queued_for_processing`, `deletion_pending` |
| `failed` | `upload_pending`, `validation_pending`, `queued_for_processing`, `deletion_pending` |
| `deletion_pending` | `deleted`, `failed` |
| `deleted` | *(Terminal — none)* |

All unlisted pairs raise `ConflictError` in `validate_transition()`.

### 3.3 Missing / Risky Transitions, Concurrency & Recovery Findings

1. **Deletion-Failure Recovery Ambiguity (`failed`):** `DELETION_PENDING -> FAILED` is permitted when deletion fails, while `FAILED -> QUEUED_FOR_PROCESSING` is also permitted globally. An AI replay (`POST /jobs/{id}/replay`) on a recording that failed during deletion would not be blocked by `ALLOWED_TRANSITIONS` alone unless checked against `job_type` / deletion state.
2. **State Version Optimistic Locking:** `RecordingService.transition_state()` executes `UPDATE recordings SET ..., state_version = state_version + 1 WHERE id = :id AND organization_id = :org AND state_version = :expected` and raises `ConflictError` on `rowcount != 1`. Every state transition writes `RecordingStateHistory` and `AuditService` (`recording.state_changed`).
3. **Upload Session State Bypass:** `RecordingUploadSession.status` (`initiated -> in_progress -> completed | expired | abandoned`) is mutated directly on ORM attributes without optimistic locking (`complete_upload()`), causing concurrent completion races (Section 8).
4. **Database Direct-Update Guardrail:** No PostgreSQL `CHECK` constraint or trigger blocks raw out-of-band SQL mutations to `recordings.lifecycle_state`; enforcement relies on ORM service discipline.
5. **Legal Hold:** Confirmed `legal_hold=True` causes `request_deletion()` and `execute_deletion()` to transition `DeletionRequest.status` to `held` without touching storage or derived AI tables; however, there is no API endpoint yet to toggle `legal_hold`.

**Audit 1 Verdict:** **CONDITIONAL PASS**

---

## 4. Gemini Model Availability and Audio Compatibility

Checked against `backend/modules/ai_orchestration/adapters/gemini_adapter.py`, `backend/platform/config/settings.py`, `apps/api/.env.example`, installed `google-genai==3.8.0`, and official `ai.google.dev` documentation. (No `CALLSYNC_GEMINI_API_KEY` was present for live API probing.)

### 4.1 Model Compatibility Matrix

| Check | Configured Value | Verified Value | Result |
|---|---|---|---|
| SDK package | `google-genai` (`3.8.0`) | Installed `3.8.0`; supports `client.models.generate_content`, `client.files`, `client.interactions`, `GenerateContentConfig`, `AudioTranscriptionConfig`, `HttpOptions` | **PASS** (API usage has gaps below) |
| Transcription model ID | `gemini-3.5-transcribe` | Active dedicated STT model (`ai.google.dev`); live account quota/enablement cannot be tested without API key | **UNVERIFIED (Live)** / Doc-confirmed |
| Analysis model ID | `gemini-3.7-flash` | **Deprecated as of Oct 8, 2026** per `ai.google.dev` deprecation docs; removed from AI Studio selector; silently reroutes to `gemini-3.8-flash` | **FAIL (Deprecated default)** |
| Transcription request path | `client.models.generate_content` with `types.Part.from_bytes` inline | Inline request limit is **20 MB** total payload; files >20 MB require Gemini **Files API** (`client.files.upload()`, up to 2 GB). Also `gemini-3.5-transcribe` docs primarily show `interactions.create` or `AudioTranscriptionConfig` | **FAIL (>20 MB incompatible)** |
| Max recording size vs inline | `CALLSYNC_MAX_RECORDING_SIZE_BYTES = 104857600` (100 MB) | Inline `Part.from_bytes` fails above 20 MB (~5x mismatch) | **FAIL** |
| Max duration vs diarization limit | `CALLSYNC_MAX_RECORDING_DURATION_MS = 7200000` (120 min) | Official `gemini-3.5-transcribe` docs state batch diarization / word-timestamp processing caps around **30 minutes** | **FAIL (Policy/Model mismatch)** |
| Supported audio MIME types | `mp3`, `wav`, `mp4`/`m4a`, `aac`, `ogg`, `webm`, `flac` | `ai.google.dev` documents `audio/wav`, `audio/mp3`/`mpeg`, `audio/aac`, `audio/m4a`, `audio/mp4`, `audio/ogg`, `audio/flac`, `audio/webm` | **PASS** (pending `.opus` / OEM M4A pilot checks) |
| Speaker attribution / diarization | System prompt asks for `speaker_attribution_reliable` + `segments[].speaker_label` | `google-genai 3.8.0` exposes `types.AudioTranscriptionConfig`; `GeminiAIAdapter` does **not** pass `audio_transcription_config`, relying purely on prompt text; live diarization accuracy unverified | **CONDITIONAL / UNVERIFIED** |
| Structured output schemas | `response_schema=TranscriptOutputSchema`, `CallAnalysisOutputSchema` | `CallAnalysisOutputSchema` contains `dict[str, ExtractedFieldSchema]` and `dict[str, str]` (`additionalProperties`), which some Gemini structured-output validators reject in strict mode | **UNVERIFIED (Live)** |
| Usage metadata | Reads `response.usage_metadata` (`prompt_token_count`, `candidates_token_count`); defaults to `None` | Supported in `google-genai`; never fabricated when missing | **PASS** |
| HTTP timeout handling | `gemini_timeout_seconds = 60.0` in `Settings` | `GeminiAIAdapter.__init__` / `_get_client()` ignores `gemini_timeout_seconds` and never passes `HttpOptions(timeout=...)` | **FAIL** |
| Indian-language / code-mixing | `en-IN` / multilingual prompt hint | `gemini-3.5-transcribe` docs claim 85+ languages & code-mixing; empirical Indian-language WER is unverified without audio pilot | **UNVERIFIED (Pilot)** |

### 4.2 Recommended Safe Configuration

1. Update default `CALLSYNC_GEMINI_ANALYSIS_MODEL` from deprecated `gemini-3.7-flash` to `gemini-3.8-flash` (or `gemini-3.5-flash-lite` for cost-tiered runs) after owner sign-off (`ADR-006`).
2. Add Gemini Files API support (`client.files.upload()` + cleanup delete) inside `GeminiAIAdapter` whenever audio payload exceeds ~15–18 MB, or reduce inline cap to match 20 MB until Files API support lands.
3. Align `CALLSYNC_MAX_RECORDING_DURATION_MS` to 1,800,000 ms (30 min) if using `gemini-3.5-transcribe` diarization, or explicitly chunk >30 min audio.
4. Wire `settings.gemini_timeout_seconds` into `genai.Client(http_options=types.HttpOptions(timeout=...))`.

---

## 5. Tenant Isolation and Storage Security

### 5.1 Negative Security Verification Results

Executed standalone probe (`audit3_neg_checks.py`) and existing isolation suite (`tests/tenant-isolation/`):

| Test Scenario | Command / Probe | Observed Result | Verdict |
|---|---|---|---|
| Org A -> Org B chunk upload (`PUT /upload-sessions/{id}/chunks/0`) | `audit3_neg_checks.py` | HTTP `404` | **PASS** |
| Org A -> Org B upload complete (`POST /upload-sessions/{id}/complete`) | `audit3_neg_checks.py` | HTTP `404` | **PASS** |
| Org A -> Org B job replay (`POST /recordings/jobs/{id}/replay`) | `audit3_neg_checks.py` | HTTP `404` | **PASS** |
| Org A -> Org B SSE header spoof (`X-Organization-ID: org_b`) | `audit3_neg_checks.py` | HTTP `403` | **PASS** |
| Suspended employee reuses previously issued JWT (`GET /recordings`) | `audit3_neg_checks.py` | HTTP `403` | **PASS** |
| Emp 2 (`scope="assigned"`) lists Emp 1's jobs (`GET /recordings/jobs`) | `audit3_neg_checks.py` | HTTP `200`, returned Emp 1's job (`count=1`) | **FAIL (High)** |
| Emp 2 (`scope="assigned"`) replays Emp 1's job (`POST /recordings/jobs/{id}/replay`) | `audit3_neg_checks.py` | HTTP `200`, re-executed Emp 1's pipeline | **FAIL (High)** |
| Supervisor (`scope="team"`) views all org `AIUsageLedger` (`GET /ai/usage`) | `audit3_neg_checks.py` | HTTP `200`, returned all `3` org rows (`count=3`) | **FAIL (Medium)** |

### 5.2 Storage Security Verification

- Backend enforces private buckets and generates tenant-scoped object keys (`orgs/{organization_id}/recordings/{rec_id}/audio{ext}`); client-supplied paths are ignored.
- `SupabaseStorageAdapter` sends `x-upsert: false`, requests signed download URLs with bounded TTL (`300s`), raises `DependencyError` without exposing `service_role_key` (verified offline via `httpx.MockTransport`), and never sends keys to clients.
- Live Supabase bucket ACL/RLS configuration cannot be verified offline (`UNVERIFIED` live).

---

## 6. PostgreSQL Migration Verification

Executed against a **real local PostgreSQL 18.0 instance** (`127.0.0.1:54399`, `postgresql+psycopg://postgres@127.0.0.1:54399/callsync_audit`):

```text
[1/7] initdb at C:\Users\bores\AppData\Local\Temp\callsync_pg18_owh8ideo\pgdata
[2/7] starting PostgreSQL 18 on 127.0.0.1:54399
[3/7] alembic upgrade head -> ok (0001_step1_core -> 0002_step2_org_crm -> 0003_step3_rec_ai_review)
[4/7] pg_trgm extension: [('pg_trgm', '1.6')]
Total tables (39): all 38 application tables + alembic_version
GIN indexes (4): ix_crm_accounts_name_trgm, ix_crm_contacts_name_trgm, ix_crm_leads_name_trgm, ix_crm_opps_title_trgm
JSON columns count=20, JSONB columns count=0
Composite tenant FKs (43), Unique constraints (82)
Cross-tenant composite FK rejected by PostgreSQL: IntegrityError
Transaction rollback verified cleanly (0 recordings).
[5/7] alembic downgrade base -> Remaining tables after downgrade base: []
[6/7] alembic upgrade head -> ok
POSTGRESQL_AUDIT_SUCCESS
```

### PostgreSQL Schema & Migration Findings

1. **`JSON` vs `JSONB` (Medium):** All 20 structured JSON columns across Steps 1–3 (`custom_fields_json`, `terminology_json`, `extracted_fields_json`, etc.) map to PostgreSQL `json` rather than `jsonb` (`JSONB columns count=0`).
2. **`OrganizationMembership` Model vs Migration Drift (Medium):** Migration `0002` adds `uq_memberships_org_id_id` on `organization_memberships(organization_id, id)` via `batch_alter_table`, but `OrganizationMembership.__table_args__` in `backend/modules/identity_access/domain/models.py` lacks that `UniqueConstraint`. Consequently `Base.metadata.create_all()` fails with a foreign key mismatch against `recordings` unless Alembic is used.
3. **Supabase `pg_trgm` Schema Assumption (Low):** Migration `0002` runs `CREATE EXTENSION IF NOT EXISTS pg_trgm` unqualified; on managed Supabase PostgreSQL, extensions often live in the `extensions` schema and may require pre-enabling or search-path awareness.
4. **Live Hosted Supabase PostgreSQL:** Not verified (local PostgreSQL 18 used instead).

---

## 7. Redis and Celery Real-Process Verification

### 7.1 Environment Probe

- Checked `redis-server`, `memurai`, `docker`: **none installed** on host.
- Executed `check_worker_health(get_settings(), check_redis=True)` -> `{'status': 'degraded', 'database': 'unreachable', 'redis': 'unreachable'}`.
- Because no live Redis broker or separate Celery worker process is available here, true async broker delivery, `SIGINT`/`SIGTERM` shutdown, broker reconnect, and live SSE multi-worker Pub/Sub remain **`UNVERIFIED`**.

### 7.2 Delivery Semantics & Architectural Inspection

- **Delivery Guarantee:** Celery configures `task_acks_late=True`, `task_reject_on_worker_lost=True`, and `worker_prefetch_multiplier=1` (`apps/worker/src/celery_app.py`), providing **at-least-once** (not exactly-once) execution. Duplicate delivery is mitigated via `AsyncJobRun` (`status == "completed"` short-circuit), unique `(organization_id, idempotency_key)` constraints on `AsyncJobRun` and `AIUsageLedger`, `AIInsight.job_run_id`, and `Recording.state_version`.
- **Transactional Outbox / Broker Outage Gap (High):** `WorkflowJobService.enqueue_recording_pipeline()` commits `AsyncJobRun(status="queued", celery_task_id=None)` first, then calls `apply_async()`. If Redis is unavailable during `apply_async()`, `/complete` raises HTTP 500 while leaving `RecordingUploadSession` `"completed"` and `Recording` stuck in `"validation_pending"`. Retrying `/complete` returns the pre-existing `queued` `AsyncJobRun` without re-dispatching (`if existing is not None: return existing`), and no outbox reconciliation sweeper exists to dispatch orphaned `queued` jobs (`celery_task_id IS NULL`).
- **Retry Usage Accounting Bug (Medium):** `AIOrchestrationService._record_usage()` keys `stt_idem` by `f"usage:{job_run_id}:transcription"` only. If Attempt 1 raises `RateLimitError`, it commits `AIUsageLedger(status="failed", input_tokens=None)`; when Celery retries Attempt 2 under the same `job_run_id` and succeeds, `_record_usage` sees the existing row and silently skips saving token usage (`status="completed"`, `input_tokens`, `output_tokens`).
- **SSE Idle Drop & Multi-Tenant Channel Scope (Medium):** `apps/api/src/routes/events.py` opens a per-connection `aioredis.from_url` subscription on `org:{organization_id}:events` with no periodic SSE heartbeat comments (`: keepalive\n\n`) and broadcasts all org recording job events to every `recordings:read` user in that org regardless of `self`/`assigned` role scope.

---

## 8. Upload Memory and Concurrency Analysis

### 8.1 Measured Benchmark Results (`upload_bench.py`)

Measured locally using disk-backed storage (`DiskBackedBenchStorage`) so `tracemalloc` reflects only `RecordingService` memory allocations (5 MiB chunks; 100 MB cap per `Settings.max_recording_size_bytes`):

| Scenario | Complete Time | Total Time | Process CPU | `complete_upload` Peak `tracemalloc` | RSS Before -> After | Outcome |
|---|---|---|---|---|---|---|
| 10 MB WAV (`2` chunks) | `0.083 s` | `0.215 s` | `0.188 s` | **26.37 MiB** (2.64x) | `94.4 -> 92.8 MiB` | Passed |
| 50 MB WAV (`10` chunks) | `0.348 s` | `0.594 s` | `0.453 s` | **106.49 MiB** (2.13x) | `137.8 -> 94.1 MiB` | Passed |
| 100 MB WAV (`20` chunks) | `0.744 s` | `1.177 s` | `1.000 s` | **218.41 MiB** (2.18x) | `188.1 -> 94.8 MiB` | Passed |
| Concurrent `4 x 25 MB` (0.05s storage delay/chunk) | — | `1.243 s` | — | **200.43 MiB** | `94.7 -> 95.5 MiB` | All 4 `validation_pending` |
| Race: `2x complete` on SAME 10 MB session | — | — | — | — | — | **1 succeeded, 1 failed (`ConflictError: Storage object already exists.`)** |
| Interrupted upload cleanup (`expires_at < now`) | — | — | — | — | — | `cleaned_sessions=1`, `leftover_chunk_files=0` |

### 8.2 Architecture & Memory Findings

1. **Double Full-File Buffering in RAM:** `complete_upload()` builds `assembled = bytearray()` (~100 MiB) and then `raw_bytes = bytes(assembled)` (~another 100 MiB) simultaneously -> **218.41 MiB** peak Python allocation for one 100 MB recording. Three concurrent 100 MB completions exceed a standard 512 MiB Render web container.
2. **Duplicate Full-File Download in Worker:** `process_recording` calls `validate_recording_object` (`download_bytes` -> 100 MiB) and then `AIOrchestrationService.process_recording` calls `download_bytes` a second time (100 MiB) + sends inline bytes.
3. **Unbounded Chunk Body Size:** `PUT /upload-sessions/{session_id}/chunks/{chunk_index}` executes `raw = await request.body()` with no byte-size check before or inside `upload_chunk()` (`chunk_size_bytes` from `upload_session` is never enforced per chunk).
4. **No Scheduled Cleanup Runner:** `cleanup_abandoned_uploads()` works on disk chunks when invoked, but no Celery Beat / periodic worker task invokes it automatically.

**Smallest Safe Architectural Improvement:**
- Stream chunks to a temporary disk file (`tempfile.SpooledTemporaryFile` or disk-backed `NamedTemporaryFile`), compute SHA-256 incrementally (`hashlib.file_digest`), upload via file stream (`httpx` content iterator) instead of holding `bytearray` + `bytes` in RAM, enforce per-chunk size `<= upload_session.chunk_size_bytes` via `Content-Length` / streaming cap, and atomically claim `"completing"` state on `RecordingUploadSession` before assembly. Pass validated audio bytes/temp path once from `validate_recording_object` to `GeminiAIAdapter` (using `client.files.upload` for >15–20 MB files).

---

## 9. Security Findings

| ID | Severity | Affected File / Module | Evidence & Reproduction | Impact | Recommended Fix | Owner Approval |
|---|---|---|---|---|---|---|
| **SEC-01** | **High** | `apps/api/src/routes/recordings.py` (`list_recording_jobs`, `replay_job`), `backend/modules/workflow_jobs/application/service.py` | Verified in `audit3_neg_checks.py`: Org A Employee 2 (`scope="assigned"`) received `200` with Emp 1's job (`count=1`) and replayed Emp 1's job (`200`). | Horizontal privilege escalation within tenant: any employee with `recordings:upload`/`read` can view failure metadata and trigger AI/deletion job replays for coworkers. | Enforce `RecordingService._assert_visible` / `_apply_scope` (joined on `Recording`) inside job list & `replay_job` (or restrict replay permission). | **No** (implements existing SRS RBAC scope rule) |
| **SEC-02** | **Medium** | `apps/api/src/routes/review.py` (`list_ai_usage`) | Verified in `audit3_neg_checks.py`: Team-scoped `Supervisor` calling `GET /api/v1/ai/usage` received all `3` org-wide usage rows (`200`). Route checks `analytics:read` instead of org-admin scope. | Intra-tenant disclosure of organization-wide AI token consumption and errors to non-organization-scoped roles. | Require `actor.scope == "organization"` or scope `AIUsageLedger` query by recordings visible to `actor`. | **Yes** (if adding dedicated `ai:usage:read` permission) |
| **SEC-03** | **Medium** | `apps/api/src/routes/events.py` (`stream_org_events`) & `workflow_jobs` SSE publisher | Code inspection: subscribes every `recordings:read` user to `org:{organization_id}:events` carrying all `recording_id`, `job_run_id`, and `error_code` events across the tenant. | Intra-tenant metadata disclosure of coworkers' recording activity and job errors via SSE. | Restrict SSE stream to authorized scope or omit unauthorized recording events/scope channels per user or require `organization` scope for org-wide stream. | **No** (scoped event filtering preserves SRS RBAC) |
| **SEC-04** | **Medium** | `apps/api/src/routes/recordings.py` (`upload_chunk`), `backend/modules/recording/application/service.py` | Code inspection: `await request.body()` and `upload_chunk()` do not enforce `len(chunk_bytes) <= upload_session.chunk_size_bytes` or `max_recording_size_bytes`. | Authenticated uploader (`recordings:upload`) can send oversized chunk bodies (memory exhaustion / DoS). | Validate `Content-Length` and incremental body read cap `<= upload_session.chunk_size_bytes` before buffering; enforce limit in `upload_chunk()`. | **No** |
| **SEC-05** | **Informational** | `apps/api/tests/conftest.py`, `backend/platform/logging` | Observed in `audit3_neg_checks.py`: `celery.app.trace` log emits `"organization_id": null` after task contextvars reset in `tasks.py`. | Minor log-correlation gap on Celery completion lines (no secret exposure). | Set/clear correlation fields or bind task-level filter before trace completion if centralized log aggregation requires it. | **No** |

---

## 10. Performance & Reliability Findings

| ID | Severity | Affected File / Module | Evidence & Reproduction | Impact | Recommended Fix | Owner Approval |
|---|---|---|---|---|---|---|
| **PERF-01** | **High** | `backend/modules/recording/application/service.py` (`complete_upload`) | Measured in `upload_bench.py`: 100 MB WAV allocates **218.41 MiB** peak `tracemalloc` (`bytearray` + `bytes`); `4x25 MB` hits **200.43 MiB**. | High OOM risk on 512 MiB Render web containers under even 2–3 concurrent medium/large uploads. | Stream chunks to temp disk file (`SpooledTemporaryFile`), compute SHA-256 incrementally, and stream upload to Supabase Storage. | **No** |
| **PERF-02** | **High** | `backend/modules/ai_orchestration/adapters/gemini_adapter.py` | Code inspection + `ai.google.dev` docs: `transcribe_audio()` only uses `types.Part.from_bytes` inline (20 MB limit) while `Settings.max_recording_size_bytes` is 100 MB; ignores `gemini_timeout_seconds`. | All recordings >20 MB fail at Gemini STT; hung Gemini HTTP calls lack explicit client timeout. | Pass `HttpOptions(timeout=...)` and use `client.files.upload()` (with post-call file delete) above ~15–18 MB. | **No** (aligns adapter with confirmed Gemini SDK + SRS) |
| **PERF-03** | **High** | `backend/modules/ai_orchestration/`, `backend/platform/config/settings.py` | Official Google AI Studio deprecation docs: `gemini-3.7-flash` deprecated Oct 8, 2026 (reroutes to `gemini-3.8-flash`); `gemini-3.5-transcribe` batch diarization capped at ~30 min vs CallSync 120-min setting. | Stale default model string and undocumented 30-min vs 120-min duration mismatch. | Switch default analysis model to `gemini-3.8-flash` (per `ADR-006`) and align audio duration limit or chunk audio >30 min. | **Yes** (`ADR-006` / pilot model & limit approval) |
| **PERF-04** | **High** | `backend/modules/workflow_jobs/application/service.py` (`enqueue_recording_pipeline`) | Code inspection: commits `AsyncJobRun(status="queued")` before `apply_async()`. If broker fails, retrying `/complete` hits `if existing is not None: return existing` without re-dispatching. | Transient Redis outage leaves `AsyncJobRun` permanently stuck in `queued` with `celery_task_id=None`. | Re-dispatch when `existing.status == "queued"` and `celery_task_id is None`, plus add periodic Celery outbox reconciliation task. | **No** |
| **PERF-05** | **Medium** | `backend/modules/recording/application/service.py` (`complete_upload`) | Measured in `upload_bench.py` (`RACE 2x complete SAME session`): 1 succeeded (`validation_pending`), 1 raised `ConflictError: Storage object already exists.`. | Concurrent client retries on `/complete` return 409/502 errors instead of idempotent 200 completion. | Atomically claim `RecordingUploadSession.status = "completing"` via conditional SQL `UPDATE` (`WHERE status IN ('initiated', 'in_progress')`). | **No** |
| **PERF-06** | **Medium** | `backend/modules/ai_orchestration/application/service.py` (`_record_usage`) | Code inspection: `stt_idem = f"usage:{job_run_id}:transcription"` writes `status="failed"` on retryable failure, preventing later successful retry from recording tokens. | Loss of token accounting on retried jobs that initially hit `RateLimitError`/`DependencyError`. | Include `attempt` in usage idempotency key or update/upsert failed row when retry succeeds (without double-counting). | **No** |
| **PERF-07** | **Medium** | `backend/migrations/versions/0001..0003`, ORM models | Real PostgreSQL 18 inspection: `JSON` (`20` columns) instead of `JSONB` (`0` columns); `OrganizationMembership` model missing `uq_memberships_org_id_id` added by migration `0002`. | Suboptimal PostgreSQL JSON storage/indexing and `Base.metadata.create_all()` FK mismatch. | Align `OrganizationMembership.__table_args__` with `uq_memberships_org_id_id`; migrate JSON columns to `JSONB` on Postgres (`with_variant`). | **Yes** (new Alembic migration for JSON -> JSONB) |
| **PERF-08** | **Low** | `backend/modules/recording/domain/lifecycle.py`, `apps/worker/src/celery_app.py`, `apps/api/src/routes/events.py` | Code inspection: `cleanup_abandoned_uploads()` has no Beat schedule; SSE stream has no keepalive heartbeat; `validate_recording_object` + `process_recording` download the full file twice; deletion-failed `FAILED` state shares `QUEUED_FOR_PROCESSING` transition path. | Operational waste and proxy idle disconnects; edge-case replay confusion on deletion failures. | Add Celery Beat schedules (outbox sweeper + abandoned upload cleanup), SSE keepalive pings, single-read audio handoff, and separate `deletion_failed` / job-type replay guard. | **No** |

---

## 11. Required Fixes (Prioritized)

1. **[MUST FIX BEFORE PILOT — SEC-01 / SEC-02 / SEC-03]** Enforce intra-tenant RBAC visibility on `/recordings/jobs`, `/recordings/jobs/{id}/replay`, `/ai/usage`, and SSE job event filtering (owner approval needed only if adding new `ai:usage:read` permission).
2. **[MUST FIX BEFORE PILOT — PERF-03 / PERF-02]** Update `CALLSYNC_GEMINI_ANALYSIS_MODEL` (`gemini-3.8-flash` / `gemini-3.5-flash-lite` — owner `ADR-006` sign-off), implement Gemini Files API (`client.files.upload`) for >18 MB audio, wire `HttpOptions(timeout=...)`, pass `AudioTranscriptionConfig`, and reconcile 30-min diarization vs 120-min limit.
3. **[MUST FIX BEFORE PILOT — PERF-04 / PERF-06]** Fix `WorkflowJobService` retry-dispatch when `celery_task_id IS NULL` + add outbox reconciliation task, and fix `AIUsageLedger` retry token overwrite gap.
4. **[MUST FIX BEFORE PILOT — PERF-01 / PERF-05 / SEC-04]** Enforce per-chunk payload cap, atomic session `"completing"` claim lock to make concurrent `/complete` idempotent, and disk-spooled streaming assembly to avoid `2.18x` RAM spikes.
5. **[RECOMMENDED — PERF-07]** Sync `OrganizationMembership.__table_args__` with `0002` immediately (no DB change), and schedule a reviewed migration (`0004`) if switching `JSON` -> `JSONB` (owner approval for schema change).

---

## 12. Unverified Items and External Dependencies

Because no live cloud credentials, Redis server, or audio pilot dataset are configured in this workspace, the following remain **`UNVERIFIED`** until live environment access is supplied:

1. **Live Google Gemini API (`CALLSYNC_GEMINI_API_KEY`):** Live responses from `gemini-3.5-transcribe` & `gemini-3.8-flash`, `response_schema=CallAnalysisOutputSchema` acceptance with `dict[...]` (`additionalProperties`), Indian-language (`en-IN`/Hindi/regional) diarization accuracy, and real cost/latency benchmarks.
2. **Live Redis + Standalone Celery Worker (`CALLSYNC_REDIS_URL`):** Real multi-process broker dispatch, worker crash/SIGKILL recovery, exponential backoff timing in non-eager Celery, Redis outage reconnection, and live SSE Redis Pub/Sub throughput.
3. **Live Private Supabase Storage (`CALLSYNC_SUPABASE_URL`, `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY`):** Bucket private-access policy enforcement, CORS/TLS behavior, max single-PUT object limits vs TUS/multipart endpoints, and real signed-URL latency.
4. **Live Hosted Supabase PostgreSQL:** Permissions for `CREATE EXTENSION pg_trgm` under non-superuser Supabase roles (`extensions` schema vs `public`).
5. **Live Brevo Transactional Email:** Sandbox/production API delivery and webhook/bounce handling.

---

## 13. Step 3 Production Readiness Verdict

**Verdict: `FAIL` — Defects prevent readiness.**

### Basis for Verdict
While Step 3's core modular design, 14-state SRS alignment, PostgreSQL 18 schema migration mechanics, and cross-tenant boundaries (`404`/`403`) provide a solid foundation, production readiness is currently blocked by:
1. Verified intra-tenant privilege escalation on `/recordings/jobs/{id}/replay` (`SEC-01`) and scope leakage on `/recordings/jobs` & `/ai/usage` (`SEC-02`);
2. Deprecated default Gemini model (`gemini-3.7-flash`), 20 MB inline audio failure cliff vs 100 MB setting, ignored timeout setting, and 30-min vs 120-min duration mismatch (`PERF-02`, `PERF-03`);
3. Verified concurrent `/complete` `409` failure race (`PERF-05`) and `218.41 MiB` RAM spike per 100 MB upload (`PERF-01`);
4. Post-commit Redis outage job stranding (`PERF-04`) and `UNVERIFIED` live Redis/Celery/Supabase Storage/Gemini execution.

*(Confirmed: Step 4 Next.js / Android remains untouched — `apps/web/` and `apps/android/` contain only `.gitkeep`.)*

---

## 14. Post-Audit Remediation Status (Added 2026-12-10)

All original Sections 1–13 above are preserved unchanged for audit lineage. Every code/schema finding approved under [step3-production-readiness-remediation-prompt.md](file:///d:/CallSync/prompt/step3-production-readiness-remediation-prompt.md) has now been implemented and verified offline and on local PostgreSQL 18; see [CallSync_Step3_Remediation_Report.md](file:///d:/CallSync/docs/reports/CallSync_Step3_Remediation_Report.md) for complete evidence.

| Finding ID | Original Status | Remediation Status | Verification Evidence | Changed Files |
|---|---|---|---|---|
| **SEC-01** | **FAIL (High)** | **REMEDIATED (Offline Verified)** | `test_remediation_intra_tenant_job_usage_and_sse_scope_isolation` confirms Employee 2 receives `[]` on `/jobs` and `403` on `/jobs/{id}` and `/jobs/{id}/replay`. | [workflow_jobs/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py), [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py) |
| **SEC-02** | **FAIL (Medium)** | **REMEDIATED (Offline Verified)** | Team-scoped Supervisor calling `GET /api/v1/ai/usage` receives only Team Alpha recordings (`0` Team Beta leakage) using existing `analytics:read` permission. | [ai_orchestration/service.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/service.py), [review.py](file:///d:/CallSync/apps/api/src/routes/review.py) |
| **SEC-03** | **FAIL (Medium)** | **REMEDIATED (Offline Verified)** | `authorize_and_filter_sse_event` filters events per subscriber scope and closes stream with `SubscriberRevokedError` on suspension; idle keepalive added. | [events.py](file:///d:/CallSync/apps/api/src/routes/events.py) |
| **SEC-04** | **FAIL (Medium)** | **REMEDIATED (Offline Verified)** | `CALLSYNC_MAX_CHUNK_SIZE_BYTES` (10 MiB) enforced via streaming body cap in `upload_chunk` and `RecordingService`. Verified 422 rejection in `test_oversized_chunk_rejected_and_concurrent_completion_idempotent`. | [settings.py](file:///d:/CallSync/backend/platform/config/settings.py), [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py), [recording/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py) |
| **PERF-01** | **FAIL (High)** | **REMEDIATED (Measured 34x–80x Heap Reduction)** | Temp-disk streaming assembly + `StoragePort.upload_file`/`download_to_file` reduced 100 MB `complete_upload` `tracemalloc` peak from `218.41 MiB` to **`6.43 MiB`** (`4 x 25 MB` concurrent from `200.43 MiB` to **`2.49 MiB`**). | [storage.py](file:///d:/CallSync/backend/modules/recording/ports/storage.py), [supabase_storage.py](file:///d:/CallSync/backend/modules/recording/adapters/supabase_storage.py), [recording/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py) |
| **PERF-02** | **FAIL (High)** | **REMEDIATED (Offline / SDK Verified)** | Added `client.files.upload` + `delete` cleanup above `18 MB`, passed `HttpOptions(timeout=ms)`, mapped timeouts to `AI_PROVIDER_TIMEOUT`, and fixed `_GeminiCallAnalysisWireSchema` (zero `additionalProperties` error in `google-genai 3.8.0`). | [gemini_adapter.py](file:///d:/CallSync/backend/modules/ai_orchestration/adapters/gemini_adapter.py) |
| **PERF-03** | **FAIL (High)** | **REMEDIATED (Docs + Segmentation)** | Updated analysis default to `gemini-3.8-flash` (`ai.google.dev` + `ADR-006`); preserved 120-min max duration with overlapping WAV/ffmpeg segmentation in [segmentation.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/segmentation.py) + partial-failure abort test. | [settings.py](file:///d:/CallSync/backend/platform/config/settings.py), [segmentation.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/segmentation.py), [ADR-006](file:///d:/CallSync/docs/adr/ADR-006-gemini-ai-provider-and-models.md) |
| **PERF-04** | **FAIL (High)** | **REMEDIATED (Offline Verified)** | Added outbox tracking (`dispatch_status`, `dispatch_attempts`, `last_dispatch_error`, `dispatched_at`) on `AsyncJobRun` + `recover_unpublished_jobs` Beat task. Verified in `test_outbox_durability_broker_failure_and_recovery`. | [workflow_jobs/models.py](file:///d:/CallSync/backend/modules/workflow_jobs/domain/models.py), [workflow_jobs/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py), [tasks.py](file:///d:/CallSync/apps/worker/src/tasks.py) |
| **PERF-05** | **FAIL (Medium)** | **REMEDIATED (Measured & Tested)** | `RecordingUploadSession.status_version` atomic `"completing"` claim + bounded wait eliminated `ConflictError` in concurrent 2x `/complete` benchmark and pytest. | [recording/models.py](file:///d:/CallSync/backend/modules/recording/domain/models.py), [recording/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py) |
| **PERF-06** | **FAIL (Medium)** | **REMEDIATED (Offline Verified)** | Added `AIUsageLedger.attempt_number` + attempt-scoped idempotency keys (`usage:{job}:attempt:{n}:...`). Verified in `test_ai_usage_ledger_retry_accounting_and_no_double_counting`. | [ai_orchestration/models.py](file:///d:/CallSync/backend/modules/ai_orchestration/domain/models.py), [ai_orchestration/service.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/service.py) |
| **PERF-07** | **CONDITIONAL (Medium)** | **REMEDIATED (PostgreSQL 18 Verified)** | Synced `OrganizationMembership` `uq_memberships_org_id_id`; added `JSONBType` (`JSONB` on Postgres, `JSON` on SQLite) + Alembic `0004` conversion & data preservation verified on PostgreSQL 18.0 (`20` `jsonb` columns, `0` `json`). | [identity_access/models.py](file:///d:/CallSync/backend/modules/identity_access/domain/models.py), [base.py](file:///d:/CallSync/backend/platform/persistence/base.py), [0004](file:///d:/CallSync/backend/migrations/versions/0004_step3_remediation_durability_jsonb.py) |
| **PERF-08** | **Low** | **REMEDIATED (Partial — Worker Single-Read + Beat + Deletion Gate)** | Added Celery Beat schedule for outbox & abandoned uploads, single temp-file audio download in AI service, SSE keepalive pings, and `DELETION_FAILED` replay guard. | [celery_app.py](file:///d:/CallSync/apps/worker/src/celery_app.py), [tasks.py](file:///d:/CallSync/apps/worker/src/tasks.py) |

### Remaining Live Blockers (Unchanged Since Audit)
Live **Google Gemini API**, **Redis + standalone Celery worker**, **private Supabase Storage**, **hosted Supabase PostgreSQL**, and **Brevo** remain **`UNVERIFIED`** until environment credentials and services are connected. See [CallSync_Step3_Remediation_Report.md](file:///d:/CallSync/docs/reports/CallSync_Step3_Remediation_Report.md).

