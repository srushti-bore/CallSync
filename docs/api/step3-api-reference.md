# CallSync Step 3 API Reference (`/api/v1`)

All endpoints require a valid Bearer JWT issued by CallSync custom authentication, validated active organization membership (`X-Organization-Id` when multi-org), explicit RBAC permission checks, and strict intra-tenant role-scope enforcement (`self`, `assigned`, `team`, `hierarchy`, `organization`). Cross-tenant access attempts fail closed with `403`/`404`.

## Recording Upload, Lifecycle, Storage & Retention

| Method | Path | Permission | Purpose |
|---|---|---|---|
| `POST` | `/api/v1/recordings/upload-sessions` | `recordings:upload` | Initiate a resumable upload session and register recording metadata (idempotent on `client_upload_id`; validates `chunk_size_bytes <= CALLSYNC_MAX_CHUNK_SIZE_BYTES`; rejects duplicate SHA-256 within org). |
| `PUT` | `/api/v1/recordings/upload-sessions/{session_id}/chunks/{chunk_index}` | `recordings:upload` | Stream-validated chunk upload rejecting payloads exceeding session/max chunk limits before buffering; verifies `X-Chunk-SHA256`. |
| `POST` | `/api/v1/recordings/upload-sessions/{session_id}/complete` | `recordings:upload` | Atomically lock session completion (`status_version`), stream chunks via temporary disk file into private Supabase Storage (`x-upsert: false`), enqueue outbox `AsyncJobRun`, and emit scoped SSE event idempotently across concurrent retries. |
| `GET` | `/api/v1/recordings` | `recordings:read` | List recordings within the caller's authorized scope (`self`, `assigned`, `team`, `hierarchy`, `organization`). |
| `GET` | `/api/v1/recordings/{recording_id}` | `recordings:read` | Retrieve scoped recording metadata and lifecycle state. |
| `GET` | `/api/v1/recordings/{recording_id}/playback-url` | `recordings:read` | Issue a short-lived signed download URL from private Supabase Storage; never returns public URLs or service-role keys. |
| `POST` | `/api/v1/recordings/{recording_id}/delete` | `recordings:delete` | Request recording + derived AI erasure (`legal_hold=True` transitions request to `held` without deleting data). |
| `PUT` | `/api/v1/recordings/retention-policy` | `org:update` | Configure organization `retention_days` and `auto_delete_enabled`. |

## Background Jobs & Realtime Events

| Method | Path | Permission | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/recordings/jobs` | `recordings:read` | List `AsyncJobRun` records strictly filtered by tenant and caller's authorized recording scope. |
| `GET` | `/api/v1/recordings/jobs/{job_run_id}` | `recordings:read` | Inspect single `AsyncJobRun` details enforcing both tenant isolation and recording visibility scope (`403` if out of scope). |
| `POST` | `/api/v1/recordings/jobs/{job_run_id}/replay` | `recordings:upload` | Replay a `failed` or `dead_lettered` AI processing job within caller's authorized scope (blocks deletion failures with `409`). |
| `GET` | `/api/v1/events/stream` | `recordings:read` | Server-Sent Events (SSE) stream on `org:{organization_id}:events` with server-side per-subscriber scope filtering, mid-stream suspension disconnect, and keepalive pings (`once=true` supported). |

## AI Intelligence, Human Review & Usage Ledger

| Method | Path | Permission | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/recordings/{recording_id}/intelligence` | `ai:read` | Return immutable AI transcript, structured insight, claim evidence spans, current `AIReviewRecord`, and appended `AICorrection` records separately. |
| `POST` | `/api/v1/recordings/{recording_id}/corrections` | `ai:review` | Append a human correction without overwriting original AI output. |
| `POST` | `/api/v1/recordings/{recording_id}/review` | `ai:review` | Record human review sign-off and transition recording to `reviewed_or_corrected`. |
| `POST` | `/api/v1/recordings/{recording_id}/suggested-tasks/{suggestion_index}/accept` | `ai:review` + `crm:write` | Explicitly convert an AI-suggested next step into a `crm_tasks` record (`source="ai_accepted"`). |
| `GET` | `/api/v1/ai/usage` | `analytics:read` | Query per-attempt (`attempt_number`), tenant- and role-scoped `AIUsageLedger` records (Supervisor sees only team/hierarchy recordings). |

## P0 Scoped Analytics

| Method | Path | Permission | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/analytics/dashboard` | `analytics:read` | Organization/hierarchy/team/self scoped CRM, task, recording, and AI coverage metrics distinguishing `zero`, `incomplete`, `unavailable`, and `measured` states. |
| `GET` | `/api/v1/analytics/members` | `analytics:read` | Paginated per-member recording and task metrics (`self`/`assigned` scopes denied with `403`). |
