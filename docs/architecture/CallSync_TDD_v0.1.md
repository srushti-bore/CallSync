# CallSync — Technical Design Document (TDD)

**Document ID:** CALLSYNC-TDD-001  
**Version:** 0.1 (P0 Implementation Baseline)  
**Date:** 9 December 2026  
**Aligned documents:**  
- [CallSync PRD v1.1](../CallSync_PRD.md)  
- [CallSync SRS v1.2 (Updated v1.3)](../CallSync_SRS_Consolidated_Final.md)  
- [CallSync Folder Structure v1.1](../CallSync_Folder_Structure.md)  
- [AGENTS.md](../../AGENTS.md)

---

## 1. Purpose and Scope

This Technical Design Document translates the CallSync PRD and SRS into concrete architecture, data, authentication, storage, async job, AI integration, API, client, and verification designs for **P0 (Initial pilot baseline)**.

It incorporates all Step 0 owner-approved technical and scope decisions:
- **Android (`DEC-001`):** Kotlin + Jetpack Compose (Confirmed).
- **Background jobs (`DEC-007`, `DEC-008`):** Redis + Celery on a Render background-worker service (Confirmed).
- **Authentication (`DEC-004`):** Custom FastAPI authentication using **Argon2id** password hashing, **short-lived JWT access tokens**, and **DB-backed revocable refresh tokens** (Confirmed; Supabase Auth explicitly excluded).
- **Realtime & Search (`DEC-010`, `DEC-011`):** Polling/SSE for processing status and PostgreSQL FTS/trigram search for P0 (Confirmed).
- **AI Provider & Adapter (`DEC-006`):** Google Gemini via the official `google-genai` Python SDK behind a **provider-independent backend adapter** (`AIProviderPort`), with candidate models (`gemini-3.5-transcribe`, `gemini-3.7-flash`, `gemini-3.5-flash-lite`) subject to pilot audio benchmark validation (`DEC-016`).
- **PRD vs. SRS P0 Scope Resolution:** All four previously discrepant items—bulk employee CSV import (`ADM-003`), CRM duplicate review & merge (`CRM-003`), configurable custom CRM fields (`CRM-002`), and resumable/chunked recording uploads (`REC-002`)—are **confirmed in P0**.

---

## 2. Confirmed P0 Technology Stack

| Layer | Technology | Hosting / Runtime | Status |
|---|---|---|---|
| Management Web | Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (`Motion`), Recharts | Vercel | Confirmed |
| Employee Android | Kotlin + Jetpack Compose, WorkManager, Android Keystore / EncryptedSharedPreferences | Android (P0 supported matrix TBD) | Confirmed |
| Backend API | Python + FastAPI (modular monolith) | Render Web Service | Confirmed |
| Authentication | Custom FastAPI Auth (`Argon2id`, short-lived JWT access tokens, DB-backed refresh tokens) | FastAPI | Confirmed |
| Primary Database | Supabase PostgreSQL + SQLAlchemy ORM + Alembic (`backend/migrations/`) | Supabase | Confirmed |
| Object Storage | Supabase Storage (private buckets only) | Supabase | Confirmed |
| Background Queue & Workers | Redis + Celery | Render Worker Service + Managed Redis | Confirmed |
| AI & Speech-to-Text | Google Gemini (`google-genai` SDK) + Gemini audio capabilities via `AIProviderPort` | Backend / Worker only | Confirmed (Model validation Open) |
| Transactional Email | Brevo (server-side adapter) | External SaaS | Confirmed |
| Realtime Status (P0) | Polling + Server-Sent Events (SSE) | FastAPI | Confirmed (P0) |
| Search (P0) | PostgreSQL Full-Text Search (FTS) + `pg_trgm` | Supabase PostgreSQL | Confirmed (P0) |
| Commercial Billing | Razorpay | Deferred post-MVP | Confirmed for commercial release (Non-MVP) |

---

## 3. System Architecture and Module Boundaries

