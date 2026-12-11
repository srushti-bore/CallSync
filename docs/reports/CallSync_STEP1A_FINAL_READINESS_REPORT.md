# CallSync — Step 1A Final Readiness Report (WSL2, Redis & Live Infrastructure)

**Report Date:** 2026-12-10  
**Scope:** Closure of **Step 1A: Environment, Supabase Dev PostgreSQL, Outbox Concurrency, WSL2, Redis, Celery Worker/Beat, Pub/Sub & SSE Readiness**.  
**Strict Boundary Compliance:** Zero `.env` secrets modified or exposed; zero database migrations edited or downgraded; zero destructive DB operations (`0` leftover test rows in Supabase Dev DB); zero Step 1B backend features implemented; zero `apps/web/` or `apps/android/` files initialized.

---

## 1. Executive Acceptance Verdict: **`PASS — STEP 1A CLOSED`**

| Acceptance Gate | Classification | Verified Evidence |
|---|---|---|
| **1. WSL2 & Ubuntu Distribution** | **`VERIFIED`** | Windows `26H2` (`Build 26300.9974`), `HypervisorPresent: True`, `* Ubuntu` (`Running`, WSL Version `2`, default version `2`), **Ubuntu `26.04.1 LTS (Resolute Raccoon)`**. |
| **2. Ubuntu Redis Install & Security** | **`VERIFIED`** | `/usr/bin/redis-server` **`v=8.0.5`** running via `redis-server.service`; `bind 127.0.0.1 -::1`, `protected-mode yes` (loopback-only, not `0.0.0.0`); `redis-cli ping` → **`PONG`**. |
| **3. Windows-to-Redis Connectivity** | **`VERIFIED`** | Windows Python connected to `redis://localhost:6379/0`: `PING: True`, `SET/GET/DEL` round-trip `b'ok'`, `check_worker_health(..., check_redis=True)` → **`{'status': 'ok', 'database': 'ok', 'redis': 'ok'}`**. |
| **4. Live Celery Worker & Beat** | **`VERIFIED`** | Started `--pool=solo` Worker (`ai_processing`, `retention_deletion`) + Beat (`recover-unpublished-outbox-jobs` 60s, `cleanup-abandoned-upload-sessions` 900s); verified all 4 tasks, live DB task execution on both queues, safe error handling, and worker ping survival. |
| **5. Live Redis Pub/Sub & SSE** | **`VERIFIED`** | Direct Redis Pub/Sub cross-tenant isolation (`Org A = 1, Org B = None`); live Uvicorn `GET /api/v1/events/stream` over real WSL2 Redis (`unauth=401`, `cross-tenant=403`, `Emp1=1 scoped event`, `Emp2=0 intra-tenant`, `OrgB=0`). |
| **6. Full Backend Regression Suite** | **`VERIFIED`** | `.\.venv\Scripts\pytest.exe -v` → **`39 passed in 44.64s`** (`0` failures, `0` skips; includes all cross-tenant & intra-tenant isolation tests). |
| **7. Deterministic Concurrency Suite** | **`VERIFIED`** | Repeated 5x (`5/5 PASSED`) after prior 10x verification (`10/10 PASSED`) covering both pipeline & deletion outbox barriers + concurrent `/complete`. |
| **8. Supabase Dev DB & Alembic** | **`VERIFIED`** | `alembic current` → **`0004_step3_remediation (head)`**; `tables=39`, `pg_trgm 1.6`, `20` `jsonb` cols, `4` GIN indexes, **`organizations=0, recordings=0, async_job_runs=0`** (clean dev DB). |
| **9. Optional Live Cloud Providers** | **`NOT VERIFIED`** *(Intentional / Optional)* | `CALLSYNC_GEMINI_API_KEY`, `CALLSYNC_SUPABASE_URL`/`SERVICE_ROLE_KEY`, and `CALLSYNC_BREVO_API_KEY` remain blank/unconfigured per Step 1A scope. |
| **10. Step 1B & Step 4 Client Apps** | **`NOT APPLICABLE`** *(Deferred Pending Approval)* | Intentionally excluded from Step 1A (`apps/web/` and `apps/android/` contain only `.gitkeep`). |

---

## 2. WSL2, Ubuntu & Redis Verification Evidence

### 2.1 Windows Host & WSL2 Inspection (`VERIFIED`)
- **Host OS:** `Windows 10 Home Single Language`, `DisplayVersion 26H2`, `CurrentBuild 26300.9974`
- **CPU & Virtualization:** `11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz`, `HypervisorPresent: True` (`systeminfo`: *"A hypervisor has been detected."*)
- **`wsl.exe --list --verbose` Output:**
  - `* Ubuntu | Running | Version 2` (Default Distribution: `Ubuntu`, Default Version: `2`)
