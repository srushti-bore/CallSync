# CallSync — Step 1B Product Owner Readiness Audit

**Audit Date:** 2026-12-11  
**Audit Scope:** Independent Product Owner readiness verification of CallSync **Step 1B** prior to authorizing **Step 4 (`apps/web/` Management Web Admin Dashboard)**  
**Mode:** Strictly Read-Only Inspection & Offline Verification (zero application code, migrations, configuration, existing documentation, Supabase database state, or Git history modified; zero secrets read or exposed)  
**Baseline Documents Inspected:** [AGENTS.md](file:///d:/CallSync/AGENTS.md), [README.md](file:///d:/CallSync/README.md), [CallSync_TDD_v0.1.md](file:///d:/CallSync/docs/architecture/CallSync_TDD_v0.1.md), [CallSync_SRS_Consolidated_Final.md](file:///d:/CallSync/docs/CallSync_SRS_Consolidated_Final.md), [CallSync_PRD.md](file:///d:/CallSync/docs/CallSync_PRD.md), [CallSync_PROJECT_PROGRESS.md](file:///d:/CallSync/docs/reports/CallSync_PROJECT_PROGRESS.md), and [CallSync_STEP1B_IMPLEMENTATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md)

---

## 1. Executive Summary

Step 1B delivers substantial, well-structured backend progress across CRM completeness, `AUTH-016` password reset/change flows, sliding-window auth rate limiting, recording legal hold & response enrichment, `REC-003` match candidates & manual CRM re-linking, `ADM-001` platform support access grants, Alembic revision `0005_step1b_web_blocking_p0`, and a deterministic OpenAPI `3.1.0` contract (`78` paths, `87` schemas). All `45` existing automated backend tests (`.\.venv\Scripts\pytest.exe -v`) and a full SQLite `0001`–`0005` Alembic upgrade/downgrade/re-upgrade roundtrip passed during this audit, and `apps/web/`, `apps/android/`, `packages/`, `infrastructure/`, and `.github/` remain untouched (`.gitkeep` only).

However, code-level inspection uncovered **two P1 defects** that were not exercised by the Step 1B test suite—most critically, an **unhandled `AttributeError` (`500` crash) on `GET /api/v1/crm/activities`** when invoked by a `Manager` (`hierarchy` scope) or `Supervisor` (`team` scope) assigned to an `OrgUnit` (because `CRMService._apply_scope` queries `Activity.org_unit_id`, which does not exist on the `Activity` ORM model), and a **missing `pending` state-transition guard** in `RecordingService.review_match_candidate` allowing already-`rejected` or already-`selected` candidates to be re-decided and overwrite recording CRM links.

**Explicit Final Verdict:** **`FAIL — Blocking defects require remediation`** *(targeted remediation of the two P1 defects and their missing regression tests is required before Product Owner sign-off and Step 4 authorization).*

---

## 2. Requirement-by-Requirement Verification Matrix

| # | Audit Item / Requirement | Verdict | Concise Finding |
|---|---|---|---|
| 1 | **CRM single-record `GET`/`PATCH`/`archive`/`unarchive` (`CRM-001`–`CRM-004`)** | **`PASS`** | Implemented for Accounts, Contacts, Leads, and Opportunities with `include_archived`, self-duplicate exclusion, `409` on archived edit or merged-source unarchive, RBAC (`crm:read`/`crm:write`/`crm:delete`), and audit events. |
| 2 | **CRM activities endpoint (`CRM-007`)** | **`FAIL` (`P1`)** | `GET /api/v1/crm/activities` works for `organization` and `assigned`/`self` scopes, but **crashes with `AttributeError`** for `team`/`hierarchy` scoped users (`Supervisor`/`Manager`) in an `OrgUnit` because `Activity` lacks `org_unit_id`. |
| 3 | **`AUTH-016` password reset & change-password** | **`PASS` *(with `P2` notes)*** | Uniform `202` anti-enumeration, SHA-256 `PasswordResetToken` storage, atomic single-use claim, expiry enforcement, Argon2id update, `auth_epoch` + `RefreshToken` revocation, email dispatch, and audit events verified. `/change-password` and `/refresh` lack rate limits. |
| 4 | **`SlidingWindowRateLimiter`** | **`PASS` *(with `P2` notes)*** | Thread-safe sliding-window limiter enforces `429 RATE_LIMIT_EXCEEDED` on `/login`, `/password-reset/request`, and `/password-reset/confirm`. In-process only, no proxy `X-Forwarded-For` handling, and `_events` keys are not evicted. |
| 5 | **Recording legal hold & enriched `RecordingResponse` (`REC-004`, `GOV-002`)** | **`PASS` *(with `P2` note)*** | `PUT /recordings/{id}/legal-hold` (`recordings:delete`), audit event, deletion hold (`status="held"`) in both request and worker execution, and all 10 enriched fields on `RecordingResponse` verified. |
| 6 | **`REC-003` match candidates & manual CRM re-link** | **`FAIL` (`P1`)** | Candidate creation, confidence sorting, manual re-link (`PATCH /recordings/{id}/crm-link`), and tenant/scope/non-archived target validation work; however, `review_match_candidate` **lacks a `status == "pending"` guard** (`P1`), and `PATCH /crm-link` overwrites all 4 CRM link columns (`P2` client contract note). |
| 7 | **`ADM-001` platform support access grants (`AUTH-010`, `AUTH-011`)** | **`PASS` *(with `P2` notes)*** | Separation of powers enforced (`is_super_admin` request/my-requests vs. `org:update` list/approve/reject/revoke, self-approval blocked, time-bounded `expires_at`, audit events). Grant-consumption enforcement on tenant endpoints is not wired yet (`P2` follow-on note). |
| 8 | **Alembic migration `0005` & DB compatibility** | **`PASS`** | `0005_step1b_web_blocking_p0.py` cleanly upgrades/downgrades/re-upgrades on SQLite (`upgrade head -> downgrade base -> upgrade head` passed); `env.py` imports `platform_operations` models. Live Supabase Dev DB was not touched in this read-only audit. |
| 9 | **OpenAPI `3.1.0` contract (`78` paths, `87` schemas)** | **`PASS` *(with `P2` note)*** | Verified directly: `openapi=3.1.0`, `78` paths, `87` schemas, `HTTPBearer` + `ErrorEnvelope` present, byte-for-byte path/component match with live `create_app().openapi()`, and `0` leaked secrets. `409`/`429` responses not auto-annotated in `custom_openapi`. |
| 10 | **Tenant isolation, RBAC, authorization & audit coverage** | **`CONDITIONAL` (`P1`/`P2` gaps)** | All `45` tests (including `test_step1b_isolation.py`) pass, but `team`/`hierarchy` manager activity listing, re-reviewing non-pending candidates, `/login` + `/password-reset/confirm` `429`, and self-approval/expiry edge cases lack tests. |

---

## 3. Source-Code Evidence

### 3.1 CRM Completeness & Activities (`CRM-001`–`CRM-004`, `CRM-007`)
- **Routes:** [crm.py](file:///d:/CallSync/apps/api/src/routes/crm.py#L265-L706) exposes single-record `GET`, `PATCH`, `POST .../archive`, `POST .../unarchive`, and `include_archived` list parameters for Accounts (`L265–L344`), Contacts (`L370–L449`), Leads (`L476–L555`), and Opportunities (`L583–L662`), plus `GET /api/v1/crm/activities` (`L683–L705`).
- **Schemas:** [crm.py](file:///d:/CallSync/apps/api/src/schemas/crm.py#L78-L231) defines `AccountUpdateRequest`, `ContactUpdateRequest`, `LeadUpdateRequest`, `OpportunityUpdateRequest` (intentionally excluding `pipeline_id`, `stage_id`, `status`, and `lost_reason` so stage transitions stay on `POST /opportunities/{id}/stage`), and adds `archived_at` to all four entity response models.
- **Service:** [service.py](file:///d:/CallSync/backend/modules/crm/application/service.py#L492-L1372) implements `_apply_patch_common_fields` (`L492–L543`), `get_record` (`L545–L561`), `archive_record` (`L563–L587`), `unarchive_record` (`L589–L621`), `update_account` (`L699–L758`), `update_contact` (`L839–L898`), `update_lead` (`L977–L1037`), `update_opportunity` (`L1156–L1221`), and `list_activities` (`L1340–L1371`).
- **Confirmed Defect Evidence:** [service.py](file:///d:/CallSync/backend/modules/crm/application/service.py#L79-L93) evaluates `model.org_unit_id.in_(visible_units)` inside `_apply_scope`, while [models.py](file:///d:/CallSync/backend/modules/crm/domain/models.py#L303-L322) defines `Activity` without an `org_unit_id` column (confirmed `hasattr(Activity, "org_unit_id") == False`).

### 3.2 Password Reset, Change Password & Rate Limiting (`AUTH-016`)
- **Routes & Schemas:** [auth.py](file:///d:/CallSync/apps/api/src/routes/auth.py#L71-L280) and [auth.py](file:///d:/CallSync/apps/api/src/schemas/auth.py#L81-L102) implement `/auth/password-reset/request` (`202`, uniform anti-enumeration body), `/auth/password-reset/confirm`, `/auth/change-password`, and rate-limit dependencies on `/login`, `/password-reset/request`, and `/password-reset/confirm`.
- **Models & Service:** [models.py](file:///d:/CallSync/backend/modules/identity_access/domain/models.py#L145-L161) defines `PasswordResetToken` (`token_hash` unique, `expires_at`, `used_at`, `requested_ip`); [service.py](file:///d:/CallSync/backend/modules/identity_access/application/service.py#L320-L535) implements `request_password_reset` (`L351–L445`), `confirm_password_reset` (`L447–L499`, atomic `used_at IS NULL` claim + Argon2id hash + `revoke_all_user_sessions`), and `change_password` (`L501–L534`).
- **Rate Limiter:** [rate_limit.py](file:///d:/CallSync/backend/platform/security/rate_limit.py#L1-L33), [dependencies.py](file:///d:/CallSync/apps/api/src/dependencies.py#L82-L105), [main.py](file:///d:/CallSync/apps/api/src/main.py#L51-L54), and [settings.py](file:///d:/CallSync/backend/platform/config/settings.py#L52-L54) configure and enforce `SlidingWindowRateLimiter` raising `RateLimitError` (`429 RATE_LIMIT_EXCEEDED` in [exceptions.py](file:///d:/CallSync/backend/platform/errors/exceptions.py#L54-L56)).

### 3.3 Recording Legal Hold, Enriched Response, Match Candidates & CRM Re-Link (`REC-003`, `REC-004`, `GOV-002`)
- **Routes & Schemas:** [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py#L42-L72) maps all 10 enriched fields in `_to_rec_response`; [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py#L372-L465) and [recording.py](file:///d:/CallSync/apps/api/src/schemas/recording.py#L42-L210) expose `PUT /{recording_id}/legal-hold`, `GET/POST /{recording_id}/match-candidates`, `POST /{recording_id}/match-candidates/{candidate_id}/review`, and `PATCH /{recording_id}/crm-link`.
- **Models & Service:** [models.py](file:///d:/CallSync/backend/modules/recording/domain/models.py#L104-L266) adds `Recording.match_status` and `RecordingMatchCandidate`; [service.py](file:///d:/CallSync/backend/modules/recording/application/service.py#L451-L455) initializes `match_status`; `request_deletion` (`L1050–L1069`) and `execute_deletion` (`L1117–L1120`) enforce `legal_hold`; `set_legal_hold` (`L1189–L1219`), `_validate_crm_target` (`L1221–L1244`), `create_match_candidate` (`L1246–L1290`), `list_match_candidates` (`L1292–L1310`), `review_match_candidate` (`L1312–L1396`), and `relink_crm` (`L1398–L1455`) implement the lifecycle.
- **Confirmed Defect Evidence:** `review_match_candidate` ([service.py](file:///d:/CallSync/backend/modules/recording/application/service.py#L1324-L1336)) checks tenant & `cand.recording_id == rec.id` but does not reject `cand.status != "pending"`.

### 3.4 Platform Support Access Grants (`ADM-001`, `AUTH-010`, `AUTH-011`)
- **Models & Service:** [models.py](file:///d:/CallSync/backend/modules/platform_operations/domain/models.py#L23-L54) defines `SupportAccessGrant`; [service.py](file:///d:/CallSync/backend/modules/platform_operations/application/service.py#L34-L245) enforces `requester.is_super_admin` on `request_support_grant` / `list_requester_grants`, enforces `actor.organization_id` scoping + `grant.requested_by_user_id != actor.user_id` self-approval guard on `approve_grant`, and records `support_grant.{requested,approved,rejected,revoked}` audit events.
- **Routes & Permissions:** [platform_ops.py](file:///d:/CallSync/apps/api/src/routes/platform_ops.py#L46-L138) gates tenant-side operations with `require_perm("org:update")`, which [permissions.py](file:///d:/CallSync/backend/platform/authorization/permissions.py#L36-L46) grants to `Organization Owner` and excludes from `Organization Admin` and lower default roles.
- **Codebase Check:** Searching all `.py` files under `apps/` and `backend/` confirms `SupportAccessGrant` is referenced only in `backend/modules/platform_operations/` and `0005_step1b_web_blocking_p0.py` (not yet consumed in `AuthService.resolve_actor_context`).

---

## 4. Test Execution Results

All checks below were executed directly during this audit on `2026-12-11` without modifying any repository files:

| Check | Exact Command | Observed Result |
|---|---|---|
| **Full Backend Regression & Isolation Suite** | `.\.venv\Scripts\pytest.exe -v` | **`45 passed in 61.56s`** (`0 failed`, `0 skipped`; includes all 4 tests in [test_step1b_crm_auth_recording_ops.py](file:///d:/CallSync/apps/api/tests/test_step1b_crm_auth_recording_ops.py) and both tests in [test_step1b_isolation.py](file:///d:/CallSync/tests/tenant-isolation/test_step1b_isolation.py)). |
| **Alembic SQLite Migration Roundtrip (`0001`–`0005`)** | Temporary SQLite DB: `alembic.command.upgrade('head')` → `downgrade('base')` → `upgrade('head')` | **`PASS` (Exit `0`)** — `upgrade head OK`, `downgrade base OK`, `re-upgrade head OK`. |
| **OpenAPI `3.1.0` Contract Parity & Secret Scan** | `build_openapi_document()` comparison against [openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) + regex secret scan | **`PASS` (Exit `0`)** — `openapi: 3.1.0`, `paths: 78`, `schemas: 87`, `matches_live: True`, `security_schemes: ['HTTPBearer']`, `secret_hits: 0`. |
| **`Activity` ORM Column Verification** | `hasattr(Activity, 'org_unit_id')` | **`Activity has org_unit_id: False`** (confirmed `P1` defect root cause). |

### Missing Tests & Unverified External Integrations
- **Missing Automated Tests:**
  - `GET /api/v1/crm/activities` under `team` (`Supervisor`) or `hierarchy` (`Manager`) scope for an actor belonging to an `OrgUnit`.
  - `POST /api/v1/recordings/{id}/match-candidates/{id}/review` attempting to re-select or re-reject a non-`pending` candidate (`409 Conflict` expected).
  - Rate-limiting `429` coverage specifically on `POST /api/v1/auth/login` and `POST /api/v1/auth/password-reset/confirm` (only `/password-reset/request` is tested).
  - `SupportAccessGrant` self-approval rejection (`grant.requested_by_user_id == actor.user_id` when Super Admin also holds Org Owner membership) and `approved -> expired` transition in `list_org_grants`.
  - Empty placeholder test directories remain: `backend/modules/identity_access/tests/`, `tests/{contract,e2e,fixtures,integration,performance,security}/`.
- **Unverified External Integrations (Mocked/Offline Only in `pytest`):**
  - Live **Google Gemini API** (`CALLSYNC_GEMINI_API_KEY` unconfigured locally; mocked via `MockAIProvider`).
  - Live **Supabase Storage** private bucket ACLs / signed URLs (mocked via `InMemoryStorageAdapter` / `httpx.MockTransport`).
  - Live **Brevo** transactional email delivery for password-reset & invitation links (mocked via `FakeEmailAdapter`).
  - Live **Supabase Development PostgreSQL** inspection/re-migration (intentionally not modified or queried in this read-only audit; [CallSync_STEP1B_IMPLEMENTATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md) reports `0005_step1b_web_blocking_p0` applied with `42` public tables).

---

## 5. Security and Multi-Tenant Isolation Findings

- **Cross-Tenant & Same-Tenant Isolation:** Verified in code and passing tests (`test_step1b_isolation.py`) for single-record CRM `GET`/`PATCH`/`archive`/`unarchive`, `GET /crm/activities`, recording `legal-hold`, `match-candidates`, `crm-link` (cross-tenant target IDs blocked with `404`; unauthorized employee scope blocked with `403`), and `support-access-grants`.
- **Password Reset Security:** Anti-enumeration `202` response, SHA-256 token hashing at rest, atomic `used_at IS NULL` claim, strict expiration check, `auth_epoch` + `RefreshToken` family revocation on reset/change, and Argon2id hashing are solidly implemented.
- **Residual Security Risks (`P2`):**
  1. `SlidingWindowRateLimiter` uses per-process memory and `request.client.host` without trusted proxy `X-Forwarded-For` extraction; behind Render's load balancer, rate limits will not synchronize across workers and may bucket all users under the proxy IP unless Redis + trusted proxy headers are wired before multi-worker staging/prod.
  2. `POST /api/v1/auth/change-password` lacks `enforce_auth_rate_limit`, allowing unlimited `current_password` guesses with a stolen active JWT.
  3. `SupportAccessGrant` creates and governs grants cleanly, but no tenant endpoint honors an active grant yet (intentional non-bypass for now, must be explicitly designed and audited before operational support tooling is added).

---

## 6. Migration and OpenAPI Verification

- **Alembic `0005_step1b_web_blocking_p0`:** [0005_step1b_web_blocking_p0.py](file:///d:/CallSync/backend/migrations/versions/0005_step1b_web_blocking_p0.py) (`down_revision = "0004_step3_remediation"`) creates `password_reset_tokens`, adds `recordings.match_status` (`server_default="unlinked"`), creates `recording_match_candidates` (with composite FK `(organization_id, recording_id) -> recordings(organization_id, id)` and indexes), and creates `support_access_grants` (with FKs to `organizations` and `users` and indexes). Full SQLite roundtrip (`0001`–`0005` -> `base` -> `0005`) passed.
- **OpenAPI `3.1.0` Contract:** [openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) generated by [export_openapi.py](file:///d:/CallSync/tools/codegen/export_openapi.py) matches `create_app().openapi()` identically (`78` paths, `87` schemas, `HTTPBearer`, `ErrorEnvelope`, `0` secret matches).

---

## 7. Git Working-Tree Status & Boundary Verification

- **Branch:** `main`
- **Latest Commit:** `c3bfbed` (`2026-12-11 13:17:56 +0530` — `Implement CallSync backend foundation through Step 1B with tests and OpenAPI contract`)
- **Uncommitted Changes:** `M AGENTS.md` (`+2` lines adding rule `4` under `0. Execution Protocol` for `"hi"`).
- **Deferred Directories Confirmed Untouched (`.gitkeep` only):** `apps/web/`, `apps/android/`, `packages/`, `infrastructure/`, `.github/`.

---

## 8. Defects and Remediation Recommendations

| ID | Severity | Component / File | Finding | Remediation Recommendation |
|---|---|---|---|---|
| **D-01** | **P1 (Blocking)** | [crm/application/service.py](file:///d:/CallSync/backend/modules/crm/application/service.py#L79-L93), [L1368](file:///d:/CallSync/backend/modules/crm/application/service.py#L1368) | **`GET /api/v1/crm/activities` crashes (`500 AttributeError`) for `team` / `hierarchy` scoped users in an `OrgUnit`:** `_apply_scope(..., Activity)` filters by `Activity.org_unit_id`, which does not exist on `Activity`. | Either add a dedicated `Activity` scope filter in `list_activities` (e.g., matching `owner_membership_id` against memberships belonging to `visible_units`, or adding nullable `org_unit_id` on `crm_activities` via a small migration) and add a `Manager`/`Supervisor` regression test in `test_step1b_isolation.py`. |
| **D-02** | **P1 (Blocking)** | [recording/application/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py#L1324-L1355) | **Missing state guard in `review_match_candidate`:** Allows already-`rejected` or already-`selected` match candidates to be re-reviewed and overwrite CRM links instead of returning `409 Conflict`. | Add `if cand.status != "pending": raise ConflictError(f"Match candidate is already '{cand.status}'.")` before modifying candidate/recording state, and add a negative test. |
| **D-03** | **P2 (Minor)** | [routes/auth.py](file:///d:/CallSync/apps/api/src/routes/auth.py#L259-L280), [rate_limit.py](file:///d:/CallSync/backend/platform/security/rate_limit.py#L19-L33) | **Rate limiter gaps:** `/change-password` lacks `enforce_auth_rate_limit`; in-process dict never evicts expired keys; `request.client.host` ignores trusted reverse-proxy `X-Forwarded-For`; multi-worker Render scaling will need Redis backing. | Add `enforce_auth_rate_limit("change_password")` on `/change-password`, prune empty buckets in `SlidingWindowRateLimiter`, and schedule Redis-backed + proxy-aware rate limiting in pre-staging hardening. |
| **D-04** | **P2 (Minor)** | [recording/application/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py#L1421-L1426) | **Full-replacement semantics on `PATCH /recordings/{id}/crm-link`:** Omitted link fields reset to `None` rather than remaining unchanged. | Document clearly in API/Step 4 client integration notes (or switch to `exclude_unset` partial semantics if Step 4 needs single-field patching). |
| **D-05** | **P2 (Minor)** | [crm/application/service.py](file:///d:/CallSync/backend/modules/crm/application/service.py#L1356-L1359) | `list_activities` with `entity_type` + `entity_id` passes `include_archived=False`, returning `404` when querying activities of an archived entity. | Consider `include_archived=True` when `entity_type` + `entity_id` are supplied to `list_activities` so historical CRM activities remain viewable. |
| **D-06** | **P2 (Minor)** | [platform_operations/application/service.py](file:///d:/CallSync/backend/modules/platform_operations/application/service.py#L51-L53), [L117-L136](file:///d:/CallSync/backend/modules/platform_operations/application/service.py#L117-L136) | `request_support_grant` does not check `org.status == "active"`, and `list_requester_grants` does not normalize expired `"approved"` grants to `"expired"` on read (unlike `list_org_grants`). Also no test covers the self-approval block or expiry transition. | Validate `org.status == "active"`, apply the same expiry normalization helper in `list_requester_grants`, and add unit/API tests for self-approval and expiry. |
| **D-07** | **P2 (Minor)** | [identity_access/application/service.py](file:///d:/CallSync/backend/modules/identity_access/application/service.py#L398-L445) | A user with zero active org memberships who triggers `request_password_reset` / `confirm_password_reset` emits no `AuditEvent` (because `AuditEvent.organization_id` is non-nullable). | Acceptable for P0 tenant-scoped `audit_events`; log structured security event in application logs for orgless accounts if needed. |
| **D-08** | **P2 (Minor)** | [apps/api/src/main.py](file:///d:/CallSync/apps/api/src/main.py#L145-L169) | `custom_openapi` omits `409` / `429` error responses and `401` on token-body auth endpoints (`/login`, `/refresh`, `/password-reset/confirm`). | Document standard `409`/`429` responses in `custom_openapi` if Step 4 TypeScript codegen relies on OpenAPI error status maps. |
| **D-09** | **P2 (Doc)** | [CallSync_SRS_Consolidated_Final.md](file:///d:/CallSync/docs/CallSync_SRS_Consolidated_Final.md#L448) vs. [CallSync_PRD.md](file:///d:/CallSync/docs/CallSync_PRD.md#L134) | SRS `REC-003` refers to recording metadata capture while PRD `REC-003` refers to recording health & uncertainty-aware matching; Step 1B report cites PRD `REC-003`. | Minor traceability wording note only; clarify PRD vs. SRS ID mapping in future progress reports. |

---

## 9. Explicit Final Verdict

### **`FAIL — Blocking defects require remediation`**

Step 1B is **not eligible for Product Owner sign-off or Step 4 authorization yet** strictly due to **D-01** (`GET /api/v1/crm/activities` `500 AttributeError` for `Manager`/`Supervisor` roles assigned to an `OrgUnit`) and **D-02** (missing `pending` guard in `review_match_candidate`). Once D-01 and D-02 are remediated with regression tests (plus any optional P2 cleanups the Product Owner approves) and `pytest` passes cleanly, Step 1B will be ready for immediate re-audit and `PASS` sign-off.
