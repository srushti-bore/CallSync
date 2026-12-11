# CallSync — Step 1B Implementation Report

**Date:** 2026-12-10  
**Scope:** Step 1B Web-Blocking Backend Requirements Implementation  
**Status:** PASS — CLOSED (Product Owner Signed Off `2026-12-11`; Step 4 Awaiting Approved Design References)

---

## 1. Executive Summary

Step 1B closed all reconciled P0 backend requirements blocking the Step 4 Next.js Web Admin Dashboard while preserving the locked modular-monolith architecture, custom FastAPI authentication, RBAC/scope rules, `WorkflowJobService` concurrency remediation, and strict tenant isolation:

1. **Universal CRM API Completeness (`CRM-001`–`CRM-004`, `CRM-007`):** Implemented single-record `GET`, `PATCH`, `POST .../archive`, `POST .../unarchive`, and `include_archived` list parameters for Accounts, Contacts, Leads, and Opportunities, plus `GET /api/v1/crm/activities` with filtering (`entity_type`, `entity_id`, `activity_type`, pagination). Merged source records remain blocked from direct unarchiving (`409 Conflict`).
2. **Password Reset & Account Security (`AUTH-016`):** Implemented `POST /api/v1/auth/password-reset/request` (`202` uniform anti-enumeration), `POST /api/v1/auth/password-reset/confirm`, and authenticated `POST /api/v1/auth/change-password`. Tokens are cryptographically generated, stored as SHA-256 hashes (`password_reset_tokens`), expiry-enforced, atomically single-use, revoke all prior sessions (`auth_epoch` increment + `refresh_tokens` revocation), emit audit events, dispatch via the existing `NotificationService` / `EmailPort` (Brevo adapter), and are protected by `SlidingWindowRateLimiter` (`429 RATE_LIMIT_EXCEEDED`).
3. **Recording Legal Hold & Response Enrichment (`REC-004`, `GOV-002`):** Enriched `RecordingResponse` with `org_unit_id`, `account_id`, `contact_id`, `lead_id`, `opportunity_id`, `source_type`, `match_status`, `legal_hold`, `retention_expires_at`, and `deleted_at`. Added `PUT /api/v1/recordings/{recording_id}/legal-hold` gated by `recordings:delete`, audited via `recording.legal_hold_changed`, and enforced against deletion (`DeletionRequest.status == "held"` while held).
4. **Recording Match Candidates & Manual CRM Re-Link (`REC-003`):** Added `recording_match_candidates` table and `recordings.match_status` (`unlinked` | `pending_review` | `matched` | `manually_linked`). Added `GET /recordings/{id}/match-candidates`, `POST /recordings/{id}/match-candidates`, `POST /recordings/{id}/match-candidates/{candidate_id}/review` (`select` | `reject`), and `PATCH /recordings/{id}/crm-link`. Ambiguous candidates stay `pending_review` without auto-linking CRM entities; linked targets are validated for tenant membership, non-archived status, and actor scope.
5. **Platform Operations Support Access Grants (`ADM-001`, `AUTH-010`, `AUTH-011`):** Added `backend/modules/platform_operations/` (`support_access_grants` table) separating Platform Super Admin requests (`POST /api/v1/support-access-grants/request`, `GET /api/v1/support-access-grants/my-requests` restricted via `user.is_super_admin`) from Organization Owner governance (`GET /api/v1/support-access-grants`, `POST .../{grant_id}/approve`, `.../reject`, `.../revoke` restricted via `org:update` with self-approval blocked and full audit logging).
6. **Alembic Migration `0005` & Live Supabase Dev DB Upgrade:** Created `backend/migrations/versions/0005_step1b_web_blocking_p0.py`, verified full SQLite `upgrade head -> downgrade base -> upgrade head`, and upgraded the live Supabase Development PostgreSQL database (`aws-1-ap-southeast-2.pooler.supabase.com:5432`) cleanly to `0005_step1b_web_blocking_p0` (`42` public tables verified).
7. **OpenAPI v1 Contract Export:** Added `ErrorDetail`/`ErrorBody`/`ErrorEnvelope` and `HTTPBearer` security definitions in `apps/api/src/main.py` (`custom_openapi`) and exported OpenAPI `3.1.0` specification (`78` paths, `87` schemas) to `contracts/api/v1/openapi.json` via `tools/codegen/export_openapi.py`.
8. **Scope Boundary Compliance:** `apps/web/` and `apps/android/` remain untouched (only `.gitkeep` present); `.env` secrets were never printed or altered; Redis/Celery/Gemini architecture and `WorkflowJobService` remediation remain intact.