- **Ubuntu OS Release (`/etc/os-release`):**
  - `PRETTY_NAME="Ubuntu 26.04.1 LTS"`, `VERSION="26.04.1 LTS (Resolute Raccoon)"`

### 2.2 Redis Installation & Security Configuration Inside Ubuntu (`VERIFIED`)
- **Service State:** `redis-server.service` loaded, enabled, `Active: active (running)`, PID `1129`, listening strictly on `127.0.0.1:6379`.
- **Version & Security Audit:**
  - `redis-server --version`: `Redis server v=8.0.5`
  - `redis-cli ping`: `PONG`
  - `redis-cli config get bind`: `127.0.0.1 -::1` *(no public `0.0.0.0` exposure)*
  - `redis-cli config get protected-mode`: `yes`

### 2.3 Windows-to-Redis Connectivity (`VERIFIED`)
Verified from Windows Python inside `d:\CallSync\.venv` against `Settings.redis_url` (`redis://localhost:6379/0`):
- `redis.Redis.from_url(s.redis_url, socket_connect_timeout=2, socket_timeout=2).ping()` → **`True`**
- `SET callsync:step1a:probe ok EX 10` / `GET` → **`b'ok'`** (deleted cleanly afterward)
- `check_worker_health(get_settings(), check_redis=True)` → **`{'status': 'ok', 'database': 'ok', 'redis': 'ok'}`**
- *(No manual WSL2 firewall or `.wslconfig` workarounds were needed; WSL2 localhost forwarding worked out-of-the-box.)*

---

## 3. Live Celery Worker & Beat Validation (`VERIFIED`)

Executed live Worker (`--pool=solo`) + live Beat (`--schedule=tmp/celerybeat-schedule`) processes on Windows connected to WSL2 Redis (`redis://localhost:6379/0`) and Supabase Development PostgreSQL:

| Verification Check | Observed Result |
|---|---|
| **Worker Startup** | `CallSync Celery worker is ready` |
| **Beat Startup** | `beat: Starting...` |
| **Active Queues (`inspect active_queues`)** | `['ai_processing', 'retention_deletion']` (`ADR-007` implemented queues) |
| **Registered Tasks (`inspect registered`)** | `callsync.cleanup_abandoned_uploads`, `callsync.execute_recording_deletion`, `callsync.process_recording_pipeline`, `callsync.recover_unpublished_jobs` |
| **Beat Schedules (`beat_schedule`)** | `recover-unpublished-outbox-jobs` (`60.0s` → `callsync.recover_unpublished_jobs`), `cleanup-abandoned-upload-sessions` (`900.0s` → `callsync.cleanup_abandoned_uploads`) |
| **Safe DB Task — `ai_processing`** | `recover_unpublished_jobs_task` executed on live Worker against Supabase Dev DB → **`{'scanned': 0, 'dispatched': 0, 'failed': 0}`** |
| **Safe DB Task — `retention_deletion`** | `cleanup_abandoned_uploads_task` executed on live Worker against Supabase Dev DB → **`{'cleaned_sessions': 0}`** |
| **Error Handling — Nonexistent Org** | `process_recording_pipeline_task(uuid4(), uuid4())` checked `Organization` on Supabase Dev DB and exited safely → **`{'status': 'aborted', 'reason': 'invalid_or_inactive_organization'}`** |
| **Error Handling — Invalid Payload** | `process_recording_pipeline_task('invalid-uuid', 'invalid-uuid')` recorded Celery `FAILURE` (`ValueError`) without crashing `--pool=solo` worker (`inspect ping` → `[{'step1a_worker@...': {'ok': 'pong'}}]`) |

*(All temporary worker/beat logs and `tmp/celerybeat-schedule*` files were removed cleanly after verification.)*

---

## 4. Redis Pub/Sub & Live SSE Validation (`VERIFIED`)

1. **Direct Redis Pub/Sub Cross-Tenant Channel Test:**
   - `RedisPubSubEventPublisher('redis://localhost:6379/0').publish_org_event(...)` delivered `recording.job_queued` to subscriber `org:{org_a}:events` (`PASS`) while subscriber `org:{org_b}:events` received **`None`**.
2. **Live Uvicorn `GET /api/v1/events/stream` Over Real WSL2 Redis Pub/Sub:**
   - Using real `uvicorn` on `127.0.0.1:8766` wired to live WSL2 Redis (`aioredis`, no `sse_pubsub_factory` fake) and an isolated temporary SQLite test DB (`0` rows touched in Supabase Dev):
     - Unauthenticated request → **`401 AUTHENTICATION_FAILED`**
     - Cross-tenant `X-Organization-ID` spoof (`Org B` → `Org A`) → **`403 Forbidden`**
     - Concurrent live SSE streams (`Employee 1`, `Employee 2` w/ `scope="assigned"`, and `Owner B`): on real Redis publish of `recording.job_queued` for Employee 1's recording → **`Employee 1 = 1 event`**, **`Employee 2 = 0` (server-side RBAC filtered)**, **`Owner B = 0` (cross-tenant isolated)**.
