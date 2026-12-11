# CallSync — Local Development Environment Readiness Report

**Assessment Date:** 2026-12-12  
**Strategy Policy:** `LOCAL FIRST -> VERIFY -> APPROVE -> PRODUCTION`  
**Secret Hygiene Confirmation:** Zero secrets, passwords, tokens, API keys, hostnames, or connection strings are printed in this report.

---

## 1. Executive Readiness Verdict

**Local Environment Readiness Verdict: `BLOCKED`**

While the local toolchains (Node `v24.19.0`, npm `11.17.0`, Python `3.13.5` `.venv`, hoisted Next.js `15.5.29`), offline backend suite (`46/46` passed), web static/test/build gates (`51/51` Vitest, `next build` exit `0`), and dedicated **Supabase Dev PostgreSQL** schema (`alembic_version = 0005_step1b_web_blocking_p0`, `42` public tables) are present, live local end-to-end integration is currently **BLOCKED** by:
1. **Local Redis (`127.0.0.1:6379`) Unreachable (`TimeoutError`):** No local Redis listener is active; WSL2 Ubuntu (`redis-server.service`) is stopped/inaccessible inside the current Windows session until started cleanly.
2. **PostgreSQL SSL Not Active (`SSL_IN_USE=False`):** `CALLSYNC_DATABASE_URL` in `apps/api/.env` omits `?sslmode=require` (`DB_QUERY_KEYS=[]`), and [database.py](file:///d:/CallSync/backend/platform/persistence/database.py#L14-L29) does not inject SSL parameters in code; live query `SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()` returned **`False`**.
3. **Private Supabase Storage Unconfigured (`BLOCKED`):** `CALLSYNC_SUPABASE_URL` and `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` are empty in `apps/api/.env`. Recording uploads/playback signed URLs raise `DependencyError` until dev storage credentials are set.
4. **Gemini AI & Brevo Email Unconfigured (`BLOCKED`):** `CALLSYNC_GEMINI_API_KEY` and `CALLSYNC_BREVO_API_KEY` are empty in `apps/api/.env`, blocking AI transcription/analysis workers and transactional invites/resets.

---

## 2. Environment Inventory

| Component | Version / Path / Status | Observed State |
|---|---|---|
| **OS** | Windows host (`WSL2 Ubuntu` documented in Step 1A for Redis `v=8.0.5`) | Local Windows native Redis binaries not installed on `PATH` |
| **Node.js / npm** | `v24.19.0` / `npm 11.17.0` | Installed & working |
| **Next.js Workspace** | `next@^15.3.1` (installed `15.5.29`), hoisted binary `node_modules/.bin/next.cmd` | Dependencies installed; `apps/web/.env.local` absent |
| **Python / venv** | Python `3.13.5` at `D:\CallSync\.venv\Scripts\python.exe` | `.venv` active with FastAPI, SQLAlchemy, Alembic (`heads` -> `0005_step1b_web_blocking_p0`), Celery, Redis, pytest |
| **Alembic** | `alembic.ini` -> `backend/migrations/env.py` (`Settings().database_url`) | Head revision `0005_step1b_web_blocking_p0 (head)` matches live Dev DB |
| **Ports `:3000`, `:8000`, `:6379`** | Probed on `127.0.0.1` | All `False` (no port conflicts; zero services currently running) |

---

## 3. Service-by-Service Readiness

### A. Next.js Web Application (`apps/web`) — **`READY WITH CONDITIONS`**
- **Configuration File:** `apps/web/.env.local` does **not** exist ([.env.example](file:///d:/CallSync/apps/web/.env.example) defines `CALLSYNC_API_BASE_URL`, `NEXT_PUBLIC_APP_NAME`).
- **Fallback Behavior:** [server.ts](file:///d:/CallSync/apps/web/src/lib/api/server.ts#L14-L19) defaults `CALLSYNC_API_BASE_URL` to `http://localhost:8000` cleanly. Creating `apps/web/.env.local` is recommended before dev launch so BFF target configuration is explicit.
- **Port:** `127.0.0.1:3000` is available.
- **Verification:** `typecheck:web` (`0`), `lint:web` (`0`), `test:web` (`51/51`, exit `0`), `build:web` (`0`).

### B. FastAPI Backend (`apps/api`) — **`READY WITH CONDITIONS`** *(depends on Redis & SSL fix)*
- **Configuration Source:** [settings.py](file:///d:/CallSync/backend/platform/config/settings.py) loads `apps/api/.env`, `apps/worker/.env`, `.env` (`env_prefix="CALLSYNC_"`).
- **Non-Secret Settings Observed via `get_settings()`:**
  - `ENV: development`, `JWT_CONFIGURED: True`, `CORS_ORIGINS: http://localhost:3000`.
  - API exposes `GET /health` (`{"status": "ok", "service": "callsync-api"}`) and `GET /api/v1/health` (`SELECT 1` DB readiness) in [health.py](file:///d:/CallSync/apps/api/src/routes/health.py#L1-L24), with CORS and routers wired in [main.py](file:///d:/CallSync/apps/api/src/main.py).
- **Port:** `127.0.0.1:8000` is available.
- **Offline Tests:** `.\.venv\Scripts\pytest.exe -q` -> **`46 passed in 92.17s`** (`EXIT_PYTEST=0`).

### C. Dedicated Supabase Dev PostgreSQL — **`READY WITH CONDITIONS` (`SSL_IN_USE=False`)**
- **Host Separation:** Verified `DB_HOST_IS_SUPABASE=True` (`DB_IS_LOCALHOST=False`, scheme `postgresql+psycopg`, port `5432`).
- **Live Non-Destructive Verification (Host Network):**
  - `DB_CONNECT=OK`, `SELECT_1=1`, `ALEMBIC_REV=0005_step1b_web_blocking_p0`, `PUBLIC_TABLES=42`.
- **SSL Blocker / Risk:** `DB_QUERY_KEYS=[]` in `apps/api/.env` omits `?sslmode=require` (documented in [apps/api/.env.example](file:///d:/CallSync/apps/api/.env.example)), resulting in **`SSL_IN_USE=False`** (`pg_stat_ssl.ssl`). Enforce `?sslmode=require` on `CALLSYNC_DATABASE_URL` in `apps/api/.env` immediately before live integration.

### D. Redis (`127.0.0.1:6379`) — **`BLOCKED`**
- **Settings:** `REDIS_SCHEME=redis`, `HOST=localhost`, `PORT=6379`.
- **Runtime Check:** `PORT_6379_OPEN=False`; `redis.Redis.from_url(...).ping()` raised `TimeoutError`.
- **Binary Check:** No native Windows `redis-server` or `redis-cli` installed; WSL2 Ubuntu holds Redis `v=8.0.5` (`redis-server.service`) per [CallSync_STEP1A_FINAL_READINESS_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1A_FINAL_READINESS_REPORT.md). Inside the agent sandbox `wsl.exe` returned `Wsl/E_ACCESSDENIED`. User must boot WSL2 Ubuntu (`wsl -d Ubuntu`) and confirm `redis-cli ping -> PONG` before launching FastAPI SSE or Celery.

### E. Celery Worker (`apps/worker`) — **`BLOCKED`** *(blocked by Redis & Storage/Gemini keys)*
- **Configuration:** [celery_app.py](file:///d:/CallSync/apps/worker/src/celery_app.py) defines queues `ai_processing` and `retention_deletion` plus Beat schedules `recover-unpublished-outbox-jobs` (60s) and `cleanup-abandoned-upload-sessions` (900s). `CELERY_BROKER_SET=True`, `CELERY_BACKEND_SET=True`, `CELERY_EAGER=False`.
- **`apps/worker/.env`:** Not present (expected fallback to `apps/api/.env` via `settings.py`).
- **Windows Pool Constraint:** Must run with `--pool=solo` on Windows.

### F. Private Supabase Storage — **`BLOCKED` (Unconfigured)**
- **Env Status:** `CALLSYNC_SUPABASE_URL` and `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` are empty in `apps/api/.env` (`SUPABASE_URL_SET=False`, `SUPABASE_KEY_SET=False`); `CALLSYNC_STORAGE_BUCKET=callsync-recordings`.
- **Adapter Impact:** [SupabaseStorageAdapter](file:///d:/CallSync/backend/modules/recording/adapters/supabase_storage.py#L31-L33) raises `DependencyError("Private Supabase Storage is not configured.")` on signed playback URLs or chunk assembly uploads. Bucket must remain **private** (never public) using the **dev** Supabase project's service-role key on backend/worker only.

### G. Gemini AI & Brevo Email — **`BLOCKED` (Unconfigured)**
- **Gemini:** `CALLSYNC_GEMINI_API_KEY` is empty (`GEMINI_KEY_SET=False`). Configured models: `gemini-3.5-transcribe` and `gemini-3.8-flash` (verify configured model availability/quota cleanly once dev API key is added).
- **Brevo:** `CALLSYNC_BREVO_API_KEY` is empty (`BREVO_KEY_SET=False`). [BrevoEmailAdapter](file:///d:/CallSync/backend/modules/notifications/adapters/brevo.py#L28-L35) returns `EmailSendResult(accepted=False, error_message="Brevo API key is not configured.")`.

---

## 4. Exact Env Variable Audit (Key Names Only — Zero Values Printed)

Comparing `apps/api/.env` against `apps/api/.env.example` (`37` total keys):
- **Non-empty (`32` keys):** `CALLSYNC_ENV`, `CALLSYNC_APP_NAME`, `CALLSYNC_API_V1_PREFIX`, `CALLSYNC_DATABASE_URL` *(needs `?sslmode=require`)*, `CALLSYNC_DB_MAX_OVERFLOW`, `CALLSYNC_DB_POOL_TIMEOUT_SECONDS`, `CALLSYNC_JWT_SECRET`, `CALLSYNC_JWT_ALGORITHM`, `CALLSYNC_ACCESS_TOKEN_EXPIRE_MINUTES`, `CALLSYNC_REFRESH_TOKEN_EXPIRE_DAYS`, `CALLSYNC_CORS_ORIGINS`, `CALLSYNC_LOG_LEVEL`, `CALLSYNC_BREVO_SENDER_EMAIL`, `CALLSYNC_BREVO_SENDER_NAME`, `CALLSYNC_WEB_APP_URL`, `CALLSYNC_SUPABASE_STORAGE_BUCKET`, `CALLSYNC_STORAGE_SIGNED_URL_TTL_SECONDS`, `CALLSYNC_MAX_RECORDING_SIZE_BYTES`, `CALLSYNC_MAX_CHUNK_SIZE_BYTES`, `CALLSYNC_MAX_RECORDING_DURATION_MS`, `CALLSYNC_DEFAULT_RETENTION_DAYS`, `CALLSYNC_REDIS_URL`, `CALLSYNC_CELERY_BROKER_URL`, `CALLSYNC_CELERY_RESULT_BACKEND`, `CALLSYNC_CELERY_TASK_ALWAYS_EAGER`, `CALLSYNC_GEMINI_TRANSCRIPTION_MODEL`, `CALLSYNC_GEMINI_ANALYSIS_MODEL`, `CALLSYNC_GEMINI_TIMEOUT_SECONDS`, `CALLSYNC_GEMINI_INLINE_AUDIO_MAX_BYTES`, `CALLSYNC_GEMINI_SEGMENT_DURATION_MS`, `CALLSYNC_GEMINI_SEGMENT_OVERLAP_MS`, `CALLSYNC_GEMINI_PROMPT_VERSION`.
- **Present but empty (`4` keys):** `CALLSYNC_BREVO_API_KEY`, `CALLSYNC_SUPABASE_URL`, `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY`, `CALLSYNC_GEMINI_API_KEY`.
- **Missing key (`1` key — uses Pydantic default):** `CALLSYNC_DB_POOL_SIZE`.
- **Web (`apps/web/.env.local`):** File missing; optional for defaults (`CALLSYNC_API_BASE_URL`, `NEXT_PUBLIC_APP_NAME`), recommended to copy from [apps/web/.env.example](file:///d:/CallSync/apps/web/.env.example).

---

## 5. Dependency-Aware Startup Sequence & Port Matrix

| Order | Service | Expected Address | Prerequisites | Startup Command | Health Check | Current Status |
|---:|---|---|---|---|---|---|
| **1** | **Supabase Dev DB** | Remote HTTPS / `5432` | Add `?sslmode=require` to `CALLSYNC_DATABASE_URL` | Managed external dev project | `.\.venv\Scripts\alembic.exe current` & `GET /api/v1/health` | Reachable (`0005`), **SSL missing** |
| **2** | **Redis (WSL2 Ubuntu)** | `127.0.0.1:6379` | WSL2 Ubuntu running | `wsl -d Ubuntu -- sudo systemctl start redis-server` *(or keep Ubuntu open)* | `wsl -d Ubuntu -- redis-cli ping` (`PONG`) | **BLOCKED (stopped)** |
| **3** | **FastAPI API** | `http://127.0.0.1:8000` | Dev DB (SSL), Redis, `apps/api/.env` | `.\.venv\Scripts\uvicorn.exe apps.api.src.main:app --host 127.0.0.1 --port 8000 --reload` | `curl http://127.0.0.1:8000/api/v1/health` -> `{"status":"ready","database":"ok"}` | Ready to launch once #1/#2 fixed |
| **4** | **Celery Worker** | Background process | Redis (`:6379`), Dev DB, Storage & Gemini keys | `.\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker -Q ai_processing,retention_deletion --pool=solo --loglevel=info` | `.\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app inspect ping` | **BLOCKED (Redis + cloud dev keys)** |
| **5** | **Next.js Web (`@callsync/web`)** | `http://localhost:3000` | `apps/web/.env.local` (`CALLSYNC_API_BASE_URL=http://localhost:8000`), FastAPI `:8000` | `npm.cmd run dev:web` *(or `npm.cmd --workspace=@callsync/web run start` after build)* | Open `http://localhost:3000` (`200 OK`) | Ready to launch |

---

## 6. Remediation Actions Before Live E2E Testing

1. **Enforce PostgreSQL TLS (`apps/api/.env`):** Append `?sslmode=require` to `CALLSYNC_DATABASE_URL` (development Supabase project only) and verify `pg_stat_ssl.ssl = True`.
2. **Start Local Redis via WSL2 Ubuntu:** Ensure Ubuntu `redis-server` responds `PONG` on `127.0.0.1:6379` (loopback bind only).
3. **Populate Development-Only Cloud Credentials (`apps/api/.env`):**
   - `CALLSYNC_SUPABASE_URL` & `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` from the dedicated **Development** Supabase project (ensure `callsync-recordings` bucket exists and is **Private**).
   - `CALLSYNC_GEMINI_API_KEY` (dev quota key) for AI transcription/analysis verification.
   - `CALLSYNC_BREVO_API_KEY` (sandbox/dev key) for invitation & password-reset flows (or test only safe internal test mailboxes).
4. **Create `apps/web/.env.local`:** Copy [apps/web/.env.example](file:///d:/CallSync/apps/web/.env.example) (`CALLSYNC_API_BASE_URL=http://localhost:8000`).
5. Optionally add `CALLSYNC_DB_POOL_SIZE=5` to `apps/api/.env` for parity with `.env.example`.
