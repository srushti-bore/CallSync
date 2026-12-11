# CallSync — Local Development Environment Reference

**Source of Truth:** `backend/platform/config/settings.py` (`Settings` class, `env_prefix="CALLSYNC_"`, `env_file=".env"`).  
**Database Architecture:** Remote dedicated **Supabase Development PostgreSQL** project via **Session Pooler (`:5432`)** for local runtime, while offline `pytest` preserves isolated SQLite fixtures.  
Never commit `.env` files containing real credentials (`.gitignore` already ignores `.env` and `.env.*`).

---

## 1. Execution Mode Comparison (Offline Tests vs. Local Hybrid Dev Mode)

| Capability | Automated `pytest` Mode (`conftest.py`) | Local Hybrid Dev Mode (`.env`) |
|---|---|---|
| **Database** | Isolated temp SQLite file per test (`0001` → `0004`) | **Remote dedicated Supabase Dev PostgreSQL** via Session Pooler (`:5432`, SSL) |
| **Migrations** | Automatic via `command.upgrade(..., "head")` | Manual via `.\.venv\Scripts\alembic.exe upgrade head` (with `$env:CALLSYNC_DATABASE_URL` exported) |
| **Background Tasks** | `CALLSYNC_CELERY_TASK_ALWAYS_EAGER=true` (in-process) | `CALLSYNC_CELERY_TASK_ALWAYS_EAGER=false` + WSL2 Redis + Windows Celery `--pool=solo` + Beat |
| **SSE Pub/Sub** | `InMemoryEventBus` / fake async pubsub override | Local WSL2 Redis Pub/Sub on `org:{organization_id}:events` |
| **Object Storage** | `InMemoryStorageAdapter` (`httpx.MockTransport` for tests) | **Optional** (`blank` by default until testing live `SupabaseStorageAdapter`) |
| **Email** | `FakeEmailAdapter` | **Optional** (`blank` by default; `BrevoEmailAdapter` returns failed delivery safely without crashing) |
| **AI / STT** | `MockAIProvider` / mocked `google-genai` client | **Optional** (`blank` by default until testing live `CALLSYNC_GEMINI_API_KEY`) |

---

## 2. Exact Environment Variables & Local Configuration

All variables below map directly to fields on `Settings` (`backend/platform/config/settings.py`).

### Core, Supabase Dev Database & Auth

| Variable Name | `Settings` Default | Recommended Local `.env` Value | Notes |
|---|---|---|---|
| `CALLSYNC_ENV` | `"development"` | `development` | Allowed: `development`, `test`, `staging`, `production`. Never default local dev to `production`. |
| `CALLSYNC_APP_NAME` | `"CallSync API"` | `CallSync API` | FastAPI OpenAPI title (`/docs` enabled when `env != "production"`). |
| `CALLSYNC_API_V1_PREFIX` | `"/api/v1"` | `/api/v1` | Base path for v1 routes. |
| `CALLSYNC_DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/callsync` | `postgresql+psycopg://postgres.<DEV_REF>:<DEV_PW>@<REGION>.pooler.supabase.com:5432/postgres?sslmode=require` *(or `sslmode=verify-full&sslrootcert=...`)* | Used by FastAPI, Celery worker, and `backend/migrations/env.py`. **Must also be exported into PowerShell env before running `alembic.exe`** because `env.py` checks `os.getenv("CALLSYNC_DATABASE_URL")` before `alembic.ini`'s fallback URL. Use Session Pooler `:5432`, never Transaction Pooler `:6543`. |
| `CALLSYNC_DB_POOL_SIZE` | `5` | `5` | SQLAlchemy `QueuePool` base connections (ignored for SQLite). |
| `CALLSYNC_DB_MAX_OVERFLOW` | `10` | `5` | Reduced from `10` to `5` locally so API + Celery Worker stay comfortably within Supabase dev pooler limits. |
| `CALLSYNC_DB_POOL_TIMEOUT_SECONDS` | `30` | `30` | Connection pool checkout wait timeout. |
| `CALLSYNC_JWT_SECRET` | `dev-only-insecure-secret-do-not-use-in-prod-0000` | Unique local 32+ char hex string | Placeholder rejected only when `CALLSYNC_ENV` is `staging` or `production`; still generate a unique dev secret locally. |
| `CALLSYNC_JWT_ALGORITHM` | `"HS256"` | `HS256` | JWT signing algorithm. |
| `CALLSYNC_ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | `15` | Short-lived access JWT TTL (`1`–`60`). |
| `CALLSYNC_REFRESH_TOKEN_EXPIRE_DAYS` | `30` | `30` | Opaque DB-backed refresh token TTL (`1`–`90`). |
| `CALLSYNC_CORS_ORIGINS` | `"http://localhost:3000"` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed CORS origins. |
| `CALLSYNC_LOG_LEVEL` | `"INFO"` | `INFO` | Structured JSON logger level. |

### Redis & Celery (Local WSL2 Redis + Windows Processes)

| Variable Name | `Settings` Default | Recommended Local `.env` Value | Notes |
|---|---|---|---|
| `CALLSYNC_REDIS_URL` | `"redis://localhost:6379/0"` | `redis://localhost:6379/0` | Local WSL2 Redis used for SSE Pub/Sub and fallback Celery URL. |
| `CALLSYNC_CELERY_BROKER_URL` | `None` (uses `redis_url`) | `redis://localhost:6379/0` | Celery broker URL. |
| `CALLSYNC_CELERY_RESULT_BACKEND` | `None` (uses `redis_url`) | `redis://localhost:6379/0` | Celery result backend URL. |
| `CALLSYNC_CELERY_TASK_ALWAYS_EAGER` | `False` | `false` | Keep `false` when running local WSL2 Redis + Windows Celery worker (`--pool=solo`); pytest forces `True` in `conftest.py`. |
| `CALLSYNC_CELERY_MAX_RETRIES` | `5` | `5` | Maximum retry attempts (`0`–`20`). |

