# CallSync — Windows Local Development Setup Guide

**Target Environment:** Local Windows development (`CALLSYNC_ENV=development`) from `d:\CallSync`.  
**Database Architecture:** Remote **dedicated Supabase Development PostgreSQL project** via **Session Pooler** (`postgresql+psycopg://`, SSL enabled). *Do NOT install or require a separate local PostgreSQL server.*  
**Scope:** Local Windows FastAPI (`apps/api/`), Celery Worker & Beat (`apps/worker/`), WSL2 Redis, remote Supabase dev PostgreSQL, and offline 38-test `pytest` suite. *(Step 4 Next.js / Android is not started.)*

---

## 1. Local Development Architecture & Machine Status

| Component | Target Location & Mode | Verified Status on Host | Notes |
|---|---|---|---|
| **FastAPI API (`apps/api/`)** | Local Windows (`127.0.0.1:8000`) | Code ready in `d:\CallSync\.venv` (Python `3.13.5`) | Loads `.env` from `d:\CallSync\.env` via Pydantic `Settings`. |
| **Celery Worker & Beat (`apps/worker/`)** | Local Windows (`--pool=solo`) | Code ready in `d:\CallSync\.venv` | Requires `--pool=solo` on Windows; consumes local Redis and remote Supabase dev DB. |
| **Redis** | **Local WSL2 (Ubuntu `redis-server`)** | `wsl.exe` installed; distro not yet initialized | Run `wsl --install` (Admin PowerShell) and install `redis-server` inside Ubuntu (`127.0.0.1:6379`). |
| **Primary Dev Database** | **Remote Dedicated Supabase Development Project** | **Manual owner setup required** | Connect via **Session Pooler (`:5432`)** with `postgresql+psycopg://` and SSL (`sslmode=require` or `verify-full`). |
| **Repository `.env`** | Local Windows (`d:\CallSync\.env`) | **Not created yet** | Copy from `apps/api/.env.example`; `.env` and `.env.*` are already `.gitignore`d. |
| **Supabase Storage / Gemini / Brevo** | **Optional** (disabled/blank by default) | Blank / unconfigured | Using Supabase PostgreSQL does **not** require enabling Supabase Storage yet. |
| **Automated `pytest` Suite** | Local Windows (Offline SQLite + Mocks) | **38 passed** | Temp SQLite per test (`0001`–`0004`), eager Celery, `FakeEmailAdapter`, `InMemoryStorageAdapter`, `MockAIProvider`. |

> [!CAUTION]
> **Strict Environment Separation:**
> - Provision a **dedicated Supabase Development project** solely for local development.
> - **Never** connect local development to staging or production Supabase databases, credentials, or storage buckets.
> - **Never** commit `.env`, database passwords, connection strings, or Supabase service-role keys.

---

## 2. Supabase Development Database Setup & Session Pooler Rules

### 2.1 Why Session Pooler (`:5432`) and `postgresql+psycopg://`

- CallSync uses **SQLAlchemy 2.x** with **`psycopg` v3** (`psycopg==3.3.10` in `apps/api/requirements.txt`), so the DSN driver scheme **must** be `postgresql+psycopg://` (never `postgresql+psycopg2://` or bare `postgres://`).
- Use the Supabase **Session Pooler** endpoint (`<REGION>.pooler.supabase.com:5432`) for local development:
  - Supports IPv4 connections from standard Windows/ISP networks.
  - Preserves session-level state and `psycopg3` prepared statements used by SQLAlchemy.
  - **Do NOT use Transaction Pooler (`:6543`)** with CallSync's current SQLAlchemy + `psycopg3` engine configuration, because transaction pooling breaks server-side prepared statements across pooled transactions.
- **Connection pool discipline (`backend/platform/persistence/database.py`):**
  - `create_db_engine()` creates a SQLAlchemy `QueuePool` (`pool_pre_ping=True`) controlled by `CALLSYNC_DB_POOL_SIZE`, `CALLSYNC_DB_MAX_OVERFLOW`, and `CALLSYNC_DB_POOL_TIMEOUT_SECONDS`.
  - Keep `CALLSYNC_DB_POOL_SIZE=5` and `CALLSYNC_DB_MAX_OVERFLOW=5` locally so running both FastAPI and the Celery Worker simultaneously stays within conservative Supabase Session Pooler connection limits.
  - Alembic (`backend/migrations/env.py`) uses `pool.NullPool` during migrations, closing its connection immediately on exit.

### 2.2 SSL / TLS Certificate Verification

