# CallSync — Staging Environment Architecture & Implementation Plan

**Status:** Proposed Plan (Awaiting Product Owner Approval — Plan Only; No Provisioning Executed)  
**Date:** 2026-12-10  
**Target Scope:** Isolated Staging Environment for verifying all Step 3 backend/worker/storage/email/Gemini integrations prior to production deployment and Step 4 authorization.  
**Governing References:** `AGENTS.md`, `docs/CallSync_SRS_Consolidated_Final.md`, `docs/architecture/CallSync_TDD_v0.1.md`, `ADR-001`–`ADR-011`, `docs/reports/CallSync_Step3_Production_Readiness_Audit.md`, `docs/reports/CallSync_Step3_Remediation_Report.md`.

---

## 1. Repository Infrastructure Inspection Findings

Before designing staging, the actual repository was inspected (`backend/platform/config/settings.py`, `backend/platform/persistence/database.py`, `apps/api/`, `apps/worker/`, `infrastructure/`, `alembic.ini`):

1. **Deployment manifests do not exist yet:** `infrastructure/containers/`, `infrastructure/deployment/`, `infrastructure/environments/`, `infrastructure/observability/`, `infrastructure/scripts/`, and `.github/workflows/` contain only `.gitkeep` placeholders. No `render.yaml`, `Dockerfile`, or GitHub Actions pipeline exists yet.
2. **Database & Alembic URL resolution:** `backend/migrations/env.py` checks `os.getenv("CALLSYNC_DATABASE_URL")`, then `alembic.ini`, then `Settings().database_url`. `create_db_engine()` uses SQLAlchemy `QueuePool` (`db_pool_size=5`, `db_max_overflow=10`, `pool_pre_ping=True`), while Alembic uses `NullPool`.
3. **CORS vs. Trusted Hosts (`apps/api/src/main.py`):** `CORSMiddleware` is configured via `CALLSYNC_CORS_ORIGINS`. **`TrustedHostMiddleware` is NOT currently implemented** in `apps/api/src/main.py`, and there is no `CALLSYNC_TRUSTED_HOSTS` setting in `Settings` (`backend/platform/config/settings.py`).
4. **Health & Readiness Endpoints:**
   - API liveness: `GET /health` -> `{"status": "ok", "service": "callsync-api"}` (`apps/api/src/routes/health.py`)
   - API readiness: `GET /api/v1/health` -> runs `SELECT 1` -> `{"status": "ready", "database": "ok"}`
   - Worker health helper: `apps/worker/src/health.py` (`check_worker_health(..., check_redis=True)`) checks `SELECT 1` and Redis `PING`.
5. **Worker & Beat Architecture (`apps/worker/src/celery_app.py`):**
   - `celery_app` binds queues `ai_processing` and `retention_deletion` cleanly with `task_acks_late=True` and `task_reject_on_worker_lost=True`.
   - `beat_schedule` is defined in `celery_app.py`: `callsync.recover_unpublished_jobs` (every `60s`) and `callsync.cleanup_abandoned_uploads` (every `900s`).
   - **TLS Redis caveat:** `create_celery_app()` passes raw `broker`/`backend` URLs without an explicit `broker_use_ssl` dictionary. If managed TLS Redis (`rediss://`) is used, Celery requires `?ssl_cert_reqs=CERT_REQUIRED` appended to `CALLSYNC_REDIS_URL` / `CALLSYNC_CELERY_BROKER_URL` / `CALLSYNC_CELERY_RESULT_BACKEND` (or future code support before deployment).
6. **Container Dependency for >25 min Compressed Audio (`segmentation.py`):**
   - Pure-Python `wave` slices WAV files without external binaries. Non-WAV formats (`mp3`, `m4a`, `aac`, `ogg`, `webm`, `flac`) exceeding `CALLSYNC_GEMINI_SEGMENT_DURATION_MS` (`25 min`) call `ffmpeg` (`shutil.which("ffmpeg")`). Standard Render native Python runtimes do not include `ffmpeg` unless installed via a `Dockerfile` or build script.