### Optional External Integrations (Keep Blank Until Explicitly Tested)

#### Brevo (Optional Email Integration)
| Variable Name | `Settings` Default | Recommended Local `.env` Value | Notes |
|---|---|---|---|
| `CALLSYNC_BREVO_API_KEY` | `None` | *(blank locally)* | `FakeEmailAdapter` is injected in `pytest`. When blank locally, `BrevoEmailAdapter` returns `accepted=False` without crashing startup. |
| `CALLSYNC_BREVO_SENDER_EMAIL` | `"no-reply@callsync.app"` | `no-reply@callsync.app` | Verified sender required when live Brevo key is set. |
| `CALLSYNC_BREVO_SENDER_NAME` | `"CallSync"` | `CallSync` | Email `From` display name. |
| `CALLSYNC_BREVO_BASE_URL` | `"https://api.brevo.com/v3"` | `https://api.brevo.com/v3` | Brevo REST API endpoint. |
| `CALLSYNC_WEB_APP_URL` | `"http://localhost:3000"` | `http://localhost:3000` | Base URL embedded in invitation links. |

#### Supabase Storage & Recording Limits (Optional Live Storage Integration)
| Variable Name | `Settings` Default | Recommended Local `.env` Value | Notes |
|---|---|---|---|
| `CALLSYNC_SUPABASE_URL` | `None` | *(blank locally)* | Using Supabase PostgreSQL does **not** require enabling Supabase Storage; leave blank until live storage is tested. |
| `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` | `None` | *(blank locally)* | Server-side only; never expose to clients or populate unnecessarily. |
| `CALLSYNC_SUPABASE_STORAGE_BUCKET` | `"callsync-recordings"` | `callsync-recordings` | Target private bucket name when live storage is tested. |
| `CALLSYNC_STORAGE_SIGNED_URL_TTL_SECONDS` | `300` | `300` | Signed playback URL expiry (`30`–`3600`). |
| `CALLSYNC_MAX_RECORDING_SIZE_BYTES` | `104857600` | `104857600` | 100 MB SRS limit. |
| `CALLSYNC_MAX_CHUNK_SIZE_BYTES` | `10485760` | `10485760` | 10 MiB max chunk body size enforced in `upload_chunk` and `initiate_upload`. |
| `CALLSYNC_MAX_RECORDING_DURATION_MS` | `7200000` | `7200000` | 120 minutes preserved product limit. |
| `CALLSYNC_UPLOAD_SESSION_TTL_HOURS` | `24` | `24` | Expiry window before abandoned chunk cleanup (`1`–`168`). |
| `CALLSYNC_DEFAULT_RETENTION_DAYS` | `90` | `90` | Default retention policy days (`1`–`3650`). |

#### Google Gemini (`google-genai` SDK, Optional AI Integration)
| Variable Name | `Settings` Default | Recommended Local `.env` Value | Notes |
|---|---|---|---|
| `CALLSYNC_GEMINI_API_KEY` | `None` | *(blank locally)* | `MockAIProvider` replaces it in `pytest`. |
| `CALLSYNC_GEMINI_TRANSCRIPTION_MODEL` | `"gemini-3.5-transcribe"` | `gemini-3.5-transcribe` | Speech-to-text model ID. |
| `CALLSYNC_GEMINI_ANALYSIS_MODEL` | `"gemini-3.8-flash"` | `gemini-3.8-flash` | Structured call-intelligence model ID. |
| `CALLSYNC_GEMINI_TIMEOUT_SECONDS` | `60.0` | `60.0` | Passed in milliseconds to `google-genai` `HttpOptions.timeout`. |
| `CALLSYNC_GEMINI_INLINE_AUDIO_MAX_BYTES` | `18000000` | `18000000` | Files >18 MB upload via Gemini Files API. |
| `CALLSYNC_GEMINI_SEGMENT_DURATION_MS` | `1500000` | `1500000` | 25-minute segmentation batch size preserving 120-min calls. |
| `CALLSYNC_GEMINI_SEGMENT_OVERLAP_MS` | `5000` | `5000` | 5-second boundary overlap between batches. |
| `CALLSYNC_GEMINI_PROMPT_VERSION` | `"v1.0"` | `v1.0` | Stored cleanly in `ai_transcripts` and `ai_insights`. |
