# CallSync Step 3 Testing & Live Verification Guide

## 1. Automated Offline Regression Suite (`pytest` — SQLite + Mocked External Adapters)

Run all 38 tests covering Step 1, Step 2, Step 3, tenant isolation, and remediation checks:

```powershell
d:\CallSync\.venv\Scripts\pytest.exe -v
```

Includes:
- Unit & API integration tests using SQLite migrated via Alembic (`0001` -> `0002` -> `0003` -> `0004`), Celery eager mode, `InMemoryStorageAdapter` / `httpx.MockTransport`, `FakeEmailAdapter`, `InMemoryEventBus` / fake async pubsub stream, and `MockAIProvider` / mocked `google-genai` client.

## 2. Real Local PostgreSQL 18 Verification

Migrations `0001`–`0004`, `pg_trgm 1.6`, 4 GIN indexes, 43 composite FKs, 20 `JSON -> JSONB` conversions, cross-tenant FK `IntegrityError`, data preservation across `0003 -> 0004 -> 0003`, and `downgrade base -> upgrade head` were verified against a local PostgreSQL 18.0 cluster.

## 3. Unverified Live External Integrations (Requires Credentials & Services)

The following remain **UNVERIFIED** without live infrastructure and credentials:

1. **Live Redis + Standalone Celery Worker + Beat (`CALLSYNC_REDIS_URL`):** Run `celery -A apps.worker.src.celery_app:celery_app worker -B -Q ai_processing,retention_deletion --loglevel=info` against live Redis and verify `check_worker_health(..., check_redis=True)` plus `/api/v1/events/stream` keepalive and crash recovery.
2. **Live Hosted Supabase PostgreSQL:** Verify non-superuser extension creation permissions (`pg_trgm` in `extensions` schema vs `public`) with `alembic upgrade head`.
3. **Live Private Supabase Storage:** Configure `CALLSYNC_SUPABASE_URL` and `CALLSYNC_SUPABASE_SERVICE_ROLE_KEY`; verify streaming `upload_file` and short-lived `/playback-url` access.
4. **Live Google Gemini API (`CALLSYNC_GEMINI_API_KEY`):** Benchmark `gemini-3.5-transcribe` + `gemini-3.8-flash` on real pilot recordings (Indian English/regional speech, diarization accuracy, Files API >18 MB uploads, structured schema compliance, and cost).
5. **Live Brevo Transactional Email Delivery.**
