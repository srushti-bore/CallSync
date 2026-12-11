# Antigravity — CallSync Step 3 Production Readiness Remediation

## 1. Mission

You are working on the CallSync repository.

The Step 3 Production Readiness Audit has been completed, and its overall verdict is:

**FAIL — Defects prevent readiness.**

Your task is to remediate the approved audit findings, preserve the locked architecture and existing product requirements, and produce verifiable evidence that each finding has been addressed.

This is an implementation task, not another audit-only task.

However, implementation must remain strictly within the approvals listed below.

## 2. Mandatory source-of-truth documents

Before changing any code, read:

1. `AGENTS.md`
2. Latest `CallSync_SRS_Consolidated_Final.md`
3. `CallSync_TDD_v0.1.md`
4. All applicable ADRs, especially `ADR-006`
5. `CallSync_Step3_Production_Readiness_Audit.md`
6. `step3-production-readiness-audit-prompt.md`

Use the SRS as the authoritative source for system requirements and the PRD as the authority for approved product scope and priorities.

Do not assume that an audit recommendation automatically overrides an approved requirement.

If any conflict exists, document it before proceeding.

## 3. Absolute architectural constraints

The following decisions are locked:

- Android: Kotlin + Jetpack Compose.
- Backend: Python + FastAPI.
- Database: PostgreSQL with Supabase for production.
- ORM: SQLAlchemy.
- Migrations: Centralized Alembic.
- Authentication: Custom FastAPI authentication.
- Password hashing: Argon2id.
- Tokens: Short-lived JWT and DB-backed revocable refresh tokens.
- Background processing: Redis + Celery.
- AI provider: Google Gemini only.
- AI integration: Existing `AIProviderPort` boundary with official `google-genai` SDK.
- Recording storage: Private Supabase Storage.
- Email: Brevo.
- Backend deployment: Render.
- Frontend deployment: Vercel.

Do not introduce another AI provider, replace the backend architecture, replace the job framework, or redesign authentication.

`AIProviderPort` is an internal adapter boundary, not permission to introduce a multi-provider roadmap.

Do not begin Step 4.

Do not create or populate `apps/web/` or `apps/android/`.

## 4. Approved remediation scope

### A. Recording lifecycle corrections

Approved.

Inspect the recording lifecycle implementation and SRS §9.3.

Implement:

1. Optimistic locking for `RecordingUploadSession.status` transitions.
2. Protection against concurrent status updates and stale writes.
3. Correct job-type gating for `FAILED → QUEUED_FOR_PROCESSING`.
4. Ensure deletion failures cannot accidentally be replayed as AI processing jobs.
5. Preserve all 14 SRS lifecycle states.
6. Preserve existing lifecycle history and audit logging.
7. Ensure lifecycle transitions remain transactionally consistent.

Do not rename or remove lifecycle states without explicit approval.

### B. Tenant isolation and authorization

Approved — highest priority.

Fix all three verified same-tenant authorization defects.

**B1. Employee assigned-scope job access**

An Employee with `scope="assigned"` must not list or replay another employee's jobs.

Enforce authorization in the service layer, not just API routing.

Apply the same scope rules to:
- Job listing.
- Job details, where exposed.
- Job replay.
- Related recording/job access.

Test both permitted and forbidden access.

**B2. Supervisor AI usage visibility**

A team-scoped Supervisor must not retrieve organization-wide AIUsageLedger records.

Enforce the existing `actor.scope` and team/hierarchy authorization rules.

Do not introduce a new permission unless explicitly approved later.

**B3. SSE event isolation**

The organization-level event channel must not expose all organization events to every subscriber.

Keep the existing internal event transport architecture, but enforce per-subscriber authorization and event filtering.

Employees must receive only events permitted by their assigned scope.

Supervisors must receive only events within their authorized team/hierarchy scope.

Organization-wide visibility must remain restricted to authorized organization-level actors.

Verify:
- Event payload filtering.
- Subscriber authorization.
- Tenant isolation.
- Disconnected/reconnected subscriber behavior.
- No leakage through event metadata.

Do not rely on frontend filtering for security.

### C. Background job durability

Approved.