7. **Server & Worker Binaries (`apps/api/requirements.txt`):** `uvicorn==0.56.0`, `celery==5.7.0`, `redis==8.2.0`, `psycopg==3.3.10`, `alembic==1.20.1`, and `google-genai==3.8.0` are pinned. No `gunicorn` dependency exists.

---

## 2. Environment Separation Strategy

| Dimension | Development (Existing — Preserved) | Staging (This Plan) | Production (Future — Isolated) |
|---|---|---|---|
| **Purpose** | Offline & local unit/PG tests | Live Step 3 integration & pilot audio checks | Live multi-tenant customer SaaS |
| **PostgreSQL** | Local Postgres 18 / SQLite in pytest | Dedicated Supabase Staging project (`5432` Session Pooler) | Separate Supabase Production project |
| **Object Storage** | `InMemoryStorageAdapter` / local mocks | Dedicated private bucket `callsync-staging-recordings` | Separate private production bucket |
| **Redis / Celery** | Eager mode / in-memory pubsub | Dedicated TLS Redis + live Render Celery worker (`-B`) | Dedicated HA Redis + separate Worker & Beat |
| **Gemini API** | Mocked `google-genai` client | Dedicated staging Gemini API key (synthetic/consent audio only) | Separate paid-tier billing project & ZDR/non-training terms |
| **Brevo Email** | `FakeEmailAdapter` | Dedicated staging API key & verified sandbox sender; owner test inboxes only | Dedicated production domain sender & API key |
| **JWT & Secrets** | Dev secret in `Settings` default | Unique 64+ char random `CALLSYNC_JWT_SECRET` (`CALLSYNC_ENV=staging`) | Unique production secrets; zero overlap |

**Strict Isolation Rules:** Never copy customer audio, PII, real email addresses, Supabase service-role keys, JWT secrets, or Gemini keys between Staging and Production. Never commit `.env` files.

---

## 3. Staging Deployment Architecture

```mermaid
flowchart TB
    Owner["Owner / QA Test Client (HTTPS)"] -->|"TLS + Bearer JWT"| ApiSvc["Render Web Service: callsync-api-staging (FastAPI + uvicorn)"]
    ApiSvc -->|"SQLAlchemy + psycopg (IPv4 Session Pooler :5432)"| SupaDB["Supabase Staging PostgreSQL (pg_trgm + JSONB)"]
    ApiSvc -->|"Service Role HTTPS (x-upsert: false / signed URLs)"| SupaStore["Supabase Private Bucket: callsync-staging-recordings"]
    ApiSvc -->|"Pub/Sub Subscribe org:{id}:events (SSE)"| Redis["Managed TLS Redis: callsync-redis-staging"]
    ApiSvc -->|"Celery apply_async + Outbox Fallback"| Redis

    WorkerSvc["Render Background Worker: callsync-worker-staging (Celery Worker + Embedded Beat -B)"] -->|"Consume ai_processing & retention_deletion"| Redis
    WorkerSvc -->|"Publish Job Events org:{id}:events"| Redis
    WorkerSvc -->|"State Transitions, Outbox Recovery, Ledger"| SupaDB
    WorkerSvc -->|"Stream Download & Deletion"| SupaStore
    WorkerSvc -->|"HTTPS (google-genai SDK, Files API >18MB, Timeout 60s)"| Gemini["Google Gemini API (gemini-3.5-transcribe / gemini-3.8-flash)"]
    ApiSvc -->|"HTTPS REST v3 (Invites)"| Brevo["Brevo Transactional Email API"]
```

### 3.1 Worker vs. Beat Decision (`callsync-worker-staging`)

- **Decision for Staging:** Run **ONE** Render Background Worker service with **embedded Celery Beat** (`-B`) rather than two separate Background Worker services.
- **Justification:**
  - `beat_schedule` is already configured inside `apps/worker/src/celery_app.py`.
  - Render charges **$7/month minimum per Background Worker service** (no free tier). Running two separate single-purpose workers (`worker` + `beat`) doubles baseline staging worker cost ($14/mo vs $7/mo) for zero concurrency gain at staging volume.
  - Because **exactly 1 instance** runs in staging, `-B` guarantees single-scheduler Beat execution without duplicate `recover_unpublished_jobs` triggers.
