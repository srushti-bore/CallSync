# CallSync — Local Development Environment Setup

## Objective

Prepare the existing CallSync repository for local development on Windows from scratch.

The owner has not configured the local environment variables or external infrastructure yet.

This task is strictly for LOCAL DEVELOPMENT.

## Step 1 — Inspect before changing anything

Read:

- AGENTS.md
- Latest CallSync SRS
- CallSync TDD
- ADRs
- Backend Settings implementation
- Existing `.env.example` files
- Database configuration
- Alembic configuration
- Redis and Celery configuration
- Worker configuration
- Existing testing documentation

Identify the exact environment variable names and defaults from the actual code.

Do not invent variable names.

## Step 2 — Local environment configuration

Prepare a complete local development configuration.

Requirements:

- `CALLSYNC_ENV=development`
- Local PostgreSQL connection.
- Local Redis connection.
- Development-only JWT signing secret.
- Appropriate local CORS configuration.
- SQLite-compatible automated test configuration where already supported.
- Celery eager mode for offline tests.
- Real Celery execution configuration for local worker testing.
- FakeEmailAdapter for initial email testing.
- In-memory storage adapter for offline tests where appropriate.
- Mock AI provider for offline tests.

Keep Gemini and Supabase credentials optional until their real integrations are tested.

Do not configure production or staging credentials.

## Step 3 — Windows setup documentation

Prepare clear PowerShell commands for:

1. Activating the existing Python virtual environment.
2. Installing dependencies.
3. Creating the local `.env`.
4. Creating the local PostgreSQL database.
5. Running Alembic migrations through `0004`.
6. Starting Redis.
7. Starting FastAPI.
8. Starting Celery Worker.
9. Starting Celery Beat.
10. Running the complete pytest suite.

Inspect the actual project structure before writing commands.

## Step 4 — Database configuration

Verify:

- Local PostgreSQL connection.
- SQLAlchemy connectivity.
- Alembic upgrade to head.
- Required extensions and PostgreSQL-specific behavior.
- Tenant isolation.

Never connect local development to production Supabase.

## Step 5 — Redis and Celery

Prepare a reliable local Redis setup for Windows.

Check whether Redis is available locally.

If native Windows Redis is unavailable, recommend a compatible local option such as WSL2 or another supported local installation.

Do not silently replace Redis with an incompatible substitute.

## Step 6 — Deliverables

Create:

- `docs/development/CALLSYNC_LOCAL_SETUP_GUIDE.md`
- `docs/development/CALLSYNC_LOCAL_ENVIRONMENT_REFERENCE.md`

Update `.env.example` only if necessary.

Do not overwrite or expose existing `.env` secrets.

## Strict boundaries

- No staging setup.
- No production setup.
- No cloud provisioning.
- No application architecture changes.
- No database schema changes.
- No new migrations.
- No Step 4 implementation.
- Do not delete existing tests.
- Preserve the existing 38-test regression suite.

## Final report

Tell the owner:

1. What was already configured.
2. What was missing.
3. Exact environment variables required.
4. PostgreSQL installation/configuration status.
5. Redis installation/configuration status.
6. Exact PowerShell commands to run.
7. Any manual actions required.
8. Files created or modified.

Do not claim local services are running unless actually verified.

save this prrompt to the prompt folder