Fix the durability gap where a database transaction commits an `AsyncJobRun` as queued but the Redis/Celery broker publication fails.

Requirements:

1. Persist job intent reliably.
2. Provide a recoverable mechanism for unpublished jobs.
3. Ensure retries do not create duplicate processing.
4. Preserve idempotency.
5. Track dispatch attempts and failures.
6. Provide recovery for jobs stranded in queued state without a Celery task ID.
7. Ensure recovery can run safely after process restarts.
8. Preserve tenant-scoped job access.

Prefer a transactional outbox or another demonstrably reliable mechanism compatible with the existing architecture.

Do not claim exactly-once execution.

Document the actual delivery semantics and how duplicate execution is prevented from causing duplicate side effects.

### D. AI usage ledger retry accounting

Approved.

Fix the issue where `AIUsageLedger`, keyed only by `job_run_id`, loses successful retry usage after an earlier failed attempt.

Requirements:

- Preserve usage from successful attempts.
- Distinguish individual attempts.
- Avoid double-counting duplicate deliveries.
- Maintain accurate organization and tenant attribution.
- Preserve provider-reported usage metadata.
- Do not fabricate token counts when the provider does not supply them.
- Keep usage accounting auditable.

Add regression tests covering:
1. Initial attempt fails.
2. Retry succeeds.
3. Usage is recorded correctly.
4. Duplicate delivery does not duplicate usage.
5. Multiple successful attempts are represented correctly according to the chosen accounting semantics.

### E. Upload memory, chunk validation and concurrency

Approved.

**E1. Chunk-size enforcement**

Add a configurable, validated maximum chunk size.

Requirements:
- Reject oversized chunks before buffering or persisting them.
- Validate chunk index and expected size.
- Protect against malformed upload requests.
- Ensure limits are consistent between API validation and service-layer enforcement.
- Return appropriate client errors.

Do not silently truncate uploads.

**E2. Concurrent upload completion**

Make concurrent duplicate `/complete` requests idempotent.

Two simultaneous completion requests for the same session must not produce a storage conflict or inconsistent recording state.

Requirements:
- Transactional session locking or equivalent concurrency protection.
- Idempotent completion result.
- Correct storage object handling.
- Consistent checksum and recording metadata.
- No duplicate recording creation.
- No incorrect lifecycle transition.

**E3. Memory reduction**

The audit measured the following `complete_upload` peak memory:

- 10 MB: 26.37 MiB
- 50 MB: 106.49 MiB
- 100 MB: 218.41 MiB
- Four concurrent 25 MB completions: 200.43 MiB

Reduce unnecessary full-file memory copies and avoid unbounded memory growth.

Investigate streaming, temporary-file assembly, and bounded-memory processing compatible with private Supabase Storage.

Do not introduce a new storage provider.

If a fully streaming implementation requires a significant architectural change, implement the safest compatible improvement and document the remaining limitation rather than making an unapproved redesign.

**E4. Performance regression tests**

Measure memory for:
- 10 MB.
- 50 MB.
- 100 MB.
- Four concurrent 25 MB completions.

Record methodology, environment, baseline and new results.

Do not invent performance improvements.

### F. Gemini adapter and timeout configuration

Approved.

**F1. Analysis model**

The current audit reports that `gemini-3.7-flash` is deprecated and identifies `gemini-3.8-flash` as its replacement.

The approved direction is:

- Previous analysis model: `gemini-3.7-flash`
- New analysis model: `gemini-3.8-flash`

Before changing the configuration:

1. Verify the exact model ID against current official Google documentation.
2. Verify availability through the official Google GenAI SDK/API.
3. Verify supported input modalities.
4. Verify structured-output compatibility.
5. Verify usage metadata availability.
6. Verify compatibility with the existing analysis prompts and Pydantic schemas.

Do not rely solely on the audit report or guessed model capabilities.

If the proposed model ID cannot be verified, stop that specific change and document the blocker.

Do not change the transcription model as part of this decision.

**F2. Inline audio limits**

Audit the use of `types.Part.from_bytes`.

Verify the actual inline request limits for the specific model and API path.

The current CallSync recording limit is 100 MB.