---

## 2. Requirement Traceability Matrix

| Area | Requirement / ID | Implemented Artifacts & Endpoints | Verification |
|---|---|---|---|
| CRM Single-Record GET / PATCH / Archive / Unarchive | `CRM-001`–`CRM-004` (P0) | `GET/PATCH /crm/{accounts,contacts,leads,opportunities}/{id}`, `POST /crm/{accounts,contacts,leads,opportunities}/{id}/archive\|unarchive`, `include_archived` on list routes | Verified in `test_crm_single_get_patch_archive_unarchive_and_activities_list` & `test_step1b_isolation.py` |
| CRM Activities Listing | `CRM-007` (P0) | `GET /api/v1/crm/activities` (`entity_type`, `entity_id`, `activity_type`, `limit`, `offset`) | Verified in `test_crm_single_get_patch_archive_unarchive_and_activities_list` & `test_same_tenant_employee_scope_enforcement_on_step1b_endpoints` |
| Password Reset & Account Security | `AUTH-016` (P0) | `PasswordResetToken` model, `SlidingWindowRateLimiter`, `POST /auth/password-reset/request` (`202`), `POST /auth/password-reset/confirm`, `POST /auth/change-password`, rate limiting on `/login` & reset routes | Verified in `test_password_reset_security_session_revocation_and_rate_limiting` |
| Recording Legal Hold & Response Fields | `REC-004` / `GOV-002` (P0) | Enriched `RecordingResponse`, `PUT /api/v1/recordings/{recording_id}/legal-hold` (`recordings:delete`), deletion hold enforcement | Verified in `test_recording_legal_hold_match_candidates_and_crm_relink` & `test_step1b_isolation.py` |
| Recording Match Candidates & CRM Re-Link | `REC-003` (P0) | `RecordingMatchCandidate` model, `recordings.match_status`, `GET/POST /recordings/{id}/match-candidates`, `POST .../match-candidates/{candidate_id}/review`, `PATCH /recordings/{id}/crm-link` | Verified in `test_recording_legal_hold_match_candidates_and_crm_relink` & `test_step1b_isolation.py` |
| Platform Support Access Grants | `ADM-001`, `AUTH-010`, `AUTH-011` (P0) | `backend/modules/platform_operations/`, `SupportAccessGrant` model, `/api/v1/support-access-grants/*` endpoints | Verified in `test_platform_support_grants_separation_of_powers_and_openapi_contract` & `test_step1b_isolation.py` |
| OpenAPI Contract Export | P0 API Contract | `tools/codegen/export_openapi.py`, `contracts/api/v1/openapi.json` (`3.1.0`, `78` paths, `87` schemas), `contracts/api/v1/README.md` | Verified in `test_platform_support_grants_separation_of_powers_and_openapi_contract` & CLI validation |
| Centralized Migrations | `0005_step1b_web_blocking_p0` | `backend/migrations/versions/0005_step1b_web_blocking_p0.py`, `backend/migrations/env.py` | SQLite roundtrip passed; Supabase Dev DB upgraded to `0005_step1b_web_blocking_p0` |

---

## 3. Files Created and Modified