CallSync is structured as a **modular monolith** in `backend/modules/` with thin HTTP transport in `apps/api/` and asynchronous Celery task consumers in `apps/worker/`.

### 3.1 Logical Architecture Flow

1. **Clients (`apps/web/`, `apps/android/`):** Communicate exclusively with FastAPI over HTTPS/TLS using `/api/v1/*` endpoints. Clients never connect directly to Supabase PostgreSQL or Redis and never hold Supabase service-role, Gemini, or Brevo keys.
2. **API Transport (`apps/api/`):** Handles request validation, correlation ID injection, rate limiting, JWT access-token verification, active organization context validation, RBAC enforcement, and standard error mapping.
3. **Domain Modules (`backend/modules/`):**
   - `identity-access`: Users, credentials, Argon2id hashing, JWT/refresh token lifecycle, invitations, session revocation.
   - `organization`: Organizations (tenants), business units/teams/reporting hierarchy, memberships, roles/permissions, bulk employee CSV import.
   - `crm`: Canonical entities (`Lead`, `Contact`, `Account`, `Opportunity`, `Pipeline`, `Stage`, `Activity`, `Task`, `Note`), custom field definitions/values, duplicate detection, reversible/lineage-preserving merge, PostgreSQL FTS search.
   - `recording`: Recording metadata, resumable/chunked upload sessions, checksum deduplication, private Supabase Storage signed access, 14-state lifecycle.
   - `ai-orchestration`: `AIProviderPort` interface, `GeminiAIAdapter` (`google-genai`), prompt/model versioning, evidence-span extraction, uncertainty gating, token/cost metering.
   - `review`: Human review/correction records stored separately from original AI outputs, accepted AI task suggestions.
   - `workflow-jobs`: Outbox/job tracking, Celery dispatch, idempotency keys, retry/dead-letter visibility.
   - `notifications`: Brevo email adapter for invites, password resets, and operational alerts.
   - `audit`: Append-only security and business audit log writer and scoped reader.
   - `analytics`: Tenant/role-scoped operational dashboards with explicit `measured`, `estimated`, `incomplete`, `stale`, `zero`, and `unavailable` states.
   - `platform-operations`: Restricted CallSync Super Admin support-grant workflow (reason-coded, approved, time-bounded, audited).
4. **Cross-Cutting Platform (`backend/platform/`):** Request/tenant/actor context, RBAC policy evaluator, SQLAlchemy session/transaction & tenant query guards, idempotency helpers, Supabase Storage client, structured logging.

---

## 4. Multi-Tenancy and Isolation Enforcement

Tenant isolation is enforced at **five independent layers** so no single bug can leak cross-tenant data:

1. **HTTP Context Layer:** Protected endpoints require a valid JWT access token plus explicit active `organization_id` (via `X-Organization-ID` header or token-scoped context) verified against active `organization_memberships`. Missing or inactive membership returns `403` / `404` without falling back to any default organization.
2. **Service / Authorization Layer:** Every use case takes an immutable `ActorContext(user_id, organization_id, membership_id, role_scope, permissions)` and evaluates record-level scope (`self`, `assigned`, `team`, `hierarchy`, `organization`).
3. **SQLAlchemy Data-Access Layer:** Tenant-owned models inherit a `TenantScopedMixin` (`organization_id UUID NOT NULL`). Base repository helpers automatically filter every `SELECT`, `UPDATE`, and `DELETE` by `organization_id == ctx.organization_id` and validate composite foreign keys `(organization_id, target_id)` so cross-tenant foreign-key linking is impossible at the database level.
4. **Supabase Storage Layer:** All recording objects reside in private buckets under deterministic tenant-prefixed object keys:
   `orgs/{organization_id}/recordings/{recording_id}/{upload_session_id}.{ext}`.
   Client uploads/downloads use short-lived FastAPI-issued presigned/authorized URLs bound to that exact object key after RBAC checks. Client-supplied storage paths are never trusted.
