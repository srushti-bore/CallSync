# CallSync Background Worker (`apps/worker/`)

Redis + Celery worker service executing asynchronous recording validation, Gemini AI transcription/analysis, and retention deletion jobs.

## Queues

- `ai_processing`: Recording validation + Gemini audio transcription & call intelligence (`callsync.process_recording_pipeline`)
- `retention_deletion`: Recording object & derived AI artifact deletion (`callsync.execute_recording_deletion`)

## Local Run (Render Background Worker Equivalent)

1. Configure `.env` from `apps/worker/.env.example` (with a reachable Redis broker and PostgreSQL database).
2. Start worker:
   `d:\CallSync\.venv\Scripts\celery.exe -A apps.worker.src.celery_app:celery_app worker -Q ai_processing,retention_deletion --loglevel=info`