- **Minimum encrypted TLS (`sslmode=require`):**
  ```text
  postgresql+psycopg://postgres.<DEV_PROJECT_REF>:<DEV_DB_PASSWORD>@<REGION>.pooler.supabase.com:5432/postgres?sslmode=require
  ```
- **Recommended full certificate verification (`sslmode=verify-full`):**
  1. Download the Supabase Root CA certificate (`prod-ca-2021.crt`) from **Supabase Dashboard → Project Settings → Database**.
  2. Store it locally outside tracked source or in a gitignored path (for example `d:\CallSync\tmp\supabase-dev-ca.crt`).
  3. Set `CALLSYNC_DATABASE_URL` with `sslmode=verify-full` and `sslrootcert`:
     ```text
     postgresql+psycopg://postgres.<DEV_PROJECT_REF>:<DEV_DB_PASSWORD>@<REGION>.pooler.supabase.com:5432/postgres?sslmode=verify-full&sslrootcert=tmp/supabase-dev-ca.crt
     ```
  *(URL-encode any special characters in `<DEV_DB_PASSWORD>` before pasting into the URI.)*

### 2.3 Supabase Project Precautions & `pg_trgm`

Before running migrations for the first time on your dedicated Supabase development project:
1. Keep database network restrictions enabled where appropriate — **do not** weaken access controls unnecessarily or expose credentials.
2. **Do not** populate `CALLSYNC_SUPABASE_URL` or `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY` in `.env` unless you are explicitly testing private Supabase Storage (`SupabaseStorageAdapter`).
3. Verify the `pg_trgm` extension is available and enabled in a schema on `search_path` (`public`): migration `0002_step2_org_notifications_crm.py` runs `CREATE EXTENSION IF NOT EXISTS pg_trgm` and creates GIN trigram indexes (`gin_trgm_ops`). Using the Supabase `postgres.<DEV_PROJECT_REF>` database role or pre-enabling `pg_trgm` in `public` ensures DDL succeeds cleanly.

---

## 3. Step-by-Step Windows Setup (PowerShell)

Run all commands from the repository root (`d:\CallSync`) unless noted otherwise.

### Step 1 — Activate the Python Virtual Environment

```powershell
cd d:\CallSync
.\.venv\Scripts\Activate.ps1
python --version
```

*(If PowerShell blocks script execution once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)*

### Step 2 — Verify Python Dependencies

```powershell
python -m pip install -r apps/api/requirements.txt
```

### Step 3 — Create Root `.env` (`d:\CallSync\.env`)

`Settings` (`backend/platform/config/settings.py`) loads `.env` from `d:\CallSync\.env`. Start from `apps/api/.env.example` and generate a local-only JWT secret:

```powershell
Copy-Item apps/api/.env.example .env
python -c "import secrets; print('Dev JWT Secret:', secrets.token_hex(32))"
```

Edit `d:\CallSync\.env` manually (never commit it) and set:
- `CALLSYNC_ENV=development`
- `CALLSYNC_DATABASE_URL=postgresql+psycopg://postgres.<DEV_PROJECT_REF>:<DEV_DB_PASSWORD>@<REGION>.pooler.supabase.com:5432/postgres?sslmode=require` *(or `?sslmode=verify-full&sslrootcert=tmp/supabase-dev-ca.crt`)*
- `CALLSYNC_DB_POOL_SIZE=5`
- `CALLSYNC_DB_MAX_OVERFLOW=5`
- `CALLSYNC_DB_POOL_TIMEOUT_SECONDS=30`
- `CALLSYNC_JWT_SECRET=<PASTE_GENERATED_DEV_SECRET>`
- `CALLSYNC_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`
- `CALLSYNC_REDIS_URL=redis://localhost:6379/0`
- `CALLSYNC_CELERY_BROKER_URL=redis://localhost:6379/0`
- `CALLSYNC_CELERY_RESULT_BACKEND=redis://localhost:6379/0`
- `CALLSYNC_CELERY_TASK_ALWAYS_EAGER=false`
- Leave `CALLSYNC_BREVO_API_KEY`, `CALLSYNC_SUPABASE_URL`, `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY`, and `CALLSYNC_GEMINI_API_KEY` **blank** until those external integrations are explicitly tested.

### Step 4 — Install & Start Redis in WSL2 (Ubuntu)

Local Windows processes (FastAPI + Celery Worker + Celery Beat) connect to Redis on `redis://localhost:6379/0` exposed from WSL2:

