# CallSync — Staging Environment Variables & Secret Management Inventory

**Governing Code:** `backend/platform/config/settings.py` (`Settings` with `env_prefix="CALLSYNC_"`), `backend/migrations/env.py`, `apps/api/.env.example`, `apps/worker/.env.example`.  
**Security Rule:** Never store real secrets in Git, `.env.example`, or AI prompts. Store all staging secrets exclusively in Render Environment Groups / Secret Files managed by the workspace owner.

---

## 1. Complete Implemented Environment Variable Inventory

All 40 implemented variables in `Settings` (plus Render-injected `PORT`) are listed verbatim below. No unimplemented variables are assumed.

| Variable Name | Purpose | Req/Opt | Consuming Service(s) | Secret? | Differs Dev -> Staging? | Safe Generation / Acquisition Procedure |
|---|---|---|---|---|---|---|
| `CALLSYNC_ENV` | Selects runtime environment (`development`, `test`, `staging`, `production`) and enables non-dev JWT secret validation | Required | API, Worker | No | **Yes** (`development` -> `staging`) | Set literally to `staging` in Render Env Group. |
| `CALLSYNC_APP_NAME` | FastAPI OpenAPI title | Optional (Default: `CallSync API`) | API | No | Optional (`CallSync Staging API`) | Set cleanly if desired to distinguish logs/UI. |
| `CALLSYNC_API_V1_PREFIX` | REST base prefix | Optional (Default: `/api/v1`) | API | No | No (`/api/v1`) | Keep `/api/v1`. |
| `CALLSYNC_DATABASE_URL` | PostgreSQL SQLAlchemy/Alembic DSN (`postgresql+psycopg://...`) | Required | API, Worker, Alembic | **Yes** (DB password) | **Yes** (local PG -> Supabase Staging Session Pooler) | Copy Supavisor **Session Mode (port 5432)** connection string from Supabase Staging Dashboard; use `postgresql+psycopg://` scheme and append `?sslmode=require`. |
| `CALLSYNC_DB_POOL_SIZE` | SQLAlchemy `QueuePool` base connections per process | Optional (Default: `5`) | API, Worker | No | Tune (`5` -> `3`–`5`) | Keep `3`–`5` in staging to fit Supabase Session Pooler connection caps across API + Worker. |
| `CALLSYNC_DB_MAX_OVERFLOW` | SQLAlchemy burst connections above `pool_size` | Optional (Default: `10`) | API, Worker | No | **Yes** (`10` -> `5`) | Cap at `5` per service in staging so total concurrent connections stay under Supabase Free pool limits. |
| `CALLSYNC_DB_POOL_TIMEOUT_SECONDS` | Pool checkout timeout (`1`–`120`) | Optional (Default: `30`) | API, Worker | No | No (`30`) | Keep default `30`. |
| `CALLSYNC_JWT_SECRET` | HS256 JWT signing secret (`>= 32` non-placeholder chars enforced when `CALLSYNC_ENV=staging`) | Required | API | **Yes** | **Yes** (dev string -> unique 64-hex secret) | Generate offline with Python `python -c "import secrets; print(secrets.token_hex(32))"` or `openssl rand -hex 32`; paste directly into Render Secrets. |
| `CALLSYNC_JWT_ALGORITHM` | JWT signature algorithm | Optional (Default: `HS256`) | API | No | No (`HS256`) | Keep `HS256`. |
| `CALLSYNC_ACCESS_TOKEN_EXPIRE_MINUTES` | Short-lived access JWT TTL (`1`–`60`) | Optional (Default: `15`) | API | No | No (`15`) | Keep `15`. |
| `CALLSYNC_REFRESH_TOKEN_EXPIRE_DAYS` | DB-backed refresh token family lifetime (`1`–`90`) | Optional (Default: `30`) | API | No | No (`30`) | Keep `30`. |
| `CALLSYNC_CORS_ORIGINS` | Comma-separated allowed browser origins (`allow_credentials=True`) | Required in Staging | API | No | **Yes** (`http://localhost:3000` -> exact staging origin/domain) | Restrict strictly to owner-approved staging test/web origin (`https://...`); never use `*`. |
| `CALLSYNC_LOG_LEVEL` | Structured JSON logger level | Optional (Default: `INFO`) | API, Worker | No | No (`INFO`) | Keep `INFO` (never log secrets, tokens, or raw transcripts). |
| `CALLSYNC_BREVO_API_KEY` | Brevo REST API v3 authentication key | Required for live email | API | **Yes** | **Yes** (empty -> Brevo Staging key) | Generate dedicated API key inside Brevo Security / SMTP & API; store only in Render Secrets. |
| `CALLSYNC_BREVO_SENDER_EMAIL` | Verified transactional `From` email address | Required for live email | API | No | **Yes** (placeholder -> verified staging sender) | Verify sender domain (SPF/DKIM) or single sender in Brevo Dashboard. |
| `CALLSYNC_BREVO_SENDER_NAME` | Email `From` display name | Optional (Default: `CallSync`) | API | No | Optional (`CallSync Staging`) | Set `CallSync Staging` to prevent confusion with production emails. |
| `CALLSYNC_BREVO_BASE_URL` | Brevo API base URL | Optional (Default: `https://api.brevo.com/v3`) | API | No | No | Keep default. |
| `CALLSYNC_WEB_APP_URL` | Base URL embedded in invitation links | Required for invites | API | No | **Yes** (`http://localhost:3000` -> `https://<api-or-web-staging>`) | Set to Render staging API/preview base URL cleanly. |
| `CALLSYNC_SUPABASE_URL` | Base HTTPS URL of dedicated Supabase Staging project | Required | API, Worker | No (URL) | **Yes** (empty -> `https://<staging-ref>.supabase.co`) | Copy Project URL from Supabase Staging Settings -> API. |
| `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` | Privileged server-side Supabase Storage key | Required | API, Worker | **Yes (Critical)** | **Yes** (empty -> Staging `service_role` key) | Copy from Supabase Staging API settings into Render Secrets only; **never expose to clients**. |
| `CALLSYNC_SUPABASE_STORAGE_BUCKET` | Private Supabase Storage bucket name | Required | API, Worker | No | **Yes** (`callsync-recordings` -> `callsync-staging-recordings`) | Create bucket in Supabase Storage with **Public bucket OFF**. |
| `CALLSYNC_STORAGE_SIGNED_URL_TTL_SECONDS` | Signed playback URL expiration (`30`–`3600`) | Optional (Default: `300`) | API | No | No (`300`) | Keep `300` (5 minutes); short enough for test Gate 5 expiry verification (can test `30` temporarily if needed). |
| `CALLSYNC_MAX_RECORDING_SIZE_BYTES` | Max accepted audio size (`>= 1024`, default `104857600` = 100 MB) | Optional (Default: `104857600`) | API, Worker | No | **Conditional** (`52428800` on Supabase Free; `104857600` on Pro) | Supabase Free Storage caps single uploads at 50 MB; set `52428800` on Free tier or `104857600` on Supabase Pro. |
| `CALLSYNC_MAX_CHUNK_SIZE_BYTES` | Streaming HTTP chunk limit (`1024`–`52428800`) | Optional (Default: `10485760` = 10 MiB) | API | No | No (`10485760` or `5242880`) | Keep `10485760` (or `5242880` for tight memory headroom on 512 MB Free Web). |
| `CALLSYNC_MAX_RECORDING_DURATION_MS` | Product max duration (`>= 1000`, default `7200000` = 120 min) | Optional (Default: `7200000`) | API, Worker | No | **No** (Preserve `7200000`) | Product decision: retain `7200000` ms (120 minutes). |
| `CALLSYNC_UPLOAD_SESSION_TTL_HOURS` | Resumable upload expiry window (`1`–`168`) | Optional (Default: `24`) | API, Worker | No | No (`24`) | Keep `24`. |
| `CALLSYNC_DEFAULT_RETENTION_DAYS` | Default org retention days (`1`–`3650`) | Optional (Default: `90`) | API | No | Optional (`30` or `90`) | Keep `90` (individual staging orgs can override via `PUT /retention-policy`). |
| `CALLSYNC_REDIS_URL` | Redis Pub/Sub URL for SSE events & health check | Required | API, Worker | **Yes** (password in URI) | **Yes** (`localhost` -> TLS staging Redis) | Copy `rediss://:<pass>@<host>:<port>/0` from Render Key Value / Upstash into Render Secrets. |
| `CALLSYNC_CELERY_BROKER_URL` | Celery Redis broker URL (falls back to `CALLSYNC_REDIS_URL` if unset) | Required | API, Worker | **Yes** | **Yes** | Set to staging Redis URL; if `rediss://` TLS is used, append `?ssl_cert_reqs=CERT_REQUIRED`. |
| `CALLSYNC_CELERY_RESULT_BACKEND` | Celery result backend URL (falls back to `CALLSYNC_REDIS_URL` if unset) | Required | API, Worker | **Yes** | **Yes** | Set to staging Redis URL (with `?ssl_cert_reqs=CERT_REQUIRED` if `rediss://`). |
| `CALLSYNC_CELERY_TASK_ALWAYS_EAGER` | Forces synchronous local execution when `true` | Required `false` in Staging | API, Worker | No | **Must be `false`** | **Must be `false`** in staging so tasks execute on `callsync-worker-staging`. |
| `CALLSYNC_CELERY_MAX_RETRIES` | Default Celery max retries config (`0`–`20`) | Optional (Default: `5`) | Worker | No | No (`5`) | Keep `5`. |
| `CALLSYNC_GEMINI_API_KEY` | Google AI Studio / Gemini server key | Required | Worker (`GeminiAIAdapter`) | **Yes** | **Yes** (empty -> Staging Gemini key) | Create dedicated restricted API key in Google AI Studio for staging; store only in Render Worker/Shared Secrets. |
| `CALLSYNC_GEMINI_TRANSCRIPTION_MODEL` | Gemini STT model identifier | Optional (Default: `gemini-3.5-transcribe`) | Worker | No | No | Keep `gemini-3.5-transcribe`. |
| `CALLSYNC_GEMINI_ANALYSIS_MODEL` | Gemini structured call-intelligence model identifier | Optional (Default: `gemini-3.8-flash`) | Worker | No | No | Keep `gemini-3.8-flash`. |
| `CALLSYNC_GEMINI_TIMEOUT_SECONDS` | Per-request Gemini HTTP timeout (`5.0`–`300.0`) | Optional (Default: `60.0`) | Worker | No | No (`60.0` or `90.0` for large files) | Default `60.0`; verify latency under Files API uploads. |
| `CALLSYNC_GEMINI_INLINE_AUDIO_MAX_BYTES` | Threshold above which Gemini Files API (`client.files.upload`) replaces `Part.from_bytes` | Optional (Default: `18000000`) | Worker | No | No (`18000000`) | Keep `18000000` (safety margin under Gemini 20 MB inline payload limit). |
| `CALLSYNC_GEMINI_SEGMENT_DURATION_MS` | Audio batch duration for long-recording segmentation (`60000`–`1800000`) | Optional (Default: `1500000` = 25 min) | Worker | No | No (`1500000`) | Keep `1500000` (5-min safety margin under 30-min diarization cap). |
| `CALLSYNC_GEMINI_SEGMENT_OVERLAP_MS` | Overlap window between segmented batches (`0`–`30000`) | Optional (Default: `5000`) | Worker | No | No (`5000`) | Keep `5000`. |
| `CALLSYNC_GEMINI_PROMPT_VERSION` | Prompt provenance version string stored on transcripts/insights | Optional (Default: `v1.0`) | Worker | No | No (`v1.0`) | Keep `v1.0`. |
| `PORT` | HTTP bind port injected automatically by Render Web Service | Render-Managed | API | No | Platform-managed | Reference `--port $PORT` in Render Web Service start command only. |

---

## 2. Unimplemented Configuration Gaps (Do Not Configure Until Implemented)

1. **`TrustedHostMiddleware` / `CALLSYNC_TRUSTED_HOSTS`:** Not yet implemented in `apps/api/src/main.py` or `Settings`. Until added and approved, Render terminates HTTPS/Host routing upstream, and `Host`-header enforcement at FastAPI level remains a pre-production hardening item.
2. **Brevo Staging Recipient Allowlist (`BREVO_ALLOWED_DOMAINS`):** Not yet implemented in `BrevoEmailAdapter`. Enforce staging email safety operationally by testing strictly with owner-owned email addresses.