- **Production Transition Rule:** When scaling production to `>= 2` Celery workers, split `beat` into its own dedicated 1-instance Background Worker (`celery -A apps.worker.src.celery_app:celery_app beat`) and remove `-B` from scaled worker replicas.

### 3.2 Staging Service Inventory

| Service Name | Platform / Tier | Responsibility | Build Command | Start Command | Health / Verification |
|---|---|---|---|---|---|
| `callsync-api-staging` | Render Web Service (Docker / Python 3.13, Free or Starter) | FastAPI `/api/v1/*`, custom auth, upload chunk streaming, SSE `/events/stream` | `pip install -r apps/api/requirements.txt` *(or `Dockerfile` w/ `ffmpeg`)* | `uvicorn apps.api.src.main:app --host 0.0.0.0 --port $PORT --workers 1` | Render HTTP check `GET /api/v1/health` (verifies DB `SELECT 1`) |
| `callsync-worker-staging` | Render Background Worker (**Starter $7/mo min**, 512 MB RAM) | Celery `ai_processing` + `retention_deletion` + embedded Beat `-B` (`outbox` 60s, `cleanup` 900s) | Same commit/image as `callsync-api-staging` (shared `Dockerfile`/repo) | `celery -A apps.worker.src.celery_app:celery_app worker -B -Q ai_processing,retention_deletion --loglevel=info --concurrency=1 --max-tasks-per-child=50` | Pre/post-deploy command: `python -c "from backend.platform.config import get_settings; from apps.worker.src.health import check_worker_health; assert check_worker_health(get_settings(), check_redis=True)['status'] == 'ok'"` |
| `callsync-postgres-staging` | Dedicated Supabase Staging Project (Free or Pro) | Primary relational DB (`0001`–`0004`, `pg_trgm`, 20 `JSONB` columns) | Managed | Managed | `alembic current` + `SELECT extname FROM pg_extension WHERE extname='pg_trgm'` |
| `callsync-staging-recordings` | Supabase Storage (Private Bucket) | Encrypted private audio & chunk object storage (`public=false`) | Managed (`upsert/public=false`) | Managed | Signed playback URL `HTTP 200`, anonymous unauthenticated `GET` returns `400/403/404` |
| `callsync-redis-staging` | Render Key Value Free (`25 MB`) or Upstash TLS Redis Free | Celery broker, result backend (`celery-task-meta-*`), SSE Pub/Sub (`org:{id}:events`) | Managed | Managed | `redis-cli PING` / `check_worker_health` |
| External SaaS APIs | Google AI Studio (`Gemini`) + Brevo | Speech-to-text, call intelligence, invitation emails | N/A | N/A | Synthetic pilot audio test + test inbox invite |

> [!IMPORTANT]
> **Runtime Coupling Requirement:** `callsync-api-staging` and `callsync-worker-staging` **MUST** deploy from the exact same Git commit/tag and Docker image (or Python requirements lock) so ORM models, `ALLOWED_TRANSITIONS`, `AsyncJobRun` outbox schema (`0004`), and Pydantic contracts never skew. Using a shared Render `Dockerfile` (recommended) guarantees both Python 3.13.x and `ffmpeg` availability across API and Worker.

### 3.3 Failure & Recovery Behavior

1. **API restarts mid-upload:** Incomplete `RecordingUploadSession` rows remain `initiated`/`in_progress`; mobile/test clients resume remaining chunk indices via `client_upload_id` idempotency; expired abandoned sessions (`> 24h`) are purged by Beat `cleanup_abandoned_uploads`.
2. **Redis transient outage during `/complete`:** `WorkflowJobService` commits `AsyncJobRun(status="queued", dispatch_status="dispatch_failed")` to Supabase PostgreSQL; Celery Beat `recover_unpublished_jobs` (every 60s) re-dispatches orphaned queued jobs automatically once Redis recovers.
3. **Worker crash/SIGKILL mid-task:** `task_acks_late=True` and `task_reject_on_worker_lost=True` trigger redelivery to restarting worker; `AsyncJobRun.status == "completed"`, `AIInsight.job_run_id`, and `AIUsageLedger` per-attempt keys prevent double-billing.
4. **Free Web Service Spin-Down:** If `callsync-api-staging` uses Render Free Web Service, 15 minutes of HTTP inactivity sleeps the container (note active long-lived SSE connections drop on sleep and reconnect cleanly via client retry). Background Worker on Starter ($7/mo) stays awake.