Implement appropriate handling for inputs that exceed verified inline limits.

Do not assume that the application's recording limit and Gemini's per-request inline limit are identical.

**F3. Preserve 120-minute recordings**

This is an explicit product decision.

Keep CallSync's maximum recording duration at 120 minutes.

Do not reduce it to 30 minutes because of the transcription model's diarization batch limitation.

Implement a reliable segmentation strategy for long recordings:

- Segment recordings into supported batches with a safety margin.
- Preserve original recording timestamps.
- Maintain correct segment ordering.
- Handle overlapping boundaries where required.
- Reconcile speaker identities across segments where supported.
- Preserve transcription provenance.
- Handle partial failures and retries.
- Never mark incomplete transcription as fully successful.

Document any diarization limitations that cannot be reliably solved by segmentation alone.

**F4. Timeout configuration**

Make `gemini_timeout_seconds` effective.

Requirements:
- Validate configuration.
- Apply it to the actual provider request.
- Prevent indefinite requests.
- Use bounded retry behavior.
- Avoid duplicate processing after timeout.
- Record timeout failures correctly.
- Ensure timeout behavior is testable using mocked requests.

Do not silently ignore configuration values.

## 5. Conditional approval: PostgreSQL JSON to JSONB migration

Migration `0004` is NOT automatically authorized for execution.

First perform a focused inventory of the 20 columns identified in the audit.

For each column, document:
- Table and column name.
- Current database type.
- SQLAlchemy ORM type.
- Default and constraints.
- Existing indexes.
- Application read/write usage.
- JSON serialization/deserialization behavior.
- Compatibility implications.

Then evaluate:
- Whether JSONB is the intended PostgreSQL representation.
- Whether key ordering or exact serialized text matters.
- Whether existing data requires transformation.
- Whether SQLite test compatibility is affected.
- Whether indexes or query behavior need changes.

Prepare a migration proposal with:
- Upgrade logic.
- Downgrade logic.
- Data preservation guarantees.
- Validation queries.
- Rollback procedure.
- PostgreSQL test evidence.

Only implement migration `0004` if the inventory confirms compatibility with the intended architecture and existing application behavior.

If any concern remains, do not execute the conversion. Report it as an outstanding owner decision.

Separately, correct the `OrganizationMembership` ORM constraint declaration so it matches the existing `0002` migration definition.

Do not modify historical migrations `0001`, `0002`, or `0003` to conceal schema drift.

## 6. Testing requirements

Add or update automated tests for every corrected finding.

At minimum:

### Authorization and security
- Employee cannot list another employee's jobs.
- Employee cannot replay another employee's jobs.
- Supervisor cannot read organization-wide AI usage.
- Supervisor can read only authorized team usage.
- SSE does not expose unauthorized employee events.
- Cross-tenant access remains denied.
- Suspended-token rejection remains enforced.

### Recording lifecycle
- All 14 states remain available.
- Valid transitions succeed.
- Invalid transitions fail.
- Concurrent session updates are handled correctly.
- Deletion failures cannot be replayed as processing jobs.

### Job durability
- Broker publication failure.
- Recovery of unpublished jobs.
- Worker restart recovery.
- Duplicate delivery.
- Retry and dead-letter behavior.
- Idempotent side effects.

### AI usage
- Failed initial attempt followed by successful retry.
- Duplicate delivery.
- Multiple attempts.
- Accurate usage aggregation.

### Uploads
- Oversized chunk rejection.
- Invalid chunk index.
- Concurrent completion.
- Duplicate completion.
- Checksum validation.
- Memory benchmarks.
- Existing lifecycle integration.

### Gemini
- Verified model configuration.
- Timeout enforcement.
- Inline request-size handling.
- Segmentation and timestamp preservation.
- Partial transcription failure.
- Retry behavior.
- Structured output validation.

### PostgreSQL
- Upgrade to head.
- Relevant constraints and indexes.
- Upgrade/downgrade tests for any approved migration.
- Data preservation.

Run the complete existing regression suite after targeted tests pass.

Do not delete, weaken, skip, or rewrite existing tests simply to obtain a passing result.

## 7. Live integration boundaries

