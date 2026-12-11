# CallSync Worker Deployment & Operations (`apps/worker/`)

## Architecture & Delivery Semantics

- **Broker / Result Backend & PubSub:** Redis (`CALLSYNC_CELERY_BROKER_URL`, `CALLSYNC_CELERY_RESULT_BACKEND`, `CALLSYNC_REDIS_URL`)
- **Worker Engine:** Celery (`apps/worker/src/celery_app.py`) with `task_acks_late=True` and `task_reject_on_worker_lost=True`.
- **Delivery Semantics:** **At-least-once** execution (not claimed as exactly-once). Duplicate execution or task redelivery is prevented from creating duplicate side effects via:
  - Transactional outbox rows in `async_job_runs` (`dispatch_status`, `dispatch_attempts`, `celery_task_id`) committed before broker publication.
  - `AsyncJobRun.status == "completed"` short-circuit on worker entry.
  - Unique `(organization_id, idempotency_key)` constraints on `async_job_runs` and `ai_usage_ledger` (keyed per `job_run_id` and `attempt_number`).
  - Optimistic locking (`state_version` on `recordings` and `status_version` on `recording_upload_sessions`).

## Task Queues & Scheduled Maintenance

- `ai_processing`:
  - `callsync.process_recording_pipeline` — Streamed integrity check, audio segmentation (preserving up to 120-min calls), Gemini Files API / inline STT, and `gemini-3.8-flash` call intelligence.
  - `callsync.recover_unpublished_jobs` — Periodic outbox sweeper (every `60s` via Celery Beat) re-dispatching `queued` jobs whose `celery_task_id IS NULL` or `dispatch_status IN ('pending', 'dispatch_failed')`.
- `retention_deletion`:
  - `callsync.execute_recording_deletion` — Recording object & derived AI artifact deletion (transitions to `DELETION_FAILED` on non-retryable failure).
  - `callsync.cleanup_abandoned_uploads` — Periodic cleanup (every `900s`) purging expired upload sessions and partial chunks.

## Local Run (Render Background Worker & Beat Equivalent)

1. Configure `.env` from `apps/worker/.env.example` with reachable Redis and PostgreSQL instances.
2. Start worker + beat scheduler:
   `d:\CallSync\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker -B -Q ai_processing,retention_deletion --loglevel=info`
3. Run health check:
   `d:\CallSync\.venv\Scripts\python.exe -c "from backend.platform.config import get_settings; from apps.worker.src.health import check_worker_health; print(check_worker_health(get_settings(), check_redis=True))"`
