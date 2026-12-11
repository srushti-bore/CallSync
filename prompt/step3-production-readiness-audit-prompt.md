# CALLSYNC — STEP 3 PRODUCTION READINESS AUDIT
## Deep Technical Verification Before Step 4

Act as a Principal Backend Architect, PostgreSQL Engineer, AI Infrastructure Engineer, and Application Security Auditor.

You are auditing the existing CallSync repository after completion of Steps 0, 1, 2, and 3.

Your responsibility is to independently verify whether Step 3 is technically correct, secure, scalable, and ready for live integration testing.

This is an AUDIT-FIRST task.

Do not assume that the previous implementation report is correct simply because 31 automated tests passed.

Inspect actual source code, migrations, tests, configuration, SRS, TDD, and ADRs.

## 1. GOVERNANCE RULES

1. Read `AGENTS.md` first.
2. Read the latest approved `CallSync_SRS_Consolidated_Final.md`.
3. Read `CallSync_TDD_v0.1.md` and relevant ADRs.
4. Inspect the actual Step 1, Step 2, and Step 3 implementation.
5. Do not rewrite completed modules.
6. Do not change the locked architecture.
7. Do not introduce new technology providers.
8. Do not weaken authentication, RBAC, audit logging, or tenant isolation.
9. Do not expose secrets in logs or reports.
10. Preserve existing migrations and database data.
11. Do not start Step 4.
12. Do not claim a live integration was verified using mocks.

**Important:** First produce an audit report. Do not automatically implement large refactors or architectural changes. For straightforward defects, propose a minimal fix and explain its impact. Wait for owner approval before making changes that alter approved behavior, database contracts, or architecture.

---

# AUDIT 1 — VERIFY THE EXACT 14-STATE RECORDING LIFECYCLE

Reference: SRS §9.3.

The implementation report claims these 14 states:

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

Verify the actual SRS against:

- `backend/modules/recording/lifecycle.py`
- Recording domain models.
- Recording application services.
- API routes and schemas.
- Recording state history.
- Worker task transitions.
- Replay and deletion logic.

Check:

- Exact state names and count.
- Every allowed transition.
- Every forbidden transition.
- Failure and retry transitions.
- Upload interruption and recovery.
- AI processing completion.
- Human review transitions.
- Deletion and legal-hold behavior.
- Concurrent updates using `state_version`.
- Optimistic locking under concurrent requests.
- Audit history for every transition.
- Whether state transitions can be bypassed through direct database updates or alternate API paths.

Produce:

1. SRS-to-code comparison table.
2. Complete transition matrix.
3. List of missing or invalid transitions.
4. Concurrency and recovery findings.
5. Pass/fail verdict.

Never invent lifecycle states. The SRS is authoritative.

---

# AUDIT 2 — VERIFY GEMINI MODEL AVAILABILITY AND AUDIO COMPATIBILITY

Inspect:

- `backend/modules/ai_orchestration/`
- `GeminiAIAdapter`
- `AIProviderPort`
- Prompt construction.
- Audio processing implementation.
- Environment configuration.
- Dependency versions.

The previous report identifies:

- Transcription model: `gemini-3.5-transcribe`
- Analysis model: `gemini-3.7-flash`
- SDK: `google-genai`

Do not assume these model IDs are currently available or compatible.

Verify model availability using current official Google documentation and, where credentials are available, the actual Google Gemini API.

Use official Google sources:

- Google AI for Developers documentation.
- Gemini API model documentation.
- Official `google-genai` SDK documentation.
- Official model deprecation and lifecycle announcements.

Check:

1. Whether each configured model ID exists.
2. Whether it is available through the API.
3. Whether the configured SDK supports the required methods.
4. Whether the transcription model actually supports the implemented audio request format.
5. Supported audio MIME types and file sizes.
6. Audio duration restrictions.
7. Inline versus file-based audio processing requirements.
8. Whether speaker attribution or diarization is supported by the chosen implementation.
9. Response schema compatibility.
10. Usage metadata availability.
11. Timeout, rate-limit and retry handling.
12. Indian-language and multilingual audio compatibility.