The remediation phase should not falsely claim that live integrations have been verified.

Where infrastructure is available, perform the corresponding validation using isolated test resources.

Never use production data or production databases for destructive migration tests.

Explicitly distinguish:

- Unit tests.
- Integration tests using mocks.
- Real PostgreSQL tests.
- Real Redis and Celery process tests.
- Real Supabase Storage tests.
- Real Gemini API tests.
- Real Brevo delivery tests.

If an integration cannot be tested because credentials or infrastructure are unavailable, report it as UNVERIFIED.

Do not substitute mocked tests and claim production readiness.

## 8. Documentation and deliverables

Update the following:

1. `CallSync_Step3_Production_Readiness_Audit.md`
   - Preserve original findings.
   - Add remediation status.
   - Include before/after evidence.
   - Reference changed files and tests.
   - Record unresolved findings.

2. Create `docs/reports/CallSync_Step3_Remediation_Report.md`
   - Executive summary.
   - Approved changes.
   - Implementation details.
   - Changed file inventory.
   - Database migration details, if applicable.
   - Test evidence.
   - Performance measurements.
   - Remaining risks.
   - Unverified integrations.
   - Final recommendation.

3. Update relevant ADRs only if an approved decision requires it.

4. Update environment examples and configuration documentation for any new settings.

5. Update API documentation if request validation or response behavior changes.

6. Update test documentation and operational recovery instructions.

Do not overwrite the original audit findings without retaining their history.

## 9. Strict implementation boundaries

- No Step 4 frontend implementation.
- No Android implementation.
- No new AI providers.
- No replacement of Redis/Celery.
- No replacement of Supabase Storage.
- No replacement of authentication.
- No changes to the 120-minute recording product limit.
- No new AI usage permission unless separately approved.
- No unapproved database migration.
- No broad refactoring unrelated to the findings.
- No deletion of existing functionality.
- No weakening of tenant isolation or RBAC.
- No fabricated test results.
- No fabricated live integration evidence.

If you discover a defect outside this scope, document it separately and request approval before implementing it.

## 10. Execution order

Implement in this order:

1. Tenant authorization and SSE security.
2. Recording lifecycle and upload-session concurrency.
3. Job durability and retry accounting.
4. Upload validation, idempotency and memory reduction.
5. Gemini model verification, timeout and long-recording segmentation.
6. PostgreSQL ORM drift correction.
7. Conditional JSONB migration only after the required inventory.
8. Full regression and integration validation.
9. Documentation and remediation report.

After each major area:
- Run focused tests.
- Inspect the diff.
- Confirm no unrelated files changed.
- Record evidence.

## 11. Final acceptance criteria

The remediation task is complete only when:

- All approved code changes are implemented.
- All relevant security regressions pass.
- The 14-state lifecycle remains SRS-compliant.
- Job durability and retry accounting are verified.
- Upload completion is safe under concurrency.
- Upload memory behavior is measured and documented.
- Gemini configuration is verified against official documentation.
- The 120-minute product limit is preserved.
- PostgreSQL schema/ORM consistency is addressed.
- The complete regression suite passes.
- All remaining unverified integrations are explicitly listed.
- The remediation report is complete.
- No Step 4 files or directories have been implemented.

Do not declare Step 3 production-ready merely because offline tests pass.

The final verdict must be one of:

- PASS — All required production-readiness gates verified.
- CONDITIONAL PASS — Remaining limitations are explicitly accepted and do not violate mandatory gates.
- FAIL — One or more mandatory production-readiness defects remain.

## 12. Final response format

When finished, provide:

1. Overall remediation verdict.
2. Summary of each audit finding and its status.
3. Exact changed-file list.
4. Database migration status.
5. Tests executed and exact results.
6. Performance benchmark comparison.
7. Live integration verification status.
8. Remaining blockers.
9. Updated report locations.
10. Explicit confirmation that Step 4 was not started.

**Important:** Do not ask for approval again for the fixes explicitly authorized in this prompt. Do ask before implementing anything outside the approved scope.

The Product Owner retains final authority over Step 3 sign-off and authorization to begin Step 4.

save this prompt to the prompt folder
