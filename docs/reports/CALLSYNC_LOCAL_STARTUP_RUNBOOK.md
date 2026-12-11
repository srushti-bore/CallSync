# CallSync — Local Development Startup Runbook

> **Policy:** `LOCAL FIRST -> VERIFY -> APPROVE -> PRODUCTION`  
> Always connect local development ONLY to the dedicated **Supabase Development** project, **local WSL2 Redis (`127.0.0.1:6379`)**, **local FastAPI (`127.0.0.1:8000`)**, **local Celery (`--pool=solo`)**, and **local Next.js (`http://localhost:3000`)**. Never use production databases or production credentials in local `.env` files.

---

## 1. Prerequisites

- **Node.js `24.x`** + **npm `11.x`** with root workspace dependencies installed (`node_modules/` present at repo root).
- **Python `3.13`** virtual environment at `D:\CallSync\.venv` with project packages installed.
- **WSL2 Ubuntu** containing `redis-server` (`v8.x`) configured to bind strictly to loopback (`127.0.0.1 -::1`, `protected-mode yes`).
- Dedicated **Supabase Development** project with a **private** Storage bucket named `callsync-recordings`.

---

## 2. Environment Configuration Checklist

Do **not** commit `.env` or `.env.local` files to Git.

### A. Backend & Worker (`apps/api/.env`)
Verify against [apps/api/.env.example](file:///d:/CallSync/apps/api/.env.example):
- [ ] `CALLSYNC_ENV=development`
- [ ] `CALLSYNC_DATABASE_URL` points to the **Supabase Development** database **AND includes `?sslmode=require`**
- [ ] `CALLSYNC_JWT_SECRET` set to a local dev secret (>= 32 chars, distinct from production)
- [ ] `CALLSYNC_CORS_ORIGINS=http://localhost:3000`
- [ ] `CALLSYNC_REDIS_URL=redis://localhost:6379/0`
- [ ] `CALLSYNC_CELERY_BROKER_URL=redis://localhost:6379/1`
- [ ] `CALLSYNC_CELERY_RESULT_BACKEND=redis://localhost:6379/2`
- [ ] `CALLSYNC_SUPABASE_URL` set (Dev project HTTPS URL)
- [ ] `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` set (Dev service-role key; never shared with `apps/web/`)
- [ ] `CALLSYNC_SUPABASE_STORAGE_BUCKET=callsync-recordings` (verified Private)
- [ ] `CALLSYNC_GEMINI_API_KEY` set (Dev/test Gemini API key)
- [ ] `CALLSYNC_BREVO_API_KEY` set (Dev/test key if testing invitations/password resets)
- *(Optional)* `apps/worker/.env` is not required locally because [settings.py](file:///d:/CallSync/backend/platform/config/settings.py) falls back cleanly to `apps/api/.env`.

### B. Web BFF (`apps/web/.env.local`)
Copy from [apps/web/.env.example](file:///d:/CallSync/apps/web/.env.example):
- [ ] `CALLSYNC_API_BASE_URL=http://localhost:8000`
- [ ] `NEXT_PUBLIC_APP_NAME=CallSync`
- Never add `CALLSYNC_JWT_SECRET`, `CALLSYNC_DATABASE_URL`, `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY`, or `CALLSYNC_GEMINI_API_KEY` to `apps/web/.env.local`.

---

## 3. Dependency-Ordered Startup Commands (PowerShell)

Open dedicated terminals from `D:\CallSync` in this exact order:

### Step 1 — Start & Verify WSL2 Redis (`127.0.0.1:6379`)
```powershell
wsl -d Ubuntu -- sudo service redis-server start
wsl -d Ubuntu -- redis-cli ping
```
Expected: `PONG`.

Verify Windows Python can reach WSL2 Redis and Supabase Dev PostgreSQL over TLS (prints zero secrets):
```powershell
D:\CallSync\.venv\Scripts\python.exe -c "import sqlalchemy as sa, redis; from backend.platform.config import get_settings; s = get_settings(); r = redis.Redis.from_url(s.redis_url, socket_connect_timeout=2); e = sa.create_engine(s.database_url); c = e.connect(); print('REDIS_PING=', r.ping(), 'SELECT_1=', c.execute(sa.text('SELECT 1')).scalar(), 'SSL=', c.execute(sa.text('SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()')).scalar()); c.close(); e.dispose()"
```
Expected: `REDIS_PING= True SELECT_1= 1 SSL= True`.

Verify Alembic revision is at head (read-only):
```powershell
D:\CallSync\.venv\Scripts\alembic.exe current
```
Expected: `0005_step1b_web_blocking_p0 (head)`.

### Step 2 — Start FastAPI Backend (`127.0.0.1:8000`)
```powershell
cd D:\CallSync
D:\CallSync\.venv\Scripts\uvicorn.exe apps.api.src.main:app --host 127.0.0.1 --port 8000 --reload
```

### Step 3 — Start Celery Worker (Windows `--pool=solo`)
Open a second PowerShell terminal:
```powershell
cd D:\CallSync
D:\CallSync\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker -Q ai_processing,retention_deletion --pool=solo --loglevel=info
```
*(Optional Beat terminal for scheduled outbox recovery / abandoned-upload cleanup every 60s/900s:)*
```powershell
cd D:\CallSync
D:\CallSync\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app beat --loglevel=info
```

### Step 4 — Start Next.js Web Admin (`http://localhost:3000`)
Open a third PowerShell terminal:
```powershell
cd D:\CallSync
npm.cmd run dev:web
```
*(To test the production bundle with strict middleware nonce CSP instead of dev HMR:)*
```powershell
cd D:\CallSync
npm.cmd run build:web
npm.cmd --workspace=@callsync/web run start
```

---

## 4. Health Verification Commands

Run in a fourth PowerShell terminal after all services are up:

```powershell
# 1. FastAPI Liveness
Invoke-RestMethod http://127.0.0.1:8000/health
# Expected: @{status=ok; service=callsync-api}

# 2. FastAPI + Supabase Dev Readiness
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
# Expected: @{status=ready; database=ok}

# 3. Celery Worker Ping
D:\CallSync\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app inspect ping
# Expected: 'ok': 'pong'

# 4. Next.js Web Landing Page HTTP Status
(Invoke-WebRequest http://localhost:3000 -UseBasicParsing).StatusCode
# Expected: 200
```

---

## 5. Offline Verification Suite (Safe Without Live Cloud Services)

```powershell
cd D:\CallSync
npm.cmd run typecheck:web
npm.cmd --workspace=@callsync/api-contracts run typecheck
npm.cmd run lint:web
npm.cmd run test:web
npm.cmd run build:web
D:\CallSync\.venv\Scripts\pytest.exe -q
```

---

## 6. Clean Shutdown Commands

1. Press `Ctrl+C` in the **Next.js (`:3000`)**, **Celery**, and **FastAPI (`:8000`)** terminals.
2. Optionally stop WSL2 Redis when done:
```powershell
wsl -d Ubuntu -- sudo service redis-server stop
```

---

## 7. Common Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| `TimeoutError` connecting to `localhost:6379` | WSL2 Ubuntu / `redis-server` not started after Windows reboot/sleep | Run `wsl -d Ubuntu -- sudo service redis-server start` and check `redis-cli ping` |
| `SSL_IN_USE=False` on Supabase Dev DB | `CALLSYNC_DATABASE_URL` in `apps/api/.env` omits `?sslmode=require` | Append `?sslmode=require` to `CALLSYNC_DATABASE_URL` in `apps/api/.env` (never use `?sslmode=disable`) |
| `DependencyError: Private Supabase Storage is not configured.` | `CALLSYNC_SUPABASE_URL` or `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` empty | Populate dev Supabase Storage credentials in `apps/api/.env` and ensure private bucket `callsync-recordings` exists |
| Celery worker crashes immediately with `ValueError: not enough values to unpack` on Windows | Prefork pool used instead of Windows-safe `--pool=solo` | Always pass `--pool=solo` to `celery worker` on Windows |
| BFF `503` in Next.js or `CORS_REJECTED` | FastAPI not running on `:8000` or mismatch with `CALLSYNC_API_BASE_URL` / `CALLSYNC_CORS_ORIGINS` | Confirm FastAPI on `127.0.0.1:8000` and `http://localhost:3000` in both `.env` files |
| `CSRF_REJECTED` (`403`) on `http://127.0.0.1:3000` vs `http://localhost:3000` | Mixed loopback hostnames | Access the web UI consistently via `http://localhost:3000` |