---

## 4. Database & Storage Setup Plan

### 4.1 Supabase PostgreSQL Staging Setup
1. Create a **dedicated Supabase project** named `callsync-staging` (do not share with development or future production).
2. **Connection String Choice (Critical for Render IPv4 + SQLAlchemy `QueuePool`):**
   - Supabase **Transaction Pooler (port `6543`)** does not support `psycopg3` prepared statements without `prepare_threshold=None` and interferes with session-level expectations.
   - Supabase **Direct Host (`db.<ref>.supabase.co:5432`)** may require the IPv4 add-on if connecting from IPv4-only Render instances.
   - **Recommended:** Use Supabase **Supavisor Session Mode URL (port `5432`, IPv4-compatible, SSL enforced)** with `?sslmode=require` appended to `CALLSYNC_DATABASE_URL`:
     `postgresql+psycopg://<pooler_user>:<password>@<region>.pooler.supabase.com:5432/postgres?sslmode=require`
   - Keep `CALLSYNC_DB_POOL_SIZE=5` and `CALLSYNC_DB_MAX_OVERFLOW=5` in staging to stay well inside Supabase Session Pooler connection limits across API + Worker (`~20` max connections total).
3. **Extension Pre-Check:** In Supabase SQL Editor (or verify via Alembic `0002`), confirm `pg_trgm` is enabled (`CREATE EXTENSION IF NOT EXISTS pg_trgm;`).
4. **Migration Execution Order (`backend/migrations/`):**
   - Run **before** starting API/Worker traffic (via one-off Render pre-deploy command or controlled maintainer shell with staging URL injected transiently):
     ```powershell
     alembic upgrade head
     ```
   - Verify revision equals `0004_step3_remediation`, all 39 tables exist (`alembic_version` + 38 app tables), 20 `jsonb` columns exist, 4 `gin_trgm_ops` indexes exist, and 43 composite tenant FKs are active.
5. **Backups:** Free Supabase plans provide no automated daily PITR backups; capture pre-test schema/seed snapshots via `pg_dump` before destructive staging tests (`0004` downgrade/upgrade drills).

### 4.2 Private Supabase Storage Setup
1. Create bucket `callsync-staging-recordings` with **`Public bucket = OFF`** (strictly private).
2. Confirm no anonymous/authenticated Supabase client RLS policy allows direct browser or mobile uploads/reads (`service_role` key stays strictly inside Render API & Worker server env).
3. **File-Size Tier Mismatch Note:** Supabase Free Storage enforces a **50 MB max single-object upload limit**, whereas `CALLSYNC_MAX_RECORDING_SIZE_BYTES` defaults to `104857600` (100 MB).
   - **Staging choice:** Either (a) temporarily set `CALLSYNC_MAX_RECORDING_SIZE_BYTES=52428800` (50 MB) in `callsync-api-staging` while testing on Supabase Free, or (b) upgrade Supabase to Pro ($25/mo) to test 100 MB uploads against Supabase Storage. Documented explicitly under Section 8 & Unresolved Decisions.

---

## 5. Redis, Celery, Gemini & Brevo Verification Plans