5. **Async Worker & Cache Layer:** Every Celery task payload must carry `organization_id`, `actor_id` (or system actor), and `correlation_id`. Workers re-validate tenant & entity state from PostgreSQL before reading storage or calling Gemini. Redis keys and SSE channels are strictly prefixed with `org:{organization_id}:`.

---

## 5. Custom FastAPI Authentication and Token Lifecycle (`DEC-004`)

- **Password Hashing:** `Argon2id` (via `argon2-cffi` / `pwdlib`) with memory/time/parallelism parameters tuned to Render backend CPU budget and verified at startup. Minimum password complexity and rate-limited login lockouts enforced server-side.
- **Access Tokens:** Short-lived JWTs (e.g., 15 minutes TTL) signed with asymmetric or rotated HS256/EdDSA secret stored server-side. Claims: `sub` (`user_id`), `jti`, `iat`, `exp`, `ver` (token version / auth epoch), and optional `org_id` hint (always re-validated against DB on sensitive/org-scoped actions).
- **Refresh Tokens:** Cryptographically random opaque 256-bit tokens; **only SHA-256 hashes** are stored in `refresh_tokens` (`id`, `user_id`, `token_hash`, `family_id`, `device_info`, `expires_at`, `revoked_at`, `replaced_by_id`).
- **Rotation & Reuse Detection:** Every `/api/v1/auth/refresh` call atomically revokes the presented refresh token and issues a successor in the same `family_id`. Presenting an already-revoked token triggers immediate revocation of the entire `family_id` and emits a security audit event.
- **Immediate Revocation Triggers:** Logout, password reset/change, user suspension/deactivation, membership deactivation, and privilege reduction increment `users.auth_epoch` (checked on access-token validation / cached with short TTL invalidated on change) and revoke active `refresh_tokens`.
- **Organization Switching:** `POST /api/v1/auth/switch-organization` validates target membership, logs an audit/context event, and clients purge organization-scoped caches before loading the new workspace.

---

## 6. Canonical P0 Data Model & Alembic Migrations (`backend/migrations/`)

- **Source of Truth:** Supabase PostgreSQL accessed via SQLAlchemy 2.x (`asyncpg` / `psycopg` driver choice finalized in `apps/api/` setup).
- **Migrations:** Centralized exclusively in `backend/migrations/` using Alembic. Every migration must be backward-safe, include explicit constraints and tenant-composite indexes (`(organization_id, ...)`), and be tested for upgrade/downgrade in CI prior to deployment.

### 6.1 P0 Core Tables Summary

| Domain | Tables | Key Invariants |
|---|---|---|
| Identity & Org | `users`, `refresh_tokens`, `organizations`, `org_units`, `roles`, `role_permissions`, `organization_memberships`, `invitations`, `employee_import_jobs`, `employee_import_rows` | Unique `(organization_id, user_id)` membership; hierarchical `org_units` adjacency/path; row-level import outcomes |
| CRM Core | `pipelines`, `pipeline_stages`, `custom_field_definitions`, `accounts`, `contacts`, `leads`, `opportunities`, `opportunity_stage_history`, `activities`, `tasks`, `notes`, `merge_lineage` | Tenant composite FKs; stage transition & lost-reason validation; non-destructive archiving (`archived_at`); JSONB + typed validation for P0 custom fields; reversible/lineage-tracked `merge_lineage` |
| Recordings | `recordings`, `recording_upload_sessions`, `recording_upload_chunks`, `recording_match_candidates` | Separate upload vs. processing vs. AI vs. review vs. retention states; SHA-256 checksum + client `idempotency_key` deduplication; weak matches stay `pending_review` |
| AI & Review | `ai_processing_runs`, `ai_transcripts`, `ai_insights`, `ai_claim_evidence`, `ai_corrections`, `ai_usage_ledger` | Original AI outputs immutable; `ai_corrections` stored separately with `prior_value`, `corrected_value`, `reviewer_id`, `created_at`; every factual claim carries `classification` (`explicit_fact`, `inference`, `recommendation`, `insufficient_evidence`), `confidence`, and `transcript_span` |
| Governance & Ops | `audit_events`, `async_job_runs`, `email_deliveries`, `retention_policies`, `deletion_requests`, `support_access_grants` | Append-only `audit_events` (DB trigger/permission protection against `UPDATE`/`DELETE`); `support_access_grants` require `reason`, `approved_by`, `expires_at` |