### Modified Files
- `backend/platform/config/settings.py` — Added `password_reset_token_ttl_minutes`, `auth_rate_limit_max_attempts`, `auth_rate_limit_window_seconds`.
- `backend/platform/security/__init__.py` — Exported `SlidingWindowRateLimiter`.
- `backend/modules/identity_access/domain/models.py` — Added `PasswordResetToken`.
- `backend/modules/identity_access/application/service.py` — Added optional `notification_service`/`email_port` injection, `request_password_reset`, `confirm_password_reset`, `change_password`.
- `backend/modules/crm/application/service.py` — Added `exclude_id` duplicate check, `_apply_patch_common_fields`, `get_record`, `archive_record`, `unarchive_record`, `update_account`, `update_contact`, `update_lead`, `update_opportunity`, `list_activities`, and `include_archived` list filters.
- `backend/modules/recording/domain/models.py` — Added `Recording.match_status` and `RecordingMatchCandidate`.
- `backend/modules/recording/application/service.py` — Set `match_status` on upload initiation; added `set_legal_hold`, `_validate_crm_target`, `create_match_candidate`, `list_match_candidates`, `review_match_candidate`, `relink_crm`.
- `backend/migrations/env.py` — Imported `backend.modules.platform_operations.domain.models`.
- `apps/api/src/dependencies.py` — Wired `NotificationService`/`EmailPort` into `get_auth_service`, added `get_rate_limiter`, `enforce_auth_rate_limit`, and `get_platform_operations_service`.
- `apps/api/src/main.py` — Initialized `app.state.rate_limiter`, registered `platform_ops_router`, and added `custom_openapi` schema generation with `ErrorEnvelope` and `HTTPBearer`.
- `apps/api/src/schemas/auth.py` — Added `PasswordResetRequest`, `PasswordResetAcceptedResponse`, `PasswordResetConfirmRequest`, `ChangePasswordRequest`, `StatusMessageResponse`.
- `apps/api/src/routes/auth.py` — Added rate limiting and `/password-reset/request`, `/password-reset/confirm`, `/change-password`.
- `apps/api/src/schemas/crm.py` — Added `archived_at` to entity responses and `AccountUpdateRequest`, `ContactUpdateRequest`, `LeadUpdateRequest`, `OpportunityUpdateRequest`.
- `apps/api/src/routes/crm.py` — Added single-record `GET`, `PATCH`, `archive`, `unarchive` endpoints for accounts/contacts/leads/opportunities, `include_archived` list params, and `GET /crm/activities`.
- `apps/api/src/schemas/recording.py` — Enriched `RecordingResponse`; added `LegalHoldRequest`, `MatchCandidateCreateRequest`, `MatchCandidateReviewRequest`, `MatchCandidateResponse`, `RecordingCrmLinkRequest`.
- `apps/api/src/routes/recordings.py` — Updated `_to_rec_response` and added legal-hold, match-candidate, and crm-link endpoints.

### Created Files
- `backend/platform/security/rate_limit.py` — Thread-safe `SlidingWindowRateLimiter`.
- `backend/modules/platform_operations/__init__.py`, `domain/__init__.py`, `domain/models.py`, `application/__init__.py`, `application/service.py` — `SupportAccessGrant` ORM and `PlatformOperationsService`.
- `apps/api/src/schemas/platform_ops.py` & `apps/api/src/routes/platform_ops.py` — Platform support access grant API contracts and routes.
- `backend/migrations/versions/0005_step1b_web_blocking_p0.py` — Alembic migration `0005` (`upgrade` and `downgrade`).
- `tools/codegen/export_openapi.py`, `contracts/api/v1/openapi.json`, `contracts/api/v1/README.md` — Deterministic OpenAPI `3.1.0` contract generator and exported artifact.
- `apps/api/tests/test_step1b_crm_auth_recording_ops.py` — Step 1B functional & security tests.
- `tests/tenant-isolation/test_step1b_isolation.py` — Step 1B cross-tenant & same-tenant scope isolation tests.
- `docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md` — This report.

---

## 4. Verification Results

| Check | Scope / Target | Result |
|---|---|---|
| Full backend regression suite (`.\.venv\Scripts\pytest.exe -v`) | All 45 tests across Step 1, Step 1B, Step 2, Step 3, Remediation concurrency, and tenant isolation | **45 passed in 84.41s (0 failed, 0 skipped)** |
| Alembic SQLite roundtrip (`upgrade head -> downgrade base -> upgrade head`) | Revisions `0001` through `0005_step1b_web_blocking_p0` | **PASS (Exit 0)** |
| Live Supabase Dev DB migration (`alembic upgrade head`) | `aws-1-ap-southeast-2.pooler.supabase.com:5432`, `CALLSYNC_ENV=development` | **PASS (`0005_step1b_web_blocking_p0`, 42 public tables verified)** |
| OpenAPI contract export & secret scan (`python -m tools.codegen.export_openapi`) | `contracts/api/v1/openapi.json` | **PASS (OpenAPI `3.1.0`, `78` paths, `87` schemas, `ErrorEnvelope` + `HTTPBearer` verified, 0 leaked secrets)** |
| Step 4 & Android boundary check | `apps/web/`, `apps/android/` | **PASS (only `.gitkeep` present in both directories)** |

