# CallSync — Step 1A Execution Report

**Execution Date:** 2026-12-10  
**Authorized Scope:** Step 1A only (config loading fix without duplicating secrets, WSL2/Redis attempt, verified Supabase Development migrations `0001`–`0004`, live smoke verification, zero Step 1B/feature edits).  
**Governing Safeguards Followed:** Zero `.env` secret values read, duplicated, or exposed; zero production DB access; zero destructive database operations (`0` downgrades, `0` drops).

---

## 1. Executive Summary

| Gate / Workstream | Status | Key Observed Result |
|---|---|---|
| **Safeguard 1 — Env Config Loading Fix** | **PASS (Verified)** | Updated [settings.py](file:///d:/CallSync/backend/platform/config/settings.py) & [env.py](file:///d:/CallSync/backend/migrations/env.py) so `uvicorn`, `celery`, and `alembic` resolve `apps/api/.env` automatically from repo root and normalize `postgresql://` -> `postgresql+psycopg://` with zero `.env` duplication. |
| **Safeguard 2 — WSL2 & Local Redis Install** | **BLOCKED (Admin Elevation Required)** | `wsl.exe --install` failed (`exit code 1`) because the execution shell runs under a non-elevated Medium Integrity token (`BUILTIN\Administrators ... Group used for deny only`); `redis://localhost:6379/0` remains unreachable. |
| **Safeguard 3 & 4 — Dev DB Pre-Check & Migrations `0001`–`0004`** | **PASS (Verified Live on Supabase Dev)** | Confirmed `env=development`, `aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres`, `0` pre-existing tables (`alembic current` empty). Ran `alembic upgrade head` (`2m32s`, exit `0`) -> `0004_step3_remediation (head)`, `39` public tables, `pg_trgm 1.6`, `20` `jsonb` cols (`0` `json`), `4` `gin_trgm_ops` indexes. |
| **Safeguard 5 — Live FastAPI + Supabase Smoke Test** | **PASS (Verified Live)** | Live `uvicorn` HTTP server returned `200` on `/health`, `200 {'status': 'ready', 'database': 'ok'}` on `/api/v1/health` (`19.88s` initial WAN cold connect), and `401 AUTHENTICATION_FAILED` on `/api/v1/auth/me`. `check_worker_health(..., check_redis=False)` returned `{'status': 'ok', 'database': 'ok', 'redis': 'skipped'}`. |
| **Safeguard 5 — Offline `pytest -v` Regression Suite** | **37 PASSED, 1 FAILED** | `test_alembic_upgrade_and_downgrade_roundtrip` and 36 other tests passed after edits (`36.49s`). `test_oversized_chunk_rejected_and_concurrent_completion_idempotent` failed due to a SQLite concurrency race inside `POST /complete` -> `enqueue_recording_pipeline` (`UNIQUE(organization_id, idempotency_key)`). |
| **Safeguard 5 — Live Redis, Celery Worker, Beat & SSE** | **BLOCKED / NOT VERIFIED** | Blocked until WSL2 + `redis-server` are installed via an Administrator PowerShell on host. |

---

## 2. Changes Made (Strict Config Loading Only)

1. [backend/platform/config/settings.py](file:///d:/CallSync/backend/platform/config/settings.py)
   - Anchored `_REPO_ROOT = Path(__file__).resolve().parents[3]` and configured `SettingsConfigDict.env_file` as `(_REPO_ROOT / "apps" / "api" / ".env", _REPO_ROOT / "apps" / "worker" / ".env", _REPO_ROOT / ".env")` so running commands from `d:\CallSync` picks up the existing `apps/api/.env` without copying secrets to a second `.env` file (while `os.environ` and root `.env` still take higher precedence if set).
   - Added `normalize_database_url()` validator so `postgres://` and bare `postgresql://` URIs explicitly use `postgresql+psycopg://` (matching `psycopg==3.3.10`).
2. [backend/migrations/env.py](file:///d:/CallSync/backend/migrations/env.py)
   - Updated `get_url()` to bypass `alembic.ini`'s placeholder `_ALEMBIC_PLACEHOLDER_URL` (`postgresql+psycopg://postgres:postgres@localhost:5432/callsync`) and fall back to `get_settings().database_url`, while still honoring `CALLSYNC_DATABASE_URL` env overrides and explicit test overrides (`test_alembic_upgrade_and_downgrade_roundtrip`).

---

## 3. Commands Executed & Verification Evidence

| Action | Command / Method | Result & Observed Output |
|---|---|---|
| **Config loading check (masked)** | `get_settings()` from CWD `d:\CallSync` | `CWD get_settings() -> env: development scheme: postgresql+psycopg host: aws-1-ap-southeast-2.pooler.supabase.com port: 5432 db: /postgres jwt_custom: True` |
| **Privilege & WSL2 check** | `wsl.exe --status`, `whoami /groups`, `wsl.exe --install` (sandboxed & `BypassSandbox: true`) | `exit code 1`: `The Windows Subsystem for Linux is not installed.` (`BUILTIN\Administrators` marked `Group used for deny only` -> UAC Administrator elevation required). |
| **Pre-migration dev DB safety check** | `.\.venv\Scripts\alembic.exe current` + `SELECT count(*) FROM pg_tables WHERE schemaname='public'` | `CALLSYNC_ENV=development`, `pg_tables count: 0`, empty revision (`alembic_version` absent) -> verified blank development Supabase DB, zero production tables. |
| **Apply Alembic migrations `0001`–`0004`** | `.\.venv\Scripts\alembic.exe upgrade head` (`BypassSandbox: true`) | `exit code 0` (`Duration: 2m32s`): ran `0001_step1_core` -> `0002_step2_org_crm` -> `0003_step3_rec_ai_review` -> `0004_step3_remediation`. |
| **Verify head revision** | `.\.venv\Scripts\alembic.exe current` (`BypassSandbox: true`) | `0004_step3_remediation (head)` (`exit code 0`). |
| **Verify PostgreSQL schema artifacts** | SQLAlchemy inspection against `get_settings()` (`BypassSandbox: true`) | `Public tables count: 39`, `pg_trgm installed: [('pg_trgm', '1.6')]`, `GIN trigram indexes: ['ix_crm_accounts_name_trgm', 'ix_crm_contacts_name_trgm', 'ix_crm_leads_name_trgm', 'ix_crm_opps_title_trgm']`, `JSONB cols: 20 \| JSON cols: 0`. |
| **Live Uvicorn HTTP smoke test** | Spawned `python -m uvicorn apps.api.src.main:app --host 127.0.0.1 --port 8765`, probed HTTP, terminated cleanly | `GET /health` -> `200 {'status': 'ok', 'service': 'callsync-api'}`; `GET /api/v1/health` -> `200 {'status': 'ready', 'database': 'ok'}` (`19.88s` initial pool connect); `GET /api/v1/auth/me` -> `401 AUTHENTICATION_FAILED`. |
| **Worker health check** | `check_worker_health(get_settings(), ...)` | `check_redis=False`: `{'status': 'ok', 'database': 'ok', 'redis': 'skipped'}`; `check_redis=True`: `{'status': 'degraded', 'database': 'ok', 'redis': 'unreachable'}`. |
| **Post-edit offline pytest suite** | `.\.venv\Scripts\pytest.exe -v` (`BypassSandbox: true`) | **`37 passed, 1 failed in 36.49s`** (detailed below). |

---

## 4. Test Failure & Remaining Blockers

### 4.1 Observed Pytest Race Failure (Not Edited Under Step 1A Freeze)
- **Failing Case:** `apps/api/tests/test_step3_recording_and_workers.py::test_oversized_chunk_rejected_and_concurrent_completion_idempotent`
- **Observed Error:** `sqlalchemy.exc.IntegrityError: (sqlite3.IntegrityError) UNIQUE constraint failed: async_job_runs.organization_id, async_job_runs.idempotency_key`
- **Root Cause Observed:** In [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py#L142-L163), `rec_service.complete_upload(...)` executes and commits, and then `job_service.enqueue_recording_pipeline(...)` runs outside `complete_upload`'s lock. When two `ThreadPoolExecutor` threads complete `/complete` concurrently, both can call `enqueue_recording_pipeline`, observe `existing is None` simultaneously, and race on `INSERT INTO async_job_runs`. *(Left unedited because Step 1A explicitly prohibited backend feature/logic remediation before Step 1B approval.)*

### 4.2 Remaining Blockers
1. **Host Administrator Action Needed for WSL2 + Redis:** `wsl --install` requires an **Administrator PowerShell** (+ potential Windows reboot) followed by installing/starting `redis-server` in Ubuntu. Until completed, live **Redis**, **Celery Worker**, **Celery Beat**, and **Redis Pub/Sub SSE** cannot run.
2. **DB URI SSL Query Parameter:** `apps/api/.env` currently omits `?sslmode=require` (`has_sslmode=False`; earlier `connect_timeout=8` probe with `sslmode="require"` hit 4s/IP timeout over `ap-southeast-2` round-robin DNS; user may add `?sslmode=require` explicitly in `apps/api/.env` if desired alongside a higher connect timeout or keep default TLS testing when running migrations/API).
3. **Cold WAN Latency Note:** Sydney (`aws-1-ap-southeast-2`) initial connection took `19.88s` on cold `QueuePool` startup (`httpx` / client health checks using `< 10s` timeout should allow warm connections or `>= 20s` cold startup timeout).
4. **Step 1B Backend Gaps & Step 4 Gate:** Unchanged (`CRM PATCH/archive`, CRM single-record `GET`, `Password Reset`, `legal_hold` toggle + `RecordingResponse` enrichment, `recording_match_candidates`/re-link, and the `enqueue_recording_pipeline` concurrency guard).

---

## 5. Exact Remaining Manual Actions Before / Alongside Step 1B

1. In an **Administrator PowerShell** on your Windows laptop:
   ```powershell
   wsl.exe --install
   ```
   *(Reboot Windows if prompted, launch Ubuntu once to finish Linux user setup, then run:)*
   ```bash
   sudo apt update && sudo apt install -y redis-server
   sudo service redis-server start
   redis-cli ping
   ```
2. *(After Redis is running `PONG`, verify Worker + Beat + SSE live smoke test with:)*
   - `.\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker --pool=solo -B --schedule=tmp/celerybeat-schedule -Q ai_processing,retention_deletion --loglevel=info`
   - `check_worker_health(get_settings(), check_redis=True)` -> expects `{'status': 'ok', 'database': 'ok', 'redis': 'ok'}`.

---

**Step 1A is stopped here. Requesting Product Owner approval before starting Step 1B (including the `enqueue_recording_pipeline` concurrency race fix and Web-blocking backend endpoints).**
