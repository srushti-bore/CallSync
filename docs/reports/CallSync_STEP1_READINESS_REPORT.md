# CallSync — Step 1: Environment & Backend Readiness Verification Report

**Report Date:** 2026-12-10  
**Mode:** Strictly Read-Only Verification (`0` source files, `.env` files, packages, or migrations modified; zero secret values printed or exposed).  
**Governing Authorities:** [CallSync_PRD.md](file:///d:/CallSync/docs/CallSync_PRD.md) (scope & priority), [CallSync_SRS_Consolidated_Final.md](file:///d:/CallSync/docs/CallSync_SRS_Consolidated_Final.md) (testable requirements), [CallSync_TDD_v0.1.md](file:///d:/CallSync/docs/architecture/CallSync_TDD_v0.1.md), [ADR-001–ADR-011](file:///d:/CallSync/docs/adr/README.md), [CallSync_COMPLETE_IMPLEMENTATION_STATUS_AUDIT.md](file:///d:/CallSync/docs/reports/CallSync_COMPLETE_IMPLEMENTATION_STATUS_AUDIT.md).

---

## 1. Readiness Verdict Summary

| Domain | Classification | Summary Finding |
|---|---|---|
| **Offline Backend & Security Regression Suite** | **`VERIFIED`** | `.\.venv\Scripts\pytest.exe -v` passed **38/38 tests in 36.24s** (SQLite, eager Celery, mocked Storage/Gemini/Brevo). |
| **Live Supabase Dev PostgreSQL Connectivity & FastAPI Health** | **`VERIFIED`** *(DB reachable; schema unapplied)* | Connected to `aws-1-ap-southeast-2.pooler.supabase.com:5432` (PostgreSQL `17.12`, user `postgres`); `GET /health` -> `200` and `GET /api/v1/health` -> `200 {'status': 'ready', 'database': 'ok'}`. |
| **Local `.env` Placement & Connection URI Hygiene** | **`FAILED`** *(Misplaced + missing SSL & explicit driver)* | `apps/api/.env` exists (`36` keys), **root `d:\CallSync\.env` is missing** (`Settings()` falls back to `localhost:5432/callsync` + insecure JWT when run from repo root), `CALLSYNC_DATABASE_URL` uses `postgresql://` without `?sslmode=require`, and `CALLSYNC_DB_POOL_SIZE` is omitted (defaults to `5`). |
| **Supabase Dev Alembic Migrations (`0001`–`0004`)** | **`FAILED`** *(Not Applied Yet)* | Public schema has **0 tables** (`alembic_version` absent); `pg_trgm 1.6` is available (`installed_version: None`) but not yet installed. |
| **WSL2 & Local Redis (`localhost:6379`)** | **`FAILED`** | `wsl.exe -l -v` reports WSL is **not installed**; `redis://localhost:6379/0` times out (`TimeoutError`). |
| **Celery Worker & Beat Configuration** | **`VERIFIED`** *(Config)* / **`NOT VERIFIED`** *(Live Execution)* | Celery app binds 4 tasks (`process_recording_pipeline`, `execute_recording_deletion`, `recover_unpublished_jobs`, `cleanup_abandoned_uploads`) and 2 Beat schedules cleanly in Python; live broker/worker runtime is **`NOT VERIFIED`** without Redis & migrated DB. |
| **Live External Providers (Supabase Storage, Gemini API, Brevo)** | **`NOT VERIFIED`** | API keys/URLs in `apps/api/.env` are intentionally blank (`False`) for initial setup; no live cloud calls ran. |

---

## 2. Environment Verification Results

Inspected without reading or printing any secret values (`Test-Path`, key-name scan, `urlparse` masked host/port/scheme checks):

### 2.1 Environment File Locations & Loading

| File Path | On-Disk Status | Consumer Behavior Verified | Verdict |
|---|---|---|---|
| `d:\CallSync\.env` (Repo Root) | **MISSING** | [settings.py](file:///d:/CallSync/backend/platform/config/settings.py#L21-L26) sets `env_file=".env"` relative to CWD (`d:\CallSync`). Running `uvicorn`/`celery` from root loads **default** `Settings()` (`localhost:5432/callsync`, `jwt_custom=False`) instead of Supabase! | **`FAILED`** |
| `d:\CallSync\apps\api\.env` | **EXISTS** (`36` keys) | Loaded **only** when passed explicitly (`Settings(_env_file="apps/api/.env")`) or if commands run with CWD=`apps/api/` (which breaks root `alembic.ini` paths). | **`VERIFIED`** *(Exists, needs root placement/parity)* |
| `d:\CallSync\apps\worker\.env` | **MISSING** | Celery worker started from root would also miss `apps/api/.env`. | **`NOT APPLICABLE`** if root `d:\CallSync\.env` is used |

### 2.2 Masked Runtime Settings Comparison (`Settings` Audit)

| Check | CWD Default (`d:\CallSync\.env` absent) | `apps/api/.env` (`Settings(_env_file=...)`) | Finding & Risk | Verdict |
|---|---|---|---|---|
| `CALLSYNC_ENV` | `development` | `development` | Safe development mode. | **`VERIFIED`** |
| `CALLSYNC_DATABASE_URL` scheme & driver | `postgresql+psycopg` | `postgresql` (SQLAlchemy 2.1.10 auto-detected `psycopg` driver) | Should explicitly use `postgresql+psycopg://` to guarantee deterministic `psycopg3` resolution across Alembic and SQLAlchemy. | **`VERIFIED`** *(Auto-detected)* / Fix recommended |
| `CALLSYNC_DATABASE_URL` host & port | `localhost:5432/callsync` | `aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres` | Correctly targets Supabase **Session Pooler (`:5432`)**, avoiding Transaction Pooler `:6543`. | **`VERIFIED`** |
| SSL query parameter (`sslmode`) | `False` | `False` (`has_sslmode=False`) | Missing explicit `?sslmode=require` (or `sslmode=verify-full&sslrootcert=...`) required by `DAT-015` / `SEC-001` and local setup standards. | **`FAILED`** *(Unverified TLS cert enforcement)* |
| Pool settings (`db_pool_size` / `max_overflow`) | `5` / `10` | `5` (default, omitted from `.env`) / `5` | Safe connection budget (`<= 20` across API + Worker); add `CALLSYNC_DB_POOL_SIZE=5` explicitly for clarity. | **`VERIFIED`** |
| `CALLSYNC_JWT_SECRET` | Default placeholder (`jwt_custom=False`) | Non-placeholder `>= 32` chars (`jwt_custom=True`) | Properly configured in `apps/api/.env`, inactive at root until `.env` is at `d:\CallSync\.env`. | **`VERIFIED`** *(in `apps/api/.env`)* |
| Optional integrations (`Brevo`, `Supabase Storage`, `Gemini`) | `False` | All `False` (blank) | Intentionally deferred until live integration tests. | **`NOT VERIFIED`** *(Optional)* |

---

## 3. Supabase Development DB, FastAPI, WSL2, Redis & Celery Status

### 3.1 Supabase Development PostgreSQL & FastAPI Health

- **Live DB Connection (`BypassSandbox: true` read-only probe against `apps/api/.env`):**
  - `PG ping`: `1` (`VERIFIED`)
  - `PG version`: `PostgreSQL 17.12 on aarch64-unknown-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit` (`VERIFIED`)
  - `current_database(), current_user`: `('postgres', 'postgres')` (`VERIFIED`)
  - FastAPI `create_app` + `TestClient` against live Supabase DB:
    - `GET /health` -> **`200 {'status': 'ok', 'service': 'callsync-api'}`** (`VERIFIED`)
    - `GET /api/v1/health` -> **`200 {'status': 'ready', 'database': 'ok'}`** (`VERIFIED`)
- **Migration & Extension Status:**
  - `Public tables count`: **`0`** (`alembic_version`: **`NOT_PRESENT`**) — Migrations `0001`–`0004` are **NOT APPLIED YET** (`FAILED` readiness gate for runtime API auth/CRM/recording requests).
  - `pg_trgm`: Present in `pg_available_extensions` (`name='pg_trgm', default_version='1.6', installed_version=None`), **`NOT INSTALLED YET`**. Supabase schemas present include `public`, `extensions`, `auth`, `storage`, `realtime`, `vault`, `pgbouncer`.

### 3.2 WSL2 and Redis Status

- `wsl.exe -l -v`: Returned **`The Windows Subsystem for Linux is not installed.`** (`FAILED`)
- Local TCP `127.0.0.1:6379` & `redis.Redis.from_url("redis://localhost:6379/0").ping()`: **`TimeoutError: Timeout connecting to server`** (`FAILED`)

### 3.3 Celery Worker & Beat Status

- **Configuration & Task Registration (`VERIFIED` in Python):**
  - `create_celery_app(api_settings)` cleanly initializes without connecting until task/worker execution.
  - Registered CallSync tasks (`4`):
    1. `callsync.cleanup_abandoned_uploads`
    2. `callsync.execute_recording_deletion`
    3. `callsync.process_recording_pipeline`
    4. `callsync.recover_unpublished_jobs`
  - Configured Celery Beat schedule (`2`): `recover-unpublished-outbox-jobs`, `cleanup-abandoned-upload-sessions`.
- **Live Execution & Worker Health (`NOT VERIFIED`):** Cannot run live worker or Beat without WSL2 Redis + applied Supabase schema (`0001`–`0004`).

---

## 4. Backend Gap Reconciliation (PRD, SRS, TDD, ADRs)

Reconciled strictly against PRD v1.1 (scope/priority authority), SRS v1.3 (requirement authority), TDD v0.1, and ADRs:

### 4.1 Five Audit-Reported Gaps Reconciled

| # | Area | Authoritative ID & Priority | Expected Behaviour | Actual Implementation Status | Blocks Web Admin Dashboard? | Recommended Action |
|---|---|---|---|---|---|---|
| **1** | **CRM `PATCH` / archive operations** | SRS `CRM-001`, `CRM-002`, `CRM-003`, `CRM-004` (**P0**); PRD `CRM-001` (**P0**) | Authorized users MUST be able to **create, view, update, and archive** leads, contacts, accounts/customers, and opportunities/deals; preserve audit/history and `archived_at` (SRS §10.4). | `archived_at` columns & query filters exist in [crm/models.py](file:///d:/CallSync/backend/modules/crm/domain/models.py) and [crm/service.py](file:///d:/CallSync/backend/modules/crm/application/service.py), **but only `merge_records` archives records; `PATCH`/update and archive endpoints do not exist.** (**`PARTIALLY IMPLEMENTED`**) | **YES — Direct P0 Web Blocker.** Web Admin CRM pages cannot edit records or archive deals/leads/contacts/accounts. | **Implement before Web Dashboard** (`PATCH /crm/{accounts,contacts,leads,opportunities}/{id}` + `POST .../archive` + audit logging + tenant-isolation tests). |
| **2** | **Notes model and API** | SRS §10.2 (**P0** defines `note` as an `Activity` type); PRD `CRM-001` (**P0**); TDD §3.1/§6.1 (`notes`) | Maintain customer notes combined into chronological CRM timeline (`CRM-007` P0). | SRS §10.2 explicitly models `note` under `Activity` (`call, meeting, email, note, visit`). Implemented in `crm_activities` (`_VALID_ACTIVITY_TYPES`), `POST /api/v1/crm/activities`, and `GET /api/v1/crm/timeline/{entity_type}/{entity_id}`. (**`VERIFIED` via Activity; separate `notes` table `NOT APPLICABLE`** per SRS §10.2; **`PARTIALLY IMPLEMENTED`** for standalone activity list/edit). | **NO for separate table; MINOR convenience gap for `GET /crm/activities`.** Web timeline works via `POST /crm/activities` (`activity_type="note"`) + `GET /crm/timeline/...`. | **Do NOT add a redundant `notes` table** (update TDD doc note cleanly later); optionally add `GET /api/v1/crm/activities` (filterable by `activity_type=note`). |
| **3** | **Password reset functionality** | SRS `AUTH-016` (**P0**), §4.3 (**P0**), §13.3 (**Brevo password resets**); TDD §5 | Password reset/change flow must revoke active sessions (`auth_epoch` + `refresh_tokens`) and emit tenant-attributed audit events without logging secrets/tokens. | `auth_epoch` increment/validation exists on logout/membership updates, **but no forgot-password, reset-confirm, or change-password endpoints/tokens exist** in [auth.py](file:///d:/CallSync/apps/api/src/routes/auth.py). (**`NOT IMPLEMENTED`**) | **Partial / P0 Pilot Auth Blocker.** Initial dev login/invites work without it, **but** Web Auth UI & P0 `AUTH-016` completeness require self-service password reset & change-password before pilot. | **Implement in Pre-Web Backend Closure** (`POST /auth/password-reset/request`, `POST /auth/password-reset/confirm`, `POST /auth/change-password`, reusing `BrevoEmailAdapter` & `auth_epoch`). |
| **4** | **Recording `legal_hold` API** | PRD `REC-004` & `GOV-002` (**P0**); SRS `REC-012`, `DAT-007`, `SEC-015` (**P0**) | Configurable retention and legal hold preventing deletion (`"held"` status) by authorized privacy/admin roles with audit logging. | `Recording.legal_hold` column & hold enforcement inside `request_deletion()` / `execute_deletion()` already exist in [recording/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py), **but no API endpoint toggles `legal_hold`, and `RecordingResponse` omits `legal_hold`!** (**`PARTIALLY IMPLEMENTED`**) | **YES — P0 Compliance/Governance Web Blocker.** Admins cannot view, place, or lift legal holds on recordings from the Web UI. | **Implement small endpoint + schema update** (`PUT`/`PATCH /api/v1/recordings/{recording_id}/legal-hold` + expose `legal_hold` on `RecordingResponse` + audit event). |
| **5** | **Recording match candidates and review workflow** | PRD `REC-003` (**P0**); SRS §9 & `AGENTS.md §9` (**P0**); TDD §6.1 (`recording_match_candidates`) | Uncertain call-to-customer matches stay unlinked/pending review with evidence & manual correction (`"Never silently attach to the wrong CRM record"`). | `Recording` accepts optional `account_id`/`contact_id`/`lead_id`/`opportunity_id` only at `POST /upload-sessions` initiation. **No `recording_match_candidates` table, no matching service, no manual relink endpoint, and `RecordingResponse` hides CRM link IDs!** (**`NOT IMPLEMENTED`**) | **YES — P0 Recording Attribution Blocker.** Web Recording & Review workspace cannot display linked CRM entities, inspect uncertain match candidates, or manually link/correct recording-to-customer attribution. | **Implement before Web Recording/Review UI** (at minimum expose CRM links + `PATCH /recordings/{id}/crm-link` + `recording_match_candidates` model/migration if auto-suggestion candidates are generated in P0). |

### 4.2 Additional Genuinely Web-Blocking Backend Gaps Identified

1. **`RecordingResponse` Schema Missing CRM Link & Retention Metadata ([recording.py](file:///d:/CallSync/apps/api/src/schemas/recording.py#L42-L60)):**
   - Exposes status flags and filename, **but omits `account_id`, `contact_id`, `lead_id`, `opportunity_id`, `org_unit_id`, `legal_hold`, `retention_expires_at`, `source_type`**, preventing Web tables/cards from showing linked CRM customers or compliance badges. (**`PARTIALLY IMPLEMENTED` — Web blocker**)
2. **Single-Record CRM Detail Endpoints (`GET /crm/{accounts,contacts,leads,opportunities}/{id}`) & `GET /crm/activities`:**
   - Currently only paginated list endpoints + `GET /crm/timeline/{entity_type}/{entity_id}` exist (`crm.py`). Next.js App Router detail pages (`/crm/leads/[id]`, `/crm/accounts/[id]`) cannot deep-link directly by ID without loading the full list or lacking core fields on timeline responses. (**`PARTIALLY IMPLEMENTED` — Web blocker**)
3. **Platform Operations / Super Admin Support Grants (`ADM-001`, `AUTH-010`, `AUTH-011` P0; TDD §3.1/§6.1):**
   - `platform-operations` module and `support_access_grants` table are **`NOT IMPLEMENTED`**. Does **not** block building single-tenant Organization Admin/Manager dashboards (`apps/web/`), **but** blocks any P0 Super Admin console view & pilot P0 `ADM-001` completion.
4. **OpenAPI Contract Snapshot / Export (`packages/api-contracts/`):**
   - Currently `.gitkeep` only; generating/freezing FastAPI OpenAPI JSON before starting Next.js avoids frontend/backend type drift (`DEC-002`).

---

## 5. Automated Test & Command Verification Matrix

| Check Executed | Command / Method | Outcome | Classification |
|---|---|---|---|
| **Offline Automated Regression Suite (`38` tests)** | `.\.venv\Scripts\pytest.exe -v` (`BypassSandbox: true` for loopback `TestClient`) | **`38 passed in 36.24s`** (Steps 1–3 API, Auth, RBAC, CRM, Recordings, Gemini mocked adapter, Security, Review, Analytics, Tenant Isolation). | **`VERIFIED`** *(Offline / Mocked)* |
| **Live Supabase Dev DB Ping & FastAPI Health** | Python `create_engine` + `TestClient(create_app(Settings(_env_file="apps/api/.env")))` | `PG ping: 1`, `PostgreSQL 17.12`, `GET /health` -> `200`, `GET /api/v1/health` -> `200`. | **`VERIFIED`** *(Live Connectivity)* |
| **Supabase Schema & Extension Check** | `SELECT tablename FROM pg_tables`, `pg_extension`, `pg_available_extensions` | `0` tables in `public`, `alembic_version` absent, `pg_trgm 1.6` available (`installed_version=None`). | **`VERIFIED`** *(State Check)* → Migrations **`FAILED` (Pending Application)** |
| **WSL2 Availability** | `wsl.exe -l -v` | WSL is not installed on host. | **`FAILED`** |
| **Local Redis Connectivity** | `redis.Redis.from_url("redis://localhost:6379/0").ping()` | `TimeoutError` (port `6379` unreachable). | **`FAILED`** |
| **Celery App & Task Registration** | `create_celery_app(api_settings)` | `4` tasks + `2` Beat jobs registered. | **`VERIFIED`** *(Static Config)* |
| **Live Celery Worker / Beat / SSE PubSub** | Live task dispatch & worker run | Cannot test until WSL2 Redis & DB migrations exist. | **`NOT VERIFIED`** |
| **Live Gemini / Supabase Storage / Brevo** | Keys unset in `.env` | Intentionally left blank (`False`). | **`NOT VERIFIED`** |

---

## 6. Blockers, Risks, and Exact Recommended Remediation Sequence

### Current Blockers Preventing Step 1 Exit
1. **Env File Split (`d:\CallSync\.env` vs `apps/api/.env`) + Missing `postgresql+psycopg://` & `?sslmode=require`:** Running uvicorn/worker/alembic from root silently misses `apps/api/.env`.
2. **WSL2 & Local Redis Absent:** Blocks live async Celery worker, Beat outbox recovery, and Redis Pub/Sub SSE verification.
3. **Supabase Dev Schema Unmigrated (`0` tables):** Blocks real API auth/CRM/recording tests against Supabase PostgreSQL.
4. **Web-Blocking P0 Backend Endpoints Missing:** CRM `PATCH`/archive, detail `GET`, password reset, `legal_hold` toggle + response field enrichment, and recording-to-CRM matching/re-link.

### Exact Recommended Remediation Sequence (Pending Your Approval)

> **Do NOT execute any step below until you approve.**

1. **Step 1A — Local Environment & Infrastructure Fix (Safe Setup, Non-Feature):**
   - Consolidate env configuration cleanly at root `d:\CallSync\.env` *(you move/copy `apps/api/.env` to `d:\CallSync\.env` or keep synced without exposing secrets)*, ensure `CALLSYNC_DATABASE_URL` uses `postgresql+psycopg://...?sslmode=require`, and keep `CALLSYNC_DB_POOL_SIZE=5` + `CALLSYNC_DB_MAX_OVERFLOW=5`.
   - Install **WSL2 + Ubuntu + `redis-server`** (`wsl --install`, `sudo apt install redis-server`, `redis-cli ping` -> `PONG`).
   - Load `.env` into PowerShell `$env:CALLSYNC_DATABASE_URL`, run `.\.venv\Scripts\alembic.exe upgrade head` against the **Supabase Development** DB, confirm revision `0004_step3_remediation`, `pg_trgm` installed, `39` tables, `20` `jsonb` columns, and `4` GIN indexes.
   - Start local **FastAPI (`uvicorn`)**, **Celery Worker (`--pool=solo`)**, and **Celery Beat**, and run an end-to-end live local smoke test (API auth -> DB -> Redis -> Worker/Beat -> SSE `/events/stream`).
   - Create an initial Git baseline commit on `main`.
2. **Step 1B — Web-Blocking Backend Closure (Targeted Backend Sprint + Migration `0005` if schema added):**
   - Add CRM `PATCH`/archive + single-record `GET` routes (`CRM-001`–`CRM-004`) and `GET /crm/activities`.
   - Expose CRM link IDs, `org_unit_id`, `legal_hold`, `retention_expires_at`, and `source_type` on `RecordingResponse`, add `PUT/PATCH /recordings/{id}/legal-hold` (`REC-004`/`GOV-002`), and add recording match-candidate / manual CRM-link workflow (`REC-003`).
   - Add password reset / change-password flows (`AUTH-016` via `BrevoEmailAdapter` + `auth_epoch`).
   - *(Optional/scoped decision: decide whether P0 `platform-operations` / `support_access_grants` is built in Step 1B or separate admin task, and add `TrustedHostMiddleware` + `rediss://` TLS config before Render staging).*
   - Export OpenAPI schema contract snapshot to `contracts/api/v1/` / `packages/api-contracts/`.
   - Re-run full `pytest -v` + real Supabase Dev verification.
3. **Step 2 (Future) — Begin Web Admin Dashboard (`apps/web/`):**
   - Only after Step 1A + 1B pass **AND** you supply the finalized design reference.
   - Keep `apps/android/` deferred until Web Admin is validated and approved.
