# CallSync Backend API (`apps/api/`)

Python + FastAPI transport layer serving web and Android clients over `/api/v1`.

## Local Setup

1. Create a local `.env` from `apps/api/.env.example` (never commit real secrets).
2. Install dependencies into the project virtual environment:
   `d:\CallSync\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt`
3. Run Alembic migrations from repository root:
   `d:\CallSync\.venv\Scripts\alembic.exe upgrade head`
4. Run the test suite:
   `d:\CallSync\.venv\Scripts\pytest.exe -v`

## API Modules (`/api/v1`)

- `/auth/*` — Custom FastAPI authentication (`Argon2id`, short-lived JWTs, DB-backed revocable refresh tokens, org switching)
- `/audit-events` — Append-only tenant-scoped audit log queries
- `/organizations/*` — Organization profile/terminology, hierarchy (`OrgUnit`), custom RBAC roles, memberships, Brevo invitations, bulk CSV employee onboarding
- `/crm/*` — Universal CRM (`Account`, `Contact`, `Lead`, `Opportunity`, `Pipeline`, `CustomFieldDefinition`, `Activity`, `Task`, duplicate merge, timeline, search)
- `/recordings/*` — Resumable chunked upload, private Supabase Storage signed URLs, 14-state lifecycle, retention policies, deletion requests, async job runs & replay
- `/events/stream` — Tenant-scoped Server-Sent Events (`org:{organization_id}:events`)
- `/recordings/{id}/intelligence`, `/corrections`, `/review`, `/suggested-tasks/{index}/accept`, `/ai/usage` — Gemini AI results, provenance-preserving human review, task acceptance, usage ledger
- `/analytics/dashboard`, `/analytics/members` — P0 scoped analytics with explicit coverage & incomplete/unavailable data states