### 5.1 Redis & Celery Plan
- **Provisioning:** Render Key Value (Free 25 MB, internal private URL / TLS) OR Upstash Redis (Free tier, TLS `rediss://` with password auth). Ensure persistence/eviction behavior does not drop `celery` queue keys silently under low memory (`maxmemory-policy noeviction` preferred when configurable).
- **TLS URL Requirement:** Until explicit `broker_use_ssl` code support is added (if needed), append `?ssl_cert_reqs=CERT_REQUIRED` on `rediss://` URLs for `CALLSYNC_CELERY_BROKER_URL` and `CALLSYNC_CELERY_RESULT_BACKEND`.
- **Queues & Concurrency:** Bind `-Q ai_processing,retention_deletion` with `--concurrency=1` (safe for 512 MB Worker RAM alongside WAV temp files & `google-genai` HTTP calls) and `--max-tasks-per-child=50`.
- **Execution Verification:** Trigger upload completion -> monitor `AsyncJobRun` (`queued -> running -> completed`), test duplicate task delivery idempotency, force 429 retry + exponential backoff -> `dead_lettered` -> `/replay`, simulate worker `SIGTERM` restart mid-job, verify Beat `recover_unpublished_jobs` and `cleanup_abandoned_uploads`, and verify `org:{id}:events` SSE filtering.

### 5.2 Google Gemini Verification Plan
- **Models (`settings.py`):** `CALLSYNC_GEMINI_TRANSCRIPTION_MODEL=gemini-3.5-transcribe`, `CALLSYNC_GEMINI_ANALYSIS_MODEL=gemini-3.8-flash` (plus benchmark optional `gemini-3.5-flash-lite`), `CALLSYNC_GEMINI_TIMEOUT_SECONDS=60.0`.
- **Privacy Guard on Free Tier:** Google AI Studio Free Tier prompts/audio **may be used by Google to improve products**. **Rule:** In staging on Free Tier, upload **only synthetic recordings or explicit consent-signed test audio** (zero real customer or employee calls).
- **Pilot Test Corpus (Synthetic/Consent Only):**
  - Inline audio (`<= 18 MB`): English (`en-IN`), Hindi (`hi`), Marathi (`mr`), and code-mixed Hinglish/Marathi-English WAV/M4A/MP3 samples.
  - Files API path (`> 18 MB`, e.g., 22 MB WAV): verify `client.files.upload()` succeeds and `client.files.delete()` leaves zero orphaned files in AI Studio storage.
  - Long-recording segmentation (`120-min` / >25-min multi-batch test, e.g., 30–60 min synthetic WAV + >25 min compressed M4A with `ffmpeg`): verify timestamp offset stitching, overlap deduplication, `speaker_attribution_reliable=False`, and zero fabricated token counts in `ai_usage_ledger`.
- **Cost & Rate Monitoring:** Set daily/monthly spend caps or quota alerts in Google AI Studio / Cloud Console and track token consumption via `/api/v1/ai/usage`.

### 5.3 Brevo Staging Plan
- Configure a dedicated Brevo staging API key and verify a staging sender address (`CALLSYNC_BREVO_SENDER_EMAIL`, e.g., `no-reply-staging@<verified-domain>` or verified owner email).
- **Staging Recipient Restriction:** Because `BrevoEmailAdapter` has no built-in domain allowlist filter, operators MUST run staging invite tests strictly using owner-controlled test inboxes (e.g., `+staging@ownerdomain`), never real customer emails.
- Verify: `POST /organizations/invitations` -> HTTP success + `email_deliveries(status="sent")` -> invite acceptance -> expired invite (`409`/`410`) -> revoked invite blocked -> invalid API key / HTTP error cleanly records `email_deliveries(status="failed")` without crashing org state.

---

## 6. Deployment Sequence (Step-by-Step Once Approved)