---

## 5. Remaining Gaps / Non-Blocking Notes

1. **Auth Rate Limiter Scope:** The implemented `SlidingWindowRateLimiter` protects individual FastAPI worker processes in-memory (`app.state.rate_limiter`). When horizontally scaling multiple web processes behind Render load balancers, adding an optional Redis-backed store in `SlidingWindowRateLimiter` is straightforward without changing route contracts.
2. **Deferred Capabilities (Intentionally Outside P0 / Step 1B):** Standalone rich-text `Notes` table (covered for P0 via CRM `Activity` with `activity_type="note"`) and automatic telephony call-matching workers remain deferred outside Step 1B unless explicitly added later.
3. **Next Step Gate:** Product Owner review and approval is requested before declaring Step 1B closed and authorizing **Step 4: Web Admin Dashboard (`apps/web/`)** (which also awaits the owner's design reference).

---

## 6. Post-Audit P1 Remediation Addendum (2026-12-11)

Following [CallSync_STEP1B_PRODUCT_OWNER_AUDIT.md](CallSync_STEP1B_PRODUCT_OWNER_AUDIT.md), both confirmed `P1` defects (`D-01` and `D-02`) were remediated without schema/migration changes or scope expansion:

- **D-01 (`CRM-007` Activities Scope Crash):** Updated `CRMService._apply_scope` in [backend/modules/crm/application/service.py](../../backend/modules/crm/application/service.py) to check `hasattr(model, "org_unit_id")` and, for `Activity`, filter `team`/`hierarchy` visibility via `OrgUnitMember.membership_id` within `actor.organization_id` and `visible_units`. Verified in `test_crm_activities_team_hierarchy_self_org_and_cross_tenant_scope` ([tests/tenant-isolation/test_step1b_isolation.py](../../tests/tenant-isolation/test_step1b_isolation.py)).
- **D-02 (`REC-003` Match Candidate State Guard):** Added a `cand.status != "pending"` guard in `RecordingService.review_match_candidate` ([backend/modules/recording/application/service.py](../../backend/modules/recording/application/service.py)) returning `409 Conflict` (`ConflictError`) on re-review of already-`selected` or already-`rejected` candidates. Verified in `test_recording_legal_hold_match_candidates_and_crm_relink` ([apps/api/tests/test_step1b_crm_auth_recording_ops.py](../../apps/api/tests/test_step1b_crm_auth_recording_ops.py)).
- **Post-Remediation Regression Verification:** `.\.venv\Scripts\pytest.exe -v` — **`46 passed in 59.99s`** (`0 failed`, `0 skipped`). Full details in [CallSync_STEP1B_P1_REMEDIATION_REPORT.md](CallSync_STEP1B_P1_REMEDIATION_REPORT.md).

---

## 7. Formal Product Owner Closure & D-04 API Contract Decision (2026-12-11)

- **Closure Status:** **Step 1B ACCEPTED (`PASS`) and formally CLOSED** following [CallSync_STEP1B_FINAL_REAUDIT_REPORT.md](CallSync_STEP1B_FINAL_REAUDIT_REPORT.md) (`46 passed in 63.58s` verified in final re-audit).
- **D-04 API Contract Decision (`PATCH /api/v1/recordings/{recording_id}/crm-link`):** Product Owner confirmed **full-replacement semantics** are retained. Step 4 frontend (`apps/web/`) MUST send all four CRM link fields (`account_id`, `contact_id`, `lead_id`, `opportunity_id`) in every re-link request.
- **Step 4 Gate:** **Step 4 (`apps/web/`) remains blocked / NOT authorized** until the Product Owner supplies and approves the Web Admin Dashboard design references.
