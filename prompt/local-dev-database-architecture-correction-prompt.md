# IMPORTANT ARCHITECTURE CORRECTION — CallSync Local Development Database

This is a correction to the previously provided CallSync Local Development Environment Setup instructions.

The Product Owner has made a final decision regarding the local database architecture.

## 1. Updated database decision

CallSync will use Supabase PostgreSQL as its database for LOCAL DEVELOPMENT.

Do not require or install a separate local PostgreSQL server.

The application itself will continue running locally on the Windows laptop.

The architecture is:

- Local Windows: FastAPI application.
- Local Windows: Celery Worker.
- Local Windows: Celery Beat.
- Local WSL2: Redis.
- Remote Supabase: PostgreSQL database for local development.
- SQLAlchemy: Existing ORM.
- Alembic: Existing centralized migration system.

## 2. Environment separation

Maintain three independent environments:

### Development

- Application runs on Windows locally.
- Database: Dedicated Supabase development project.
- Redis: Local Redis through WSL2.
- Celery Worker: Local process.
- Celery Beat: Local process.
- Automated tests: Existing SQLite fixtures where appropriate.
- Mock integrations: Existing fake/in-memory adapters.

### Staging

Not being configured at this time.

Do not provision staging resources.

### Production

- Separate Supabase production project.
- Separate production PostgreSQL database.
- Separate production credentials.
- Never reuse the development database or credentials.

## 3. Database configuration changes

Inspect the existing Settings, database.py, Alembic env.py and environment examples.

Use the existing `CALLSYNC_DATABASE_URL` setting.

Configure local development to connect to the dedicated Supabase PostgreSQL database.

Requirements:

1. Use the Supabase Session Pooler connection for the application's SQLAlchemy connection when appropriate.
2. Verify the actual connection format and driver requirements.
3. Use SSL with certificate verification where supported.
4. Preserve SQLAlchemy and centralized Alembic architecture.
5. Ensure Alembic and the FastAPI application target the same development database.
6. Keep environment-specific database configuration.
7. Never default local development to production.
8. Never commit database passwords or connection strings.

Do not invent or rename existing settings without justification.

## 4. Supabase-specific precautions

- Use a dedicated development Supabase project.
- Never connect local development to the production project.
- Use the least-privileged database credentials compatible with SQLAlchemy and Alembic.
- Do not expose Supabase service-role keys to the application unnecessarily.
- Do not enable public database access.
- Verify PostgreSQL connectivity before migrations.
- Verify `pg_trgm` availability and required permissions.

## 5. Other services

This decision changes ONLY the database hosting arrangement.

It does not authorize moving all services to Supabase.

Keep:

- Redis local through WSL2.
- Celery Worker local.
- Celery Beat local.
- Existing in-memory/fake storage adapters for offline tests.
- FakeEmailAdapter for offline tests.
- MockAIProvider for automated tests.

Gemini, Supabase Storage, and Brevo live integrations should remain optional until separately configured and tested.

Do not assume that using Supabase PostgreSQL means Supabase Storage must also be enabled.

## 6. Database pool and migration safety

Inspect the current SQLAlchemy QueuePool configuration.

Ensure connection limits are appropriate for the Supabase development project.

Avoid exhausting Supabase's connection limits.

Use the Session Pooler for persistent application connections where appropriate.

Do not use Transaction Pooler without verifying compatibility with the application's prepared-statement behavior.

Before running migrations:

- Confirm the exact database host and project.
- Confirm the environment is development.
- Confirm it is not the production database.
- Verify current migration revision.
- Back up important existing development data if any exists.

Never execute destructive migrations against production.

## 7. Required documentation updates

Update the previously generated local setup documentation.

The following files must reflect the corrected architecture:

- `docs/development/CALLSYNC_LOCAL_SETUP_GUIDE.md`
- `docs/development/CALLSYNC_LOCAL_ENVIRONMENT_REFERENCE.md`
- `.env.example`, only if required.

Remove instructions requiring local PostgreSQL installation.

Add precise Supabase development database setup instructions.

Include PowerShell commands and secure connection configuration.

## 8. Strict boundaries

- Do not provision staging.
- Do not provision production.
- Do not create a new Supabase project automatically.
- Do not change application architecture.
- Do not modify database models or migrations.
- Do not alter existing test behavior.
- Do not remove SQLite test support.
- Do not expose credentials.
- Do not modify Step 4 directories.

## 9. Final report

Report:

1. Updated local architecture.
2. Exact environment variables.
3. Required Supabase project configuration.
4. Session Pooler connection instructions.
5. Redis installation requirements.
6. Exact PowerShell setup commands.
7. Migration safety instructions.
8. Updated documentation files.
9. Remaining manual actions.

This is a configuration and documentation correction, not permission to provision infrastructure.

Wait for Product Owner approval before executing database migrations or making additional changes.
