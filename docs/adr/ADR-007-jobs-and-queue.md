# ADR-007: Background Processing Queue and Worker Stack

- **Status:** Confirmed (Step 0 Decision)
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-007`

## Context
Recording validation, Gemini STT/AI inference, bulk CSV employee/CRM imports, Brevo emails, and retention deletions must execute asynchronously with idempotency, bounded retries, and restart recovery.

## Decision
Use **Redis + Celery** running as a dedicated **Render background worker service** (`apps/worker/`), using domain-segregated queues (`recordings_validation`, `ai_processing`, `imports_exports`, `notifications`, `retention_deletion`) and PostgreSQL `async_job_runs` state tracking.

## Consequences
- Proven Python ecosystem alignment with FastAPI/SQLAlchemy and isolated scaling away from HTTP API threads.
- Every task must validate `organization_id` and `idempotency_key` against PostgreSQL to prevent duplicate Gemini charges or side effects on retry.