### 6.2 P0 Search Indexing (`DEC-011`)

- Use PostgreSQL `tsvector` generated columns + GIN indexes for CRM text search (`leads`, `contacts`, `accounts`, `opportunities`, `ai_transcripts`) paired with `pg_trgm` GIN indexes for partial phone/name/email matching—always scoped by `WHERE organization_id = :org_id`.

---

## 7. Recording Pipeline, Celery Workers & Gemini AI Adapter

### 7.1 Resumable / Chunked Recording Upload (`REC-001`–`REC-015`)

1. Employee selects one or more audio files in Android (`ACTION_OPEN_DOCUMENT` / file picker). Client validates extension, MIME type, non-zero size, and local readability.
2. Client calls `POST /api/v1/recordings/upload-sessions` with `client_upload_id`, `filename`, `mime_type`, `file_size_bytes`, `sha256_checksum`, `duration_ms` (if known), and optional `call_metadata`.
3. Server checks tenant duplicate rules (`client_upload_id` or `sha256_checksum` within org). If duplicate exists, returns existing recording reference without creating duplicate AI jobs.
4. For eligible files, server creates `recording_upload_sessions` (`chunk_size`, `total_chunks`, signed upload URLs or backend chunked upload endpoint) and returns `session_id`.
5. Android `WorkManager` uploads chunks with per-chunk checksum/ETag tracking, surviving offline/network drops and exposing progress + pause/retry UI.
6. `POST /api/v1/recordings/upload-sessions/{id}/complete` verifies uploaded object size/integrity in private Supabase Storage, transitions state to `validated`, records `async_job_runs`, and enqueues the Celery pipeline.

### 7.2 Redis + Celery Background Pipeline (`DEC-007`)

- **Queues:** Separate queues for `recordings_validation`, `ai_processing`, `imports_exports`, `notifications`, and `retention_deletion` so large CSV imports or deletions never starve call transcription.
- **Idempotency & Retries:** Tasks carry `job_run_id` and `idempotency_key`. Transient errors (Gemini 429/5xx, network timeouts) retry with bounded exponential backoff + jitter (e.g., max 5 attempts). Permanent failures (corrupt audio, unsupported codec, exceeded limit) transition cleanly to terminal `failed` with actionable `failure_code` and `failure_reason`—never silently dropped.
- **Status Delivery (`DEC-010`):** FastAPI exposes both `GET /api/v1/recordings/{id}/status` (for polling/Android WorkManager sync) and `GET /api/v1/events/stream` (SSE endpoint backed by Redis Pub/Sub scoped to `org:{organization_id}:events` for real-time web dashboard updates).

### 7.3 Provider-Independent AI Adapter (`AIProviderPort` & `GeminiAIAdapter`)

```python
class AIProviderPort(Protocol):
    def transcribe_audio(self, request: TranscriptionRequest) -> TranscriptionResult: ...
    def analyze_transcript(self, request: AnalysisRequest) -> CallIntelligenceResult: ...
```

- **Implementation:** `GeminiAIAdapter` uses the official **`google-genai`** Python SDK (`from google import genai`). Legacy `google-generativeai` and `gemini-1.5-*` / `gemini-2.0-*` models are prohibited.
- **Candidate Models (Pending Pilot Validation per `DEC-006`/`DEC-016`):**
  - Speech-to-text: `gemini-3.5-transcribe` (smart/verbatim transcription evaluation) or multimodal Gemini audio input.
  - Structured call intelligence & extraction: `gemini-3.7-flash` (or `gemini-3.5-flash-lite` for cost-sensitive runs), configured via environment/org-policy versioned settings (`prompt_version`, `model_id`).