1. **Pre-Flight (Before Code/Repo Changes Needed for Staging Manifests):** Decide `Dockerfile` vs native buildpack (for `ffmpeg`), CORS origin policy (owner test domain / Swagger disabled cleanly since `CALLSYNC_ENV=staging`), and Redis provider (Render Key Value vs Upstash).
2. **Provision Supabase (`callsync-staging`):** Create project, save DB password & `service_role` key locally in password manager (never in repo), create **private** bucket `callsync-staging-recordings`, and verify `pg_trgm` extension.
3. **Provision Redis (`callsync-redis-staging`):** Provision Render Key Value or Upstash Redis; copy TLS/auth connection string (`rediss://...`).
4. **Provision External API Keys:** Create staging-only Gemini API key in Google AI Studio and staging-only Brevo API key + verified sender identity.
5. **Run Database Migrations (`alembic upgrade head`):** From a controlled shell (or Render one-off job) with transient `CALLSYNC_DATABASE_URL`, run `alembic upgrade head` and verify `0004_step3_remediation`, `pg_trgm`, `20` `jsonb` columns, and `4` GIN indexes.
6. **Provision Render Services (`callsync-api-staging` & `callsync-worker-staging`):**
   - Configure all staging environment variables via Render Secret / Environment Group (`CALLSYNC_ENV=staging`, fresh 64-byte `CALLSYNC_JWT_SECRET`).
   - Deploy `callsync-api-staging` first -> confirm `GET /health` and `GET /api/v1/health` return `200 OK`.
   - Deploy `callsync-worker-staging` from the same commit -> confirm worker startup logs (`CallSync Celery worker is ready`), Beat scheduler active, and `check_worker_health(check_redis=True)` returns `{"status": "ok", "database": "ok", "redis": "ok"}`.
7. **Execute Validation Matrix (`CALLSYNC_STAGING_VALIDATION_MATRIX.md`):** Register two isolated test organizations (`Staging Alpha`, `Staging Beta`) and verify all 18 gates before pilot sign-off.

---

## 7. Security Checklist

- [ ] Dedicated Supabase staging DB & private bucket (`public = false`) separate from dev and future prod.
- [ ] `CALLSYNC_ENV=staging` set (disables non-prod shortcuts; enforces `CALLSYNC_JWT_SECRET >= 32` non-placeholder).
- [ ] Unique staging `CALLSYNC_JWT_SECRET` generated (`openssl rand -hex 32` / `secrets.token_hex(32)`).
- [ ] `CALLSYNC_CORS_ORIGINS` restricted strictly to approved staging origins (no `*` wildcard).
- [ ] `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`, `BREVO_API_KEY`, and `DATABASE_URL` stored only in Render secrets.
- [ ] Zero `.env` files committed (`git status` check).
- [ ] HTTPS/TLS enforced on all API endpoints, Supabase connections (`sslmode=require`), Redis (`rediss://`), and signed URLs (`300s` TTL).
- [ ] Staging email invitations restricted exclusively to owner-controlled test addresses; audio restricted to synthetic/authorized samples.
- [ ] Security hardening gap logged: `TrustedHostMiddleware` not yet in `apps/api/src/main.py` (track as pre-production hardening item).

---

## 8. Cost & Free-Tier Considerations

| Service | Free Tier Option? | Documented Free-Tier Constraints | Sleeps / Pauses? | Recommended Minimum Staging Config |
|---|---|---|---|---|
| **Render Web Service** (`callsync-api-staging`) | **Yes** (750 hrs/mo workspace pool, 512 MB RAM) | Spins down after 15 min idle -> cold start delay; drops idle SSE streams; 100 GB egress | **Yes (15 min idle)** | Free tier acceptable for scripted API tests; **Starter ($7/mo)** needed for always-on SSE/mobile tests |
| **Render Background Worker** (`callsync-worker-staging`) | **No** (Background Workers require Starter+) | Starts at **$7/mo**, 512 MB RAM, 0.5 vCPU | **No** (paid always-on) | **Starter ($7/mo)** single worker with embedded Beat `-B` |
| **Render Key Value / Upstash Redis** | **Yes** (Render Free 25 MB; Upstash Free limited cmds/day) | Render Free Key Value capped at 25 MB RAM & ephemeral; small queues only | No (but ephemeral/eviction risk) | Render Free Key Value (for light smoke) or Upstash Free; paid $10/mo Key Value before load testing |
| **Supabase PostgreSQL + Storage** | **Yes** (500 MB DB, 1 GB Storage, 5 GB egress) | **50 MB max single file upload** on Free Storage; max 2 free projects | **Yes (pauses after 7 days inactivity)** | Supabase Free (set staging upload cap `50 MB` to test) OR **Supabase Pro ($25/mo)** for full 100 MB testing & no pause |
| **Google Gemini API** | **Yes** (AI Studio Free Tier) | Strict RPM/RPD quotas; **Free-tier inputs may be used by Google to improve models** | No | AI Studio Free Tier for **synthetic audio only**; Paid tier required for confidential pilot/production audio |
| **Brevo** | **Yes** (Free plan) | **300 emails/day** combined cap; includes Brevo footer; verified sender required | No | Brevo Free plan (more than sufficient for staging invites) |