3. **Live Uvicorn Pointing at Live Supabase Dev DB + WSL2 Redis (`127.0.0.1:8767`):**
   - `GET /health` → **`{'status': 'ok', 'service': 'callsync-api'}`**
   - `GET /api/v1/health` → **`{'status': 'ready', 'database': 'ok'}`**
   - `GET /api/v1/events/stream` (unauthenticated) → **`401`**

---

## 5. Final Regression, Supabase DB & Alembic Acceptance (`VERIFIED`)

| Check | Exact Command | Exact Output |
|---|---|---|
| **Full Backend Regression Suite** | `.\.venv\Scripts\pytest.exe -v` | **`39 passed in 44.64s`** |
| **Repeated Concurrency Verification** | `pytest -k "test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion or test_oversized_chunk_rejected_and_concurrent_completion_idempotent" -q` (5x loop) | **`5/5 PASSED`** *(plus prior 10/10 pass)* |
| **Alembic Revision** | `alembic current` | **`0004_step3_remediation (head)`** |
| **Supabase Dev DB State** | SQLAlchemy inspection (`pg_tables`, row counts) | **`tables=39, organizations=0, recordings=0, async_job_runs=0`** |
| **Worker DB + Redis Check** | `check_worker_health(get_settings(), check_redis=True)` | **`{'status': 'ok', 'database': 'ok', 'redis': 'ok'}`** |

---

## 6. Changed Files & Configuration Across Step 1A

*(No new source files were modified in this final WSL2/Redis/live verification pass beyond archived prompts and this report; all prior Step 1A edits remained intact and verified:)*

| File | Step 1A Change Summary |
|---|---|
| [settings.py](file:///d:/CallSync/backend/platform/config/settings.py) | Added repo-root anchored `env_file` tuple (`apps/api/.env`, `apps/worker/.env`, `.env`) + `normalize_database_url` (`postgresql+psycopg://`) without duplicating `.env` secrets. |
| [env.py](file:///d:/CallSync/backend/migrations/env.py) | Bypassed `alembic.ini` placeholder URL to resolve `get_settings().database_url` cleanly while preserving test overrides. |
| [workflow_jobs/application/service.py](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py) | Added savepoint-guarded `_get_or_create_outbox_job()`, unified `_enqueue_and_dispatch()`, atomic `"dispatching"` claim, `.execution_options(synchronize_session=False)`, and stale-claim recovery in `recover_unpublished_jobs()`. |
| [test_step3_recording_and_workers.py](file:///d:/CallSync/apps/api/tests/test_step3_recording_and_workers.py) | Added `test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion()` (`threading.Barrier(2)`). |
| [step1a-wsl2-redis-live-finalization-prompt.md](file:///d:/CallSync/prompt/step1a-wsl2-redis-live-finalization-prompt.md) | Archived prompt in `prompt/`. |
| [CallSync_STEP1A_FINAL_READINESS_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1A_FINAL_READINESS_REPORT.md) | This final Step 1A closure report. |

---

## 7. Remaining Risks & Next Phase Gate

1. **Optional Live Cloud Keys (`NOT VERIFIED` — Intentional):** `CALLSYNC_GEMINI_API_KEY`, `CALLSYNC_SUPABASE_URL` / `SERVICE_ROLE_KEY`, and `CALLSYNC_BREVO_API_KEY` remain blank in `apps/api/.env`; live Gemini audio/WER, private Supabase Storage bucket ACLs, and Brevo live delivery will be verified when those keys are supplied.
2. **DB URI SSL Query Parameter (Low Hygiene Note):** `apps/api/.env` omits `?sslmode=require` on `CALLSYNC_DATABASE_URL`; recommended when configuring staging/production or enforcing strict TLS verify.
3. **Host Redis Runtime Note:** Inside WSL2 Ubuntu, `redis-server.service` (`systemd`) is running (`127.0.0.1:6379`); when starting a fresh Windows dev session after host sleep/reboot, ensure Ubuntu WSL2 is running so `localhost:6379` stays reachable.
4. **Next Approved Phase Gate — Step 1B:** All Step 1A backend foundation, local dev DB/Redis/Celery/SSE, and concurrency criteria are now **`PASS`**. Awaiting explicit Product Owner approval to begin **Step 1B** (closing reconciled Web-blocking backend endpoints before starting the Step 4 Next.js Web Admin Dashboard).
