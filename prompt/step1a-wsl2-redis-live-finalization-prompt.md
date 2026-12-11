# CallSync — Step 1A: WSL2, Redis & Live Infrastructure Finalization

We have completed the following work:

- Backend Foundation Steps 0–3.
- Environment configuration remediation.
- Supabase Development DB connection.
- Alembic migrations 0001–0004 successfully applied.
- WorkflowJobService concurrency remediation.
- Deterministic concurrency regression tests.
- Full offline backend regression suite: 39/39 passed.

The only remaining Step 1A blocker is WSL2, Redis, and live infrastructure validation.

Your task is to complete this remaining work.

## PART 1 — WSL2 Installation

First inspect:

- Windows version and build.
- WSL installation status.
- Virtualization support.
- Existing Ubuntu distributions.
- Whether WSL2 is already enabled.

If WSL2 is not installed:

1. Request Administrator elevation where required.
2. Install WSL2 and Ubuntu.
3. If elevation or reboot is required, STOP and provide the exact command/instructions for the user.
4. Never attempt to bypass Windows security or Administrator permissions.
5. Resume verification after the user completes the manual step.

Do not reinstall or overwrite an existing working Ubuntu distribution.

## PART 2 — Redis Installation and Configuration

Inside Ubuntu:

1. Update package lists.
2. Install `redis-server` if missing.
3. Start Redis.
4. Configure Redis safely for the existing CallSync development architecture.
5. Preserve authentication and network security.
6. Do not expose Redis publicly or bind it to `0.0.0.0` without a justified and approved requirement.

Verify:

`redis-cli ping`

Expected result:

`PONG`

## PART 3 — Windows-to-Redis Connectivity

CallSync FastAPI and Celery currently run from Windows.

The configured Redis URL is:

`redis://localhost:6379/0`

Verify actual connectivity from Windows, not just from inside Ubuntu.

If Windows cannot reach Redis:

- Diagnose WSL2 networking.
- Inspect localhost forwarding and port availability.
- Apply only the minimum safe configuration needed.
- Do not arbitrarily change the application's Redis URL.
- Document any required manual Windows configuration.

Do not claim success based only on `redis-cli ping` inside Ubuntu.

## PART 4 — Live Celery Validation

Using the existing repository configuration and ADR-007:

1. Start the Celery Worker.
2. Start Celery Beat.
3. Verify the existing queues:
   - `ai_processing`
   - `retention_deletion`
4. Verify task registration.
5. Verify Beat schedules:
   - `recover-unpublished-outbox-jobs`
   - `cleanup-abandoned-upload-sessions`
6. Execute a safe test task.
7. Verify database connectivity from the worker.
8. Verify task completion and error handling.

Do not invent new queues, tasks or schedules.

Do not change the locked architecture.

## PART 5 — Redis Pub/Sub and SSE Validation

Verify:

- Redis Pub/Sub connectivity.
- Event publishing and subscription.
- Organization-level event isolation.
- SSE endpoint: `GET /api/v1/events/stream`.
- Correct authentication and authorization.
- No cross-tenant event leakage.

Use safe test data and clean up temporary test records.

## PART 6 — Final Regression Acceptance

Run:

1. Complete backend regression suite.
2. Deterministic concurrency regression tests.
3. Database health checks.
4. Alembic migration status.
5. Redis connectivity checks.
6. Celery Worker and Beat checks.
7. SSE validation.

Acceptance criteria:

- Full backend test suite passes.
- Concurrency tests pass.
- Supabase Development DB is healthy.
- Alembic remains at `0004_step3_remediation`.
- No unintended schema changes.
- Windows-to-Redis connectivity works.
- Celery Worker and Beat work.
- Redis Pub/Sub and SSE work.
- Tenant isolation remains intact.

## PART 7 — Final Deliverables

Create:

`CallSync_STEP1A_FINAL_READINESS_REPORT.md`

Include:

- WSL2 installation status.
- Ubuntu distribution and version.
- Redis installation and connectivity evidence.
- Windows-to-Redis connectivity evidence.
- Celery Worker and Beat results.
- Redis Pub/Sub and SSE results.
- Regression test results.
- Supabase and Alembic status.
- Exact commands executed.
- Changed files and configuration, if any.
- Remaining risks or blockers.

Clearly classify every item:

VERIFIED / FAILED / BLOCKED / NOT VERIFIED / NOT APPLICABLE.

## STRICT EXECUTION BOUNDARY

You are authorized to complete Step 1A infrastructure setup and validation, subject to normal Windows permission requirements.

However:

- Do not modify `.env` secrets.
- Do not modify database migrations.
- Do not perform destructive database operations.
- Do not expose Redis publicly.
- Do not weaken security.
- Do not implement Step 1B backend features.
- Do not modify CRM, authentication, recording governance or matching APIs.
- Do not initialize `apps/web/`.
- Do not initialize `apps/android/`.
- Do not change the approved technology stack.

If an action requires Administrator elevation, user approval, or a reboot, pause and clearly request it.

After completing the work, STOP and present the final readiness report.

**Product Owner approval is required before beginning Step 1B.**

Our objective is to close Step 1A completely and establish a verified, stable backend foundation before proceeding to the Web Admin Dashboard.