Do not infer diarization support from general audio understanding capabilities.

If model availability cannot be confirmed through official sources or API access, mark it UNVERIFIED.

Do not silently replace model IDs.

Produce a model compatibility report with:

| Check | Configured value | Verified value | Result |
|---|---|---|---|

Also provide a recommended safe configuration based on verified official information.

---

# AUDIT 3 — TENANT ISOLATION AND STORAGE AUTHORIZATION

This is a critical security audit.

Inspect the entire path from API request to database, worker, storage, AI processing, SSE and analytics.

Verify tenant isolation across:

- Recording registration.
- Upload sessions.
- Upload chunks.
- Storage object keys.
- Signed upload URLs.
- Signed playback URLs.
- Recording metadata.
- Recording state history.
- Deletion requests.
- Background job runs.
- Worker execution.
- AI transcripts.
- AI insights.
- AI evidence.
- AI usage ledger.
- Human corrections.
- Review records.
- Suggested task acceptance.
- SSE event subscriptions.
- Analytics endpoints.

Check:

1. Every query is organization-scoped.
2. Composite tenant foreign keys are correctly enforced.
3. Client-provided organization IDs cannot override authenticated context.
4. Employee IDs are validated against organization membership.
5. Role and hierarchy scopes are applied correctly.
6. Storage object keys cannot be manipulated to access another tenant.
7. Signed URLs are short-lived and authorized.
8. Private storage buckets are used.
9. Public access is not accidentally enabled.
10. Service-role credentials never reach the client.
11. Workers independently reload and validate records.
12. Task payloads cannot be used to cross tenant boundaries.
13. SSE subscriptions cannot subscribe to another organization's events.
14. Analytics cannot reveal unauthorized employee or organization information.
15. Deletion cannot affect another tenant's recordings or artifacts.

Perform negative security tests using two separate organizations:

- Organization A attempts to access Organization B's recording.
- Organization A attempts to use Organization B's upload session.
- Organization A attempts to retrieve Organization B's playback URL.
- Organization A attempts to replay Organization B's job.
- Organization A attempts to subscribe to Organization B's SSE stream.
- Organization A attempts to access Organization B's AI results.
- An employee attempts to access a manager-only resource.
- A suspended employee attempts to reuse a previously issued token.

Verify database, storage and API protections independently.

Produce a threat/finding report with severity:

- Critical
- High
- Medium
- Low
- Informational

---

# AUDIT 4 — VERIFY MIGRATIONS AGAINST REAL POSTGRESQL

The previous 31 tests used SQLite.

That does not establish PostgreSQL compatibility.

Inspect:

- `backend/migrations/`
- `env.py`
- All migrations from `0001` through `0003`.
- SQLAlchemy models.
- PostgreSQL-specific indexes.
- Constraints and foreign keys.
- `pg_trgm` extension usage.
- JSON/JSONB columns.
- UUID handling.
- Transaction behavior.

Use a real PostgreSQL instance matching the intended Supabase PostgreSQL environment.

Do not use SQLite as a substitute.

Verify:

1. Fresh database creation.
2. `alembic upgrade head`.
3. All three migrations.
4. PostgreSQL extension creation and permissions.
5. `pg_trgm` GIN index creation.
6. Composite tenant foreign keys.
7. Unique constraints.
8. Index definitions.
9. JSON/JSONB compatibility.
10. Transaction rollback behavior.
11. Downgrade and re-upgrade.
12. Existing Step 1 and Step 2 data compatibility.

Do not run destructive migrations against production.

Use a disposable test database or isolated Supabase test project.

If live Supabase credentials are unavailable, report the exact blocker and provide a reproducible verification procedure.

---

# AUDIT 5 — TEST REDIS AND CELERY USING REAL PROCESSES

The previous tests used Celery eager mode and an in-memory event bus.

Verify actual asynchronous execution.

Use a real Redis instance and a separately running Celery worker process.

Inspect:

- `apps/worker/`
- `celery_app.py`
- `tasks.py`
- `workflow_jobs/dispatcher.py`
- Job models and service.
- Retry and replay implementation.
- SSE event publishing.

Test:

1. Redis connection and authentication.
2. Queue registration.
3. Task dispatch from the FastAPI process.
4. Execution in a separate Celery worker process.
5. Database job status updates.
6. Recording lifecycle transitions.
7. Duplicate task delivery.
8. Idempotent execution.
9. Retry behavior.
10. Exponential backoff.
11. Retry exhaustion and `dead_lettered`.
12. Job replay.
13. Worker restart during task execution.
14. Graceful worker shutdown.
15. Redis disconnection and recovery.
16. SSE event publication and subscription.
17. Organization-scoped event delivery.

Verify that a job is committed to the database before dispatching it.

Verify that a worker crash does not permanently lose a job.

Identify whether the current dispatcher guarantees durable delivery or whether a transactional outbox/reconciliation mechanism is required.

Do not claim exactly-once execution. Explain the actual delivery semantics and how idempotency prevents duplicate effects.

---

# AUDIT 6 — UPLOAD MEMORY USAGE AND CONCURRENCY

The previous implementation report explicitly states:

"Chunked uploads currently buffer assembled chunks via Python/backend service before uploading to Supabase Storage rather than streaming directly to provider-specific S3 multipart APIs."

Investigate this carefully.

Inspect:

- Recording upload services.
- Chunk upload routes.
- Chunk assembly implementation.
- Supabase Storage adapter.
- Temporary file handling.
- Upload configuration.
- Request-size limits.
- Worker interaction.

Verify:

1. Whether chunks are buffered in RAM or disk.
2. Maximum simultaneous uploads.
3. Maximum chunk size.
4. Maximum complete recording size.
5. Memory required for chunk assembly.
6. Temporary disk usage.
7. Cleanup after interruption.
8. Cleanup after failure.
9. Duplicate chunk handling.
10. Concurrent completion requests.
11. SHA-256 verification behavior.
12. Upload timeout handling.
13. Supabase upload limits.
14. Behavior under slow storage responses.
15. Protection against memory exhaustion.

Run controlled load tests with representative recording sizes and concurrent uploads.

At minimum, evaluate:

- 10 MB recording.
- 50 MB recording.
- 100 MB recording.
- Multiple concurrent uploads.
- Interrupted uploads.
- Repeated completion requests.

Use realistic limits based on the SRS and configured environment, not arbitrary assumptions.

Measure:

- Peak process memory.
- Memory growth per concurrent upload.
- CPU usage.
- Temporary disk usage.
- Upload completion time.
- Failure rate.
- Recovery behavior.

Do not overload a live environment during testing.

Recommend the smallest safe architectural improvement if current memory usage is unacceptable.

---

# FINAL AUDIT REPORT

Produce the final report in:

`docs/reports/CallSync_Step3_Production_Readiness_Audit.md`

Use these sections:

1. Executive Summary.
2. Audit Scope and Methodology.
3. SRS 14-State Lifecycle Verification.
4. Gemini Model Availability and Audio Compatibility.
5. Tenant Isolation and Storage Security.
6. PostgreSQL Migration Verification.
7. Redis and Celery Real-Process Verification.
8. Upload Memory and Concurrency Analysis.
9. Security Findings.
10. Performance Findings.
11. Required Fixes.
12. Unverified Items and External Dependencies.
13. Step 3 Production Readiness Verdict.

For every finding include:

- Finding ID.
- Severity.
- Affected file/module.
- Evidence.
- Reproduction steps.
- Impact.
- Recommended fix.
- Whether owner approval is required.

Use only these final verdicts:

- PASS — Verified.
- CONDITIONAL PASS — Verified with explicitly documented limitations.
- FAIL — Defects prevent readiness.
- UNVERIFIED — Required environment or evidence unavailable.

Include actual commands, test results, logs with secrets redacted, and measured performance data.

## FINAL RULE

Do not mark Step 3 production-ready merely because the offline test suite reports 31 passing tests.

The goal is to establish whether CallSync's backend is genuinely ready for live integration and pilot verification.

Complete the audit report first. Do not start Step 4. Do not make broad architectural changes without owner approval.

Begin by inspecting the repository and governing documents.

save this prompt to the  prompt folder and start your task
