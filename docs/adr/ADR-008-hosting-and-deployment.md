# ADR-008: Hosting and Deployment Topology

- **Status:** Confirmed (Step 0 Decision)
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-008`

## Context
CallSync requires reliable managed hosting for Next.js web, FastAPI API, Redis + Celery workers, PostgreSQL, and private file storage without premature Kubernetes overhead.

## Decision
Deploy:
- **Vercel:** Next.js management web application (`apps/web/`).
- **Render:** Python + FastAPI web service (`apps/api/`) and separate Celery worker service (`apps/worker/`) backed by managed Redis.
- **Supabase:** Managed PostgreSQL database and private Supabase Storage buckets.

## Consequences
- Minimal operational overhead for P0 while preserving independent scaling of API and background workers.
- All environment secrets remain isolated per environment (`development`, `staging`, `production`) outside source control.