- **Evidence & Uncertainty Contract:** Gemini responses MUST use structured JSON schemas enforcing:
  - `summary_claims[]` with `text`, `classification` (`explicit_fact` | `inference` | `recommendation`), `confidence` (`high` | `medium` | `low` | `insufficient`), and `evidence_spans[]` (`start_ms`, `end_ms`, `excerpt`).
  - `extracted_fields` where unverified/unsupported fields return `status: "insufficient_evidence"` and `value: null`.
  - `suggested_tasks[]` with `due_date: null` unless explicitly stated on the call; never auto-committed without user acceptance.
- **Cost & Usage Guardrails:** Every Gemini call logs token counts, audio duration, `model_id`, latency, and estimated cost to `ai_usage_ledger` per organization; retry guards prevent runaway duplicate billing.

---

## 8. API Contract Conventions (`contracts/api/v1/`)

- **Base Prefix:** `/api/v1`
- **Standard Error Envelope:**
  ```json
  {
    "error": {
      "code": "RESOURCE_NOT_FOUND",
      "message": "Human-readable actionable error message",
      "correlation_id": "req_...",
      "details": []
    }
  }
  ```
- **List Semantics:** Cursor or bounded offset pagination (`limit` capped, e.g., max 100), explicit `sort`, `filters`, and tenant-scoped total/metadata.
- **Idempotency:** Upload completion, CSV import commit, AI reprocessing triggers, and email dispatches require idempotency keys or deduplication tokens.

---

## 9. Client Applications (`apps/web/` & `apps/android/`)

- **Web (`apps/web/`):** Next.js App Router + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, Recharts (charts must render explicit `incomplete`, `unavailable`, `stale`, `estimated`, and `zero` badges), GSAP/Lenis/Motion (strictly honoring `prefers-reduced-motion`). Auth tokens stored via HTTP-only secure cookies or BFF route handlers so browser JS never touches refresh secrets or backend keys.
- **Android (`apps/android/`):** Kotlin + Jetpack Compose with clean `domain/`, `data/`, `core/`, `features/`, `platform/` boundaries. Uses Android Storage Access Framework (`OpenMultipleDocuments`) for explicit manual selection, `EncryptedSharedPreferences` / Android Keystore for tokens, and `WorkManager` (`NetworkType.CONNECTED`) for resumable chunked uploads. No hidden recording, no SIM-recording promise, no dialer replacement.

---

## 10. Deployment, Observability, Security & P0 Verification

- **Environments:** `development`, `staging`, `production` across **Vercel** (Next.js), **Render** (FastAPI web service + Celery worker service + Redis), and **Supabase** (PostgreSQL + private Storage buckets).
- **Observability:** JSON structured logs with `correlation_id`, `organization_id`, `actor_id`, and `job_run_id`. **Hard redaction rule:** never log passwords, JWTs, refresh tokens, API keys, raw audio bytes, or full transcripts.
- **P0 Verification Gates (SRS §21–22):**
  1. Automated **cross-tenant isolation suite** (`tests/tenant-isolation/`) across every API resource, SQLAlchemy query, Supabase Storage signed URL, PostgreSQL FTS search, SSE event, and Celery worker task.
  2. **Alembic migration verification** (`upgrade` + `downgrade` + constraint checks).
  3. **Custom auth & RBAC tests** (Argon2id, refresh rotation, reuse detection, immediate revocation on role/membership change).
  4. **Upload resilience tests** (chunked interruption, resume, duplicate checksum rejection, corrupt file terminal state).
  5. **Gemini AI evaluation harness** (`tests/fixtures/ai-evaluation/`) measuring transcription quality, evidence-span grounding, insufficient-evidence handling, and provider outage fallback before pilot entry.

---

**End of CallSync TDD v0.1**
