# CallSync — Step 1A Finalization Report: Concurrency Investigation & Redis Readiness

**Report Date:** 2026-12-10  
**Mode:** Inspection & Preparation Only (`0` application source files, `.env` files, migrations, or tests modified; zero host infrastructure installed automatically).  
**Governing References:** [CallSync_STEP1A_EXECUTION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1A_EXECUTION_REPORT.md), [ADR-007](file:///d:/CallSync/docs/adr/ADR-007-jobs-and-queue.md), [apps/api/src/routes/recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py), [backend/modules/recording/application/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py), [backend/modules/workflow_jobs/application/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py), [apps/worker/src/celery_app.py](file:///d:/CallSync/apps/worker/src/celery_app.py), [events.py](file:///d:/CallSync/apps/api/src/routes/events.py).

---

## Status Classification Summary

| Area / Finding | Classification | Summary |
|---|---|---|
| **Root Cause of `test_oversized_chunk_rejected_and_concurrent_completion_idempotent`** | **`VERIFIED`** | Confirmed via code inspection and deterministic `threading.Barrier(2)` reproduction: unlocked check-then-insert race in `WorkflowJobService.enqueue_recording_pipeline()` triggers `IntegrityError` on `uq_async_job_runs_org_idem` when two concurrent `/complete` threads return from `complete_upload()` simultaneously. |
| **Secondary Dispatch Sub-Race in `_dispatch_outbox_job`** | **`VERIFIED`** | Code inspection confirmed `dispatch_status="pending"` without an atomic `"dispatching"` claim lets concurrent callers double-invoke `self._dispatcher.dispatch_*()`. |
| **Minimal Concurrency Fix & Barrier Test** | **`PROPOSED`** | Outlined atomic conflict recovery (`IntegrityError` -> rollback -> scoped re-select by `(organization_id, idempotency_key)`) + atomic `"dispatching"` claim + deterministic barrier test (awaiting owner approval). |
| **WSL2 + Ubuntu + `redis-server` Setup** | **`BLOCKED`** | Host shell runs non-elevated (`BUILTIN\Administrators` deny-only); manual Administrator PowerShell setup procedure documented in Section 4. |
| **Windows-to-Redis, Celery Worker/Beat & Live SSE** | **`NOT VERIFIED`** | Dependent on manual WSL2 + Redis installation on host; exact verification commands prepared in Sections 5–7. |

---

## 1. Concurrency Root-Cause Analysis (`VERIFIED`)

### 1.1 Reproduction Evidence
- **Prior Full-Suite Run (`Step 1A Execution`):** `.\.venv\Scripts\pytest.exe -v` reported `37 passed, 1 failed` with:
  `sqlalchemy.exc.IntegrityError: (sqlite3.IntegrityError) UNIQUE constraint failed: async_job_runs.organization_id, async_job_runs.idempotency_key`
- **Isolated 5-Run Re-Execution:** Running `test_oversized_chunk_rejected_and_concurrent_completion_idempotent` 5 times sequentially passed `5/5` (`28s`), confirming the failure is timing-sensitive under uncoordinated `ThreadPoolExecutor(max_workers=2)` scheduling.
- **Deterministic Barrier Reproduction (Read-Only Probe):** Using a 2-thread `threading.Barrier(2)` synchronized immediately after `session.scalar(...)` inside `WorkflowJobService.enqueue_recording_pipeline()` on a temporary migrated SQLite DB reproduced the exact failure **100% deterministically**:
  ```text
  Thread 1: EXCEPTION IntegrityError: (sqlite3.IntegrityError) UNIQUE constraint failed: async_job_runs.organization_id, async_job_runs.idempotency_key
  Thread 2: OK job_id=a755267d-5c0b-4050-b5b1-3c475bca6bd7
  ```

### 1.2 Classification: Genuine Production Concurrency Race
This is **NOT** a SQLite-only test quirk. Under PostgreSQL default `READ COMMITTED` transaction isolation, two concurrent HTTP workers handling duplicate `POST /complete` retries execute the same unlocked `SELECT` → `INSERT` sequence and hit PostgreSQL `UniqueViolation` on `uq_async_job_runs_org_idem`.

### 1.3 Execution Path, Transaction Boundaries & Failure Mechanism

1. **`RecordingService.complete_upload()` commits BEFORE `AsyncJobRun` exists:**
   - Thread A acquires the optimistic lock `RecordingUploadSession.status = "completing"` (`service.py:634-647`), uploads the assembled recording, sets `RecordingUploadSession.status = "completed"` (`lines 751-762`), transitions `Recording` to `validation_pending`, and **commits** (`line 795/798`).
   - Meanwhile, Thread B failed the `"completing"` lock (`claim.rowcount != 1`) and is polling `session.expire_all()` every `50ms` (`lines 651-659`: `if current.status == "completed": return ...`).
   - The instant Thread A's `complete_upload()` commit becomes visible, **Thread B returns `rec` to `apps/api/src/routes/recordings.py:150` concurrently with Thread A**—before Thread A has inserted `AsyncJobRun`.
2. **Unlocked Check-Then-Insert in `WorkflowJobService.enqueue_recording_pipeline()` (`service.py:43-85`):**
   - Both Thread A and Thread B compute identical `(actor.organization_id, idempotency_key = f"rec_pipeline:{rec.id}:{rec.sha256_checksum}")`.
   - Both execute plain `session.scalar(select(AsyncJobRun).where(...))` (`lines 43-48`), both observe `existing is None`, both add a new `AsyncJobRun` + `AuditEvent` (`lines 58-81`), and both call `session.commit()` (`line 82`).
   - Whichever thread commits second fails the DB `UniqueConstraint("organization_id", "idempotency_key", name="uq_async_job_runs_org_idem")` ([models.py:28](file:///d:/CallSync/backend/modules/workflow_jobs/domain/models.py#L28)), raising `500 IntegrityError`.
   - *(Note: `WorkflowJobService.enqueue_recording_deletion()` at `lines 252-302` shares the identical unlocked check-then-insert pattern.)*
3. **Secondary Sub-Race in `_dispatch_outbox_job()` (`service.py:87-151`):**
   - Even if Thread B observes Thread A's committed `AsyncJobRun` while `dispatch_status == "pending"` and `celery_task_id is None` (before Thread A finishes `apply_async()` and updates `dispatch_status = "dispatched"`), lines `50-55` (`if existing.status == "queued" and (existing.celery_task_id is None or existing.dispatch_status != "dispatched")`) allow Thread B to call `_dispatch_outbox_job()` concurrently—double-incrementing `dispatch_attempts` and publishing duplicate Celery messages for the same job.

---

## 2. Exact Files and Functions Involved

| File | Function / Symbol | Role in Failure |
|---|---|---|
| [apps/api/src/routes/recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py#L142-L163) | `complete_upload()` | Invokes `rec_service.complete_upload()` (transaction 1) then `job_service.enqueue_recording_pipeline()` (transaction 2). |
| [backend/modules/recording/application/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py#L604-L800) | `RecordingService.complete_upload()` | Unblocks waiting `/complete` callers as soon as `upload_session.status == "completed"` commits. |
| [backend/modules/workflow_jobs/application/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py#L32-L152) | `WorkflowJobService.enqueue_recording_pipeline()`, `_dispatch_outbox_job()`, `enqueue_recording_deletion()` | Unlocked `SELECT`-then-`INSERT` races on `uq_async_job_runs_org_idem`; `_dispatch_outbox_job()` lacks atomic claim before broker publish. |
| [backend/modules/workflow_jobs/domain/models.py](file:///d:/CallSync/backend/modules/workflow_jobs/domain/models.py#L26-L33) | `AsyncJobRun` | Enforces `UniqueConstraint("organization_id", "idempotency_key", name="uq_async_job_runs_org_idem")`. Must **NOT** be weakened. |
| [apps/api/tests/test_step3_recording_and_workers.py](file:///d:/CallSync/apps/api/tests/test_step3_recording_and_workers.py#L466-L475) | `test_oversized_chunk_rejected_and_concurrent_completion_idempotent` | Concurrent `ThreadPoolExecutor(max_workers=2)` `/complete` calls exposing the race. |

---

## 3. Proposed Minimal Remediation (`PROPOSED` — Do Not Implement Until Approved)

Preserve `uq_async_job_runs_org_idem`, preserve tenant isolation, never add blind retry loops, and apply the smallest correct fix across two focused changes in [backend/modules/workflow_jobs/application/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py):

1. **Idempotent Unique-Constraint Recovery on Outbox Insert (`_get_or_create_outbox_job` helper for both `enqueue_recording_pipeline` and `enqueue_recording_deletion`):**
   - Attempt `session.add(job)` + `AuditService.record(...)` + `session.commit()` inside a single transaction.
   - Catch `sqlalchemy.exc.IntegrityError`:
     - Immediately execute `session.rollback()` (which cleanly rolls back both the duplicate `AsyncJobRun` and duplicate `AuditEvent`).
     - Query strictly scoped by `(AsyncJobRun.organization_id == organization_id, AsyncJobRun.idempotency_key == idempotency_key)`.
     - If no matching row exists, **re-raise the original `IntegrityError`** (guarantees unrelated constraint failures are never masked).
     - If the matching row exists, return/proceed with that canonical `AsyncJobRun`.
2. **Atomic Broker-Dispatch Claim in `_dispatch_outbox_job`:**
   - Replace the read-then-update of `dispatch_attempts` with a conditional `UPDATE`:
     ```python
     claim = session.execute(
         update(AsyncJobRun)
         .where(
             AsyncJobRun.id == job.id,
             AsyncJobRun.organization_id == job.organization_id,
             AsyncJobRun.status == "queued",
             AsyncJobRun.celery_task_id.is_(None),
             AsyncJobRun.dispatch_status.in_(["pending", "dispatch_failed"]),
         )
         .values(
             dispatch_status="dispatching",
             dispatch_attempts=AsyncJobRun.dispatch_attempts + 1,
         )
     )
     session.commit()
     ```
   - Only the caller with `claim.rowcount == 1` invokes `self._dispatcher.dispatch_*()`.
   - If `claim.rowcount != 1`, poll briefly (`session.expire_all()`, `50ms` steps up to a short bounded window while `dispatch_status == "dispatching"`) and return the persisted row (`dispatched` / `completed`) without issuing a second broker message or double-incrementing `dispatch_attempts`. *(And update `recover_unpublished_jobs` cleanly to recover stale `"dispatching"` rows if a process crashes mid-dispatch.)*
3. **Deterministic Concurrency Regression Test (`apps/api/tests/test_step3_recording_and_workers.py`):**
   - Retain `test_oversized_chunk_rejected_and_concurrent_completion_idempotent` AND add a deterministic `threading.Barrier(2)` test forcing two concurrent calls to enter `enqueue_recording_pipeline()` simultaneously after `SELECT`, asserting:
     - Both return HTTP `200` / identical `job.id`.
     - Exactly **1** `AsyncJobRun` row exists for `(organization_id, idempotency_key)`.
     - Exactly **1** `workflow_job.queued` `AuditEvent` is recorded.
     - Dispatcher is invoked **exactly 1 time**.

---

## 4. WSL2 and Redis Manual Setup Instructions (`BLOCKED` on Host Admin Elevation)

Because your agent session runs with a non-elevated Windows token, run Steps 1–4 yourself in PowerShell / Ubuntu:

1. **Install WSL2 and Ubuntu (Administrator PowerShell):**
   Right-click Windows Terminal / PowerShell → **Run as administrator**, then run:
   ```powershell
   wsl.exe --install
   ```
   *(Reboot Windows if prompted, then launch **Ubuntu** from Start Menu once to create your Linux username and password.)*

2. **Verify Ubuntu Is Running Under WSL Version 2 (PowerShell):**
   ```powershell
   wsl.exe -l -v
   ```
   Confirm `Ubuntu` is listed with `VERSION = 2`. If it shows `1`, convert it with:
   ```powershell
   wsl.exe --set-version Ubuntu 2
   ```

3. **Install Redis Inside Ubuntu (Ubuntu WSL2 Bash):**
   ```bash
   sudo apt update
   sudo apt install -y redis-server
   ```

4. **Start Redis and Verify Inside Ubuntu (Ubuntu WSL2 Bash):**
   ```bash
   sudo service redis-server start
   sudo service redis-server status
   redis-cli ping
   ```
   Expected output: `PONG`.

---

## 5. Windows-to-Redis Connectivity Validation (`NOT VERIFIED`)

Do **not** assume Windows reaches Redis just because `redis-cli ping` passes inside Ubuntu. Verify from **Windows PowerShell** inside `d:\CallSync` against `Settings.redis_url` (`redis://localhost:6379/0`):

```powershell
cd d:\CallSync
.\.venv\Scripts\python.exe -c "import redis; from backend.platform.config import get_settings; s = get_settings(); c = redis.Redis.from_url(s.redis_url, socket_connect_timeout=2, socket_timeout=2); print('URL:', s.redis_url, '| PING:', c.ping())"
.\.venv\Scripts\python.exe -c "from backend.platform.config import get_settings; from apps.worker.src.health import check_worker_health; print(check_worker_health(get_settings(), check_redis=True))"
```

Expected results:
- `PING: True`
- `{'status': 'ok', 'database': 'ok', 'redis': 'ok'}`

### Bind / Port Forwarding / Firewall Guidance *(Apply ONLY If Windows Cannot Connect)*
- Default Ubuntu `redis-server` listens on `127.0.0.1:6379`, and WSL2 normally forwards `localhost:6379` automatically to Windows.
- **Only if** Ubuntu `redis-cli ping` returns `PONG` **and** Windows Python fails (`ConnectionRefusedError` / `TimeoutError`):
  1. Verify nothing else on Windows holds port `6379`: `Get-NetTCPConnection -LocalPort 6379 -ErrorAction SilentlyContinue`.
  2. Check WSL2 `localhostForwarding` in `%UserProfile%\.wslconfig` (must not be `localhostForwarding=false`).
  3. Confirm Redis bind line inside Ubuntu (`grep ^bind /etc/redis/redis.conf`) still includes `127.0.0.1` (do **not** bind `0.0.0.0` with `protected-mode no` on untrusted networks). If mirrored mode or forwarding still fails after `wsl --shutdown`, connect via WSL's eth0 IP (`hostname -I`) or inspect Windows Defender / WSL firewall rules explicitly before modifying config.

---

## 6. Celery Worker & Beat Live Validation Procedure (`NOT VERIFIED`)

Configuration verified statically in [apps/worker/src/celery_app.py](file:///d:/CallSync/apps/worker/src/celery_app.py) (`ADR-007` baseline; active queues currently routed are `ai_processing` and `retention_deletion`):

### 6.1 Exact Commands to Run (Separate Windows PowerShell Terminals from `d:\CallSync`)
1. **Terminal 1 — Celery Worker (`--pool=solo` required on Windows):**
   ```powershell
   cd d:\CallSync
   .\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker --pool=solo -Q ai_processing,retention_deletion --loglevel=info
   ```
   Expected log line: `CallSync Celery worker is ready` and registered queues `ai_processing`, `retention_deletion`.

2. **Terminal 2 — Celery Beat Scheduler (`tmp/` is gitignored):**
   ```powershell
   cd d:\CallSync
   New-Item -ItemType Directory -Force tmp | Out-Null
   .\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app beat --loglevel=info --schedule=tmp/celerybeat-schedule
   ```
   Expected Beat schedules every `60.0s` (`recover-unpublished-outbox-jobs` -> `callsync.recover_unpublished_jobs`) and `900.0s` (`cleanup-abandoned-upload-sessions` -> `callsync.cleanup_abandoned_uploads`).

3. **Terminal 3 — Inspection & Live Execution Verification (`inspect` + Task Dispatch):**
   ```powershell
   cd d:\CallSync
   .\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app inspect active_queues
   .\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app inspect registered
   .\.venv\Scripts\python.exe -c "from apps.worker.src.tasks import recover_unpublished_jobs_task; r = recover_unpublished_jobs_task.apply_async(queue='ai_processing'); print('Task ID:', r.id, '| Result:', r.get(timeout=20))"
   ```
   Expected result: `recover_unpublished_jobs_task` executes asynchronously inside Terminal 1 worker (connecting to Supabase Dev DB cleanly without error) and returns `{'scanned': 0, 'dispatched': 0, 'failed': 0}` (preserving all DB data).

*(Note: `ADR-007` also lists logical future queues `recordings_validation`, `imports_exports`, and `notifications`; in the current Step 3 worker implementation, only `ai_processing` and `retention_deletion` have routed tasks.)*

---

## 7. Live SSE Validation Procedure (`NOT VERIFIED`)

Verified endpoint implementation in [apps/api/src/routes/events.py](file:///d:/CallSync/apps/api/src/routes/events.py): `GET /api/v1/events/stream` subscribes via `redis.asyncio` to `org:{organization_id}:events`.

Once FastAPI (`uvicorn`) and WSL2 Redis are running:
1. Start FastAPI (`uvicorn.exe apps.api.src.main:app --host 127.0.0.1 --port 8000`).
2. Authenticate (or use an authorized test org user with `recordings:read` and a scoped test script), open an SSE stream to `GET http://127.0.0.1:8000/api/v1/events/stream` (`Accept: text/event-stream`, `Authorization: Bearer <token>`):
   - Confirm immediate receipt of `event: connected` containing `{"organization_id": "...", "scope": "...", "channel": "org:...:events"}`.
   - Confirm `: keepalive` heartbeat arrives if idle past `~16s`.
   - Trigger `RedisPubSubEventPublisher(settings.redis_url).publish_org_event(...)` for a permitted recording vs an out-of-scope recording/other organization -> confirm permitted actor receives the filtered event while unauthorized scope/tenant events are suppressed cleanly.

---

## 8. Step 1A Finalization Acceptance Criteria

Step 1A may only be marked closed when **all 6 criteria** are verified:
1. **Full Backend Regression Suite Passes:** `.\.venv\Scripts\pytest.exe -v` reports `100%` pass (`0` failures, `0` skips), AND the deterministic barrier concurrency test + repeated runs of `test_oversized_chunk_rejected_and_concurrent_completion_idempotent` (e.g., 10x loop) pass every iteration.
2. **Alembic & Supabase Schema Unchanged & Healthy:** `.\.venv\Scripts\alembic.exe current` remains at `0004_step3_remediation (head)` with `39` tables and `0` accidental schema changes or data loss.
3. **Tenant Isolation Intact:** All `tests/tenant-isolation/` suites pass with zero relaxations to `uq_async_job_runs_org_idem` or `TenantQueryGuard`.
4. **Windows-to-Redis Verified:** `check_worker_health(get_settings(), check_redis=True)` returns `{'status': 'ok', 'database': 'ok', 'redis': 'ok'}`.
5. **Live Worker & Beat Verified:** Separate Celery Worker (`--pool=solo`) + Beat process start, accept tasks on `ai_processing` and `retention_deletion`, and query Supabase Dev DB without error.
6. **Live SSE Verified:** `GET /api/v1/events/stream` streams `event: connected`, `: keepalive`, and RBAC-scoped events over live WSL2 Redis Pub/Sub.

---

## 9. Remaining Blockers

1. **Manual Host Step (`BLOCKED`):** Administrator PowerShell execution of `wsl.exe --install` + Ubuntu `redis-server` setup by the Product Owner.
2. **Unapplied Concurrency Fix (`PROPOSED`):** `WorkflowJobService` race in `enqueue_recording_pipeline` / `_dispatch_outbox_job` / `enqueue_recording_deletion` awaiting Product Owner approval to implement.
3. **DB URI SSL Query Parameter (`RECOMMENDED`):** Add `?sslmode=require` (with adequate connect timeout) to `CALLSYNC_DATABASE_URL` in `apps/api/.env` at owner convenience.
4. **Deferred Until Step 1B Authorization:** Web-blocking backend endpoints (CRM `GET/{id}` & `PATCH`/archive, Password Reset, `legal_hold` API + `RecordingResponse` fields, recording match-candidates/re-link, and OpenAPI export).

---

**Stopped here per instructions. Requesting explicit Product Owner approval to:**
1. **Implement the proposed `WorkflowJobService` concurrency fix + deterministic barrier test (while you run `wsl.exe --install` + Redis setup on Windows), and then finish live Redis/Celery/SSE verification to close Step 1A completely.**