**Minimum Monthly Staging Cost Summary:**  
- Lowest viable real-Celery staging cost = **~$7/month** (1 Render Starter Background Worker for Celery + Beat `-B`; all other components on Free tiers with 50 MB upload cap & synthetic audio only).  
- Full-fidelity staging (always-on API + Worker, 100 MB uploads, non-pausing Supabase DB, non-training Gemini) = **~$39+/month + metered Gemini/Redis usage** (Render API $7 + Worker $7 + Supabase Pro $25 + Gemini Pay-as-you-go).

---

## 9. Rollback Procedures

1. **Application Rollback (API + Worker):** Re-deploy the previous verified Git commit SHA on both `callsync-api-staging` and `callsync-worker-staging` simultaneously via Render dashboard (`Rollback to deploy`).
2. **Database Schema Rollback (`0004` -> `0003`):** Only after stopping traffic and taking a `pg_dump`, run `alembic downgrade 0003_step3_rec_ai_review` (converts 20 `jsonb` columns back to `json` and drops `0004` outbox/attempt/version columns).
3. **Emergency Secret Rotation:** Immediately revoke compromised staging keys in Supabase (`service_role`), Google AI Studio, Brevo, Redis, or rotate `CALLSYNC_JWT_SECRET` (invalidating all staging access tokens immediately) and `users.auth_epoch` / `refresh_tokens`.
4. **Stranded Job Recovery:** After rollback or Redis outage, execute `recover_unpublished_jobs_task` once Redis/worker returns.

---

## 10. Outstanding Decisions & Manual Owner Actions

### Outstanding Decisions (For Product Owner Sign-Off Before Staging Implementation)
1. **Budget / Tier Selection:** Confirm **$7/mo minimal staging** (Render Free Web + Starter Worker `-B` + Supabase Free w/ temporary 50 MB upload cap) vs **~$39/mo full-fidelity staging** (100 MB uploads + non-sleeping API/DB).
2. **`ffmpeg` Containerization:** Approve adding a `infrastructure/containers/Dockerfile` (outside this plan-only task) so Render Staging Worker supports `>25 min` non-WAV audio segmentation alongside WAV.
3. **Redis Provider Choice & TLS Fix:** Choose Render Key Value (internal private network) vs Upstash Redis (`rediss://` TLS, noting `?ssl_cert_reqs=CERT_REQUIRED` or future `celery_app.py` SSL option if TLS fails without query param).
4. **Security Hardening Approval:** Approve adding `TrustedHostMiddleware` (`CALLSYNC_TRUSTED_HOSTS`) and an optional staging Brevo recipient allowlist before exposing staging URLs publicly.
5. **Gemini Privacy Tier:** Confirm whether staging tests will use **only synthetic/public audio** on Gemini Free Tier, or enable Cloud Billing on AI Studio to opt out of training on pilot recordings.

### Manual Owner Actions Required Before Execution
1. Create/access accounts for Render, Supabase, Upstash (if chosen), Google AI Studio, and Brevo.
2. Provision isolated `callsync-staging` resources (DB, private bucket, Redis, Worker, API, API keys) using Render Secret settings — **never paste secrets into prompts or commit `.env` files**.
3. Verify sender email/domain DNS records (SPF/DKIM) in Brevo.
4. Provide 3–5 **synthetic or explicitly consent-cleared** pilot audio recordings covering English (`en-IN`), Hindi (`hi`), Marathi (`mr`), >18 MB (Files API), and >25 min (segmentation).