1. In an **Administrator PowerShell**, install WSL2 + Ubuntu (reboot Windows if prompted):
   ```powershell
   wsl --install
   ```
2. Inside the WSL Ubuntu terminal, install and start `redis-server`:
   ```bash
   sudo apt update && sudo apt install -y redis-server
   sudo service redis-server start
   redis-cli ping
   ```
   Expected WSL output: `PONG`.
3. Verify connectivity from Windows PowerShell inside `.venv`:
   ```powershell
   python -c "import redis; print(redis.Redis.from_url('redis://localhost:6379/0').ping())"
   ```
   Expected Windows output: `True`.

### Step 5 — Export `.env` & Verify Supabase Connectivity Before Migrations

> [!IMPORTANT]
> **Critical Alembic vs. FastAPI Parity Rule:**  
> `backend/migrations/env.py` checks `os.getenv("CALLSYNC_DATABASE_URL")` **first**, and falls back to `alembic.ini`'s placeholder (`localhost:5432/callsync`) if that environment variable is not set in your PowerShell session — it does **not** automatically parse `.env`.  
> Always load `.env` into your PowerShell session before running `alembic.exe` so **Alembic and FastAPI target the exact same Supabase development database**.

Load `.env` variables into the current PowerShell process:

```powershell
Get-Content .env | Where-Object { $_ -match '^\s*[^#][^=]+=.*$' } | ForEach-Object {
    $k, $v = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim(), 'Process')
}
```

Verify the target host (masked — **never** print passwords) and verify PostgreSQL + `pg_trgm` connectivity before running any migration:

```powershell
python -c "from urllib.parse import urlparse; from sqlalchemy import text; from backend.platform.config import get_settings; from backend.platform.persistence import create_db_engine; s = get_settings(); u = urlparse(s.database_url); print('ENV:', s.env, '| HOST:', u.hostname, '| PORT:', u.port, '| USER:', u.username); e = create_db_engine(s); c = e.connect(); print('DB_PING:', c.execute(text('SELECT 1')).scalar(), '| PG_TRGM:', c.execute(text(\"SELECT extname FROM pg_extension WHERE extname='pg_trgm'\")).scalar()); c.close()"
```

### Step 6 — Pre-Migration Safety Checklist & Alembic Upgrade (Approval Required First)

**Wait for Product Owner approval before running `alembic upgrade head` against the Supabase development project.** Once approved, verify every item below first:

1. Confirm `ENV: development` and `HOST` matches your **dedicated development** Supabase project reference — **not** production.
2. Check current Alembic revision on the target DB:
   ```powershell
   .\.venv\Scripts\alembic.exe current
   ```
3. Back up / snapshot any important existing development data in Supabase before schema changes.
4. Run centralized migrations through `0004` (`0004_step3_remediation`):
   ```powershell
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\alembic.exe current
   ```
   Expected final revision: `0004_step3_remediation`.
5. Confirm worker DB health check (without Redis first, or with Redis running):
   ```powershell
   python -c "from backend.platform.config import get_settings; from apps.worker.src.health import check_worker_health; print(check_worker_health(get_settings(), check_redis=False))"
   ```

### Step 7 — Start FastAPI Locally (Windows)

```powershell
cd d:\CallSync
.\.venv\Scripts\uvicorn.exe apps.api.src.main:app --reload --host 127.0.0.1 --port 8000
```

Verify liveness & Supabase PostgreSQL readiness in another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

### Step 8 — Start Celery Worker (Windows `--pool=solo`)

Because Celery's default `prefork` pool fails on Windows (`billiard` multiprocessing), `--pool=solo` is required:

```powershell
cd d:\CallSync
.\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker --pool=solo -Q ai_processing,retention_deletion --loglevel=info
```

### Step 9 — Start Celery Beat Scheduler (Windows)

In a dedicated PowerShell terminal (storing the beat state file under `.gitignore`d `tmp/`):

```powershell
cd d:\CallSync
New-Item -ItemType Directory -Force tmp | Out-Null
.\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app beat --loglevel=info --schedule=tmp/celerybeat-schedule
```

### Step 10 — Run the Complete Offline `pytest` Suite (No Supabase or Redis Needed)

Automated tests in `tests/` and `apps/api/tests/` remain completely isolated using temporary SQLite databases migrated `0001`–`0004`, Celery eager mode (`task_always_eager=True`), `FakeEmailAdapter`, `InMemoryStorageAdapter`, and `MockAIProvider`:

```powershell
cd d:\CallSync
.\.venv\Scripts\pytest.exe -v
```

Expected output: `38 passed`.
