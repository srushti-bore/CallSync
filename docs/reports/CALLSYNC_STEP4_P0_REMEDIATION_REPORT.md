# CallSync — Step 4 P0 Critical Remediation Report

**Remediation Date:** 2026-12-11  
**Baseline Commit:** `bf8ed6a2e7013dfd4747120394add18d27d61be7` (`main`, uncommitted remediation on working tree; zero commits/pushes made)  
**Prior Audit:** [CALLSYNC_STEP4_POST_IMPLEMENTATION_AUDIT_REPORT.md](file:///d:/CallSync/docs/reports/CALLSYNC_STEP4_POST_IMPLEMENTATION_AUDIT_REPORT.md) (Verdict: `FAIL`)  
**Decision Record Created:** [CallSync_NextJS15_BFF_Refresh_Decision.md](file:///d:/CallSync/docs/architecture/CallSync_NextJS15_BFF_Refresh_Decision.md)

---

## 1. Executive Summary

All targeted Step 4 P0 remediation workstreams (**P0-A** API Contract Correctness, **P0-B** BFF Authentication & Security, **P0-C** Design Token Compliance & Contrast, and **P0-D** Multi-Tenant Organization State Isolation) have been implemented in `@callsync/web` (`apps/web/`). Zero backend source files (`backend/`, `apps/api/`, `apps/worker/`), database schemas/migrations, OpenAPI contracts (`contracts/`), Android files (`apps/android/`), or `AGENTS.md` were modified.

All static verification gates (`typecheck:web`, `@callsync/api-contracts typecheck`, `lint:web`, `test:web` across `7` test files / `24` tests, and `build:web` via Next.js `15.5.29`) pass with exit code `0`.

**Final P0 Verdict:** **`PASS WITH CONDITIONS`**  
*(All P0 code defects are remediated and verified by automated unit, contract, security, contrast, and isolation tests; live integration against running FastAPI, WSL2 Redis, Celery workers, and Supabase Dev PostgreSQL, plus Phase 9 live browser accessibility QA and non-P0 `M-02` pagination/error-surfacing items, remain required before Step 4 sign-off.)*

---

## 2. Original Findings & Resolution Status

| Finding ID | Original Severity | Affected File(s) | Root Cause | Implemented Correction | Regression Test | Verification Result |
|---|---|---|---|---|---|---|
| **`C-01`** | High | [recordings/page.tsx](file:///d:/CallSync/apps/web/src/app/%28workspace%29/calls/recordings/page.tsx), [upload.ts](file:///d:/CallSync/apps/web/src/features/recordings/upload.ts) | Sent `idempotency_key` & `original_filename` instead of `client_upload_id` & `filename`; allowed `duration_ms=0` and unsafe `"audio/mpeg"` fallback for non-audio files; used timestamp key breaking retry idempotency. | Added `buildInitiateUploadPayload` + `resolveAudioMimeType` + `parseValidatedDurationMs` matching backend `ALLOWED_AUDIO_MIME_EXTENSIONS`, deterministic org+SHA256 `client_upload_id`, size cap check before `arrayBuffer()`, `duration_ms >= 1` (`null` when empty), `source_type: "manual_web_import"`, and modal error display. | [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`C-01`) | **PASS** (Offline schema + unit verified; live upload pending) |
| **`C-02`** | High | [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx), [contracts.ts](file:///d:/CallSync/apps/web/src/features/intelligence/contracts.ts) | `POST /recordings/{id}/review` sent `{ status }` instead of `{ review_status }` and offered invalid `"needs_follow_up"`. | Added `buildCompleteReviewPayload` enforcing `review_status` and `VALID_REVIEW_STATUSES` (`"approved" \| "corrected" \| "rejected_insufficient_evidence"`). | [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`C-02`) | **PASS** (Offline schema + unit verified) |
| **`C-03`** | High | [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx), [contracts.ts](file:///d:/CallSync/apps/web/src/features/intelligence/contracts.ts) | `POST /recordings/{id}/corrections` defaulted to `"extracted_fields"` (plural) and offered unsupported `"sentiment_signal"`. | Added `buildCorrectionPayload` defaulting to `"extracted_field"` (singular), exposing exact `ReviewService._VALID_TARGET_CATEGORIES`, removing `"sentiment_signal"`, and requiring `field_key` for `extracted_field`. | [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`C-03`) | **PASS** (Offline schema + unit verified) |
| **`C-04`** | High | [recording-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx), [crm-link.ts](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts) | `PUT /recordings/{id}/legal-hold` omitted required `reason` (`minLength: 3`) and allowed `org:update` in UI gate instead of `recordings:delete`. | Added `buildLegalHoldPayload`, modal reason input (`3–240` chars), and gated button strictly on `recordings:delete`. | [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`C-04`, `P-01`) | **PASS** (Offline schema + unit verified) |
| **`C-05`** | High | [recording-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx), [crm-link.ts](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts) | `POST .../match-candidates/{id}/review` sent `"selected"` / `"rejected"` instead of `"select"` / `"reject"`. | Added `buildMatchCandidateReviewPayload` typed to `MatchCandidateReviewRequest["decision"]` (`"select" \| "reject"`), preserving `D-02` `pending` guard. | [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`C-05`) | **PASS** (Offline schema + unit verified) |
| **`P-01`** | Low/Authz | [jobs/page.tsx](file:///d:/CallSync/apps/web/src/app/%28workspace%29/calls/jobs/page.tsx), [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx) | Replay shown to `recordings:read`; Accept Task gated only on `ai:review` without `crm:write`. | Gated Replay on `recordings:upload` and Accept Task on `ai:review && crm:write` (also reloads bundle after accept). | [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`P-01`) | **PASS** |
| **`M-04`** | Medium | [client.ts](file:///d:/CallSync/apps/web/src/lib/api/client.ts), [types/api.ts](file:///d:/CallSync/apps/web/src/types/api.ts), all mutation pages | `bffFetch` accepted `body?: unknown`, bypassing OpenAPI request type checks. | Changed `bffFetch<TResponse, TBody = never>` so JSON mutations require explicit `ApiSchemas["...Request"]` types across all auth, CRM, recording, AI review, and org pages. | Verified via `tsc --noEmit` | **PASS** |
| **`S-01`** | High | [server.ts](file:///d:/CallSync/apps/web/src/lib/api/server.ts), [layout.tsx](file:///d:/CallSync/apps/web/src/app/%28workspace%29/layout.tsx), [middleware.ts](file:///d:/CallSync/apps/web/src/middleware.ts), [session-refresh/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/session-refresh/route.ts) | RSC `getServerSessionUser()` invoked `tryRefreshTokens()` / `clearSessionCookies()`, which throws `ReadonlyRequestCookiesError` in Next.js 15 RSC renders. | Made RSC `getServerSessionState()` strictly read-only (`allowCookieMutation: false`), forwarded `x-callsync-pathname` via `middleware.ts`, and delegated refresh cookie rotation to Route Handler `GET /api/auth/session-refresh` with open-redirect sanitization. | [p0b-bff-security.test.ts](file:///d:/CallSync/apps/web/tests/p0b-bff-security.test.ts) (`S-01`) | **PASS** (Unit/mocked; live SSR refresh pending) |
| **`S-02`** | High | [refresh.ts](file:///d:/CallSync/apps/web/src/lib/auth/refresh.ts), [server.ts](file:///d:/CallSync/apps/web/src/lib/api/server.ts) | Concurrent requests with expired access token issued parallel `/auth/refresh` calls with the same refresh token, triggering backend reuse revocation. | Implemented `refreshSessionSingleFlight` keyed by `SHA-256(refreshToken)` with in-flight promise coalescing, `5s` rotation grace cache, and `60s` revoked-token negative cache. | [p0b-bff-security.test.ts](file:///d:/CallSync/apps/web/tests/p0b-bff-security.test.ts) (`S-02`) | **PASS** (Single-instance guarantees verified; multi-isolate trade-off documented) |
| **`S-03`** | High | [proxy/[...path]/route.ts](file:///d:/CallSync/apps/web/src/app/api/proxy/%5B...path%5D/route.ts), [proxy-security.ts](file:///d:/CallSync/apps/web/src/lib/api/proxy-security.ts), [events/stream/route.ts](file:///d:/CallSync/apps/web/src/app/api/events/stream/route.ts) | Proxy lacked traversal/prefix validation and chunk-size enforcement; binary upload & SSE routes failed on expired access tokens without refreshing or error handling. | Added `validateProxySegments` (prefix allowlist, blocks `/auth/*` & `/events/*`, `..`/`%2e%2e`/`\\`), `readBoundedChunkBuffer` (`10 MiB` max), `try/catch` `503` handling, header filtering, and single-flight refresh in binary upload and SSE routes. | [p0b-bff-security.test.ts](file:///d:/CallSync/apps/web/tests/p0b-bff-security.test.ts) (`S-03`) | **PASS** |
| **`S-04`** | High | [workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx) | `EventSource.onmessage` ignored named backend SSE events (`connected`, `recording.job_queued`, `recording.job_completed`, `recording.job_failed`). | Added explicit `addEventListener` / `removeEventListener` handlers for `SUPPORTED_SSE_EVENTS` while preserving V-04.B ephemeral-only UI. | [bff-and-workspace-nav.test.tsx](file:///d:/CallSync/apps/web/tests/bff-and-workspace-nav.test.tsx) (`S-04`) | **PASS** |
| **`S-05`** | Medium | [change-password/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/change-password/route.ts), [csrf.ts](file:///d:/CallSync/apps/web/src/lib/auth/csrf.ts), [next.config.ts](file:///d:/CallSync/apps/web/next.config.ts), `/api/auth/*` | `change-password` left revoked cookies intact; missing CSRF Origin/`Sec-Fetch-Site` check; missing CSP and security headers. | Cleared cookies & invalidated refresh cache on `change-password` success + redirected UI to `/sign-in`; added `validateCsrfRequest` on all mutating BFF routes; configured CSP, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, and `Permissions-Policy` in `next.config.ts`. | [p0b-bff-security.test.ts](file:///d:/CallSync/apps/web/tests/p0b-bff-security.test.ts) (`S-05`) | **PASS** |
| **`D-01` / `M-03` / `L-05`** | High / Med / Low | [tokens.css](file:///d:/CallSync/apps/web/src/styles/tokens.css), [claim-badge.tsx](file:///d:/CallSync/apps/web/src/components/ui/claim-badge.tsx), [input.tsx](file:///d:/CallSync/apps/web/src/components/ui/input.tsx), [table.tsx](file:///d:/CallSync/apps/web/src/components/ui/table.tsx), [analytics-view.tsx](file:///d:/CallSync/apps/web/src/features/analytics/analytics-view.tsx) | Pre-remediation hex palette failed WCAG AA contrast (`4.35:1` primary button, `1.52:1` / `1.61:1` borders); claim badges lacked borders; charts lacked legends/labels/dark tooltip styling; `11px` uppercase headers. | Aligned `tokens.css` exactly to `DESIGN_TOKENS.md` v0.3; updated `ClaimBadge` terminology + borders; updated `Input` disabled tokens; upgraded `DataTable` & nav headers to `12px` sentence case; added Recharts `LabelList`, `aria-label`, legends, and dark-mode tooltip styling. | [p0c-design-tokens.test.ts](file:///d:/CallSync/apps/web/tests/p0c-design-tokens.test.ts), [data-state-and-claims.test.tsx](file:///d:/CallSync/apps/web/tests/data-state-and-claims.test.tsx) | **PASS** (Mathematical contrast verified; browser QA pending) |
| **`M-01` (P0-D)** | Medium → **P0** | [provider.tsx](file:///d:/CallSync/apps/web/src/lib/organization-context/provider.tsx), [workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx), all workspace data pages | Stale prior-org React state & `selectedPipelineId` could linger during switch or on `403`/error; in-flight responses weren't aborted; mobile lacked org switcher. | Added switch-sequence guard + `switchError` handling in `provider.tsx`; immediately unmounted workspace children during `isSwitchingOrg` and keyed `<React.Fragment>` on `active_organization_id + orgSwitchEpoch`; added mobile drawer org switcher; added `AbortController` cleanup and error state clearing across all workspace pages. | [p0d-org-isolation.test.tsx](file:///d:/CallSync/apps/web/tests/p0d-org-isolation.test.tsx) | **PASS** |

---

## 3. Files Modified & Added

- **Modified (`46` files in `apps/web/`):**
  - Config & Types: `apps/web/next.config.ts`, `apps/web/src/types/api.ts`, `apps/web/src/lib/api/client.ts`, `apps/web/src/lib/api/server.ts`, `apps/web/src/lib/auth/cookies.ts`, `apps/web/src/lib/organization-context/provider.tsx`
  - Auth & Proxy BFF Routes: `apps/web/src/app/(workspace)/layout.tsx`, `apps/web/src/app/api/auth/{accept-invitation,change-password,login,logout,password-reset/confirm,password-reset/request,register-organization,switch-organization}/route.ts`, `apps/web/src/app/api/events/stream/route.ts`, `apps/web/src/app/api/proxy/[...path]/route.ts`
  - UI, Shell & Styles: `apps/web/src/styles/tokens.css`, `apps/web/src/components/shell/workspace-shell.tsx`, `apps/web/src/components/ui/{claim-badge,input,table}.tsx`
  - Feature Modules & Pages: `apps/web/src/features/analytics/analytics-view.tsx`, `apps/web/src/features/crm/{entity-detail-view,entity-list-view,opportunity-detail-client,timeline-activities}.tsx`, `apps/web/src/features/intelligence/intelligence-workspace.tsx`, `apps/web/src/features/recordings/{crm-link.ts,recording-detail-client.tsx}`, `apps/web/src/app/(workspace)/{calls/jobs,calls/recordings,crm/activities,crm/merge,crm/opportunities,crm/tasks,settings/audit,settings/members,settings/organization}/page.tsx`, `apps/web/src/app/(auth)/{forgot-password,invitation,register-organization,reset-password,sign-in}/page.tsx`
  - Existing Tests Updated: `apps/web/tests/bff-and-workspace-nav.test.tsx`, `apps/web/tests/data-state-and-claims.test.tsx`
- **Newly Created (`11` files):**
  - Runtime Modules: `apps/web/src/middleware.ts`, `apps/web/src/app/api/auth/session-refresh/route.ts`, `apps/web/src/lib/auth/{csrf,refresh}.ts`, `apps/web/src/lib/api/proxy-security.ts`, `apps/web/src/features/recordings/upload.ts`, `apps/web/src/features/intelligence/contracts.ts`
  - Regression Test Suites: `apps/web/tests/p0a-api-contracts.test.ts`, `apps/web/tests/p0b-bff-security.test.ts`, `apps/web/tests/p0c-design-tokens.test.ts`, `apps/web/tests/p0d-org-isolation.test.tsx`
  - Architecture Decision Record: [CallSync_NextJS15_BFF_Refresh_Decision.md](file:///d:/CallSync/docs/architecture/CallSync_NextJS15_BFF_Refresh_Decision.md)

---

## 4. API Contract Fixes (`P0-A`)

1. **`POST /api/v1/recordings/upload-sessions` (`C-01`):** Replaced `{ idempotency_key, original_filename, mime_type: file.type || "audio/mpeg", duration_ms (min 0) }` with `InitiateUploadRequest`: `{ client_upload_id: "web-<org8>-<sha32>", filename, mime_type, file_size_bytes, sha256_checksum, duration_ms (integer >= 1 or null), chunk_size_bytes: 1048576, source_type: "manual_web_import" }`. Added extension/MIME validation against backend `ALLOWED_AUDIO_MIME_EXTENSIONS` and `100 MiB` pre-read size validation.
2. **`POST /api/v1/recordings/{id}/review` (`C-02`):** Replaced `{ status }` and `"needs_follow_up"` with `CompleteReviewRequest`: `{ review_status: "approved" | "corrected" | "rejected_insufficient_evidence", reviewer_notes }`.
3. **`POST /api/v1/recordings/{id}/corrections` (`C-03`):** Replaced default `"extracted_fields"` and unsupported `"sentiment_signal"` with `CorrectionRequest` matching `ReviewService._VALID_TARGET_CATEGORIES` (`"extracted_field" | "summary" | "customer_intent" | "transcript_text" | "objection" | "commitment" | "next_step"`), enforcing `field_key` when `target_category === "extracted_field"`.
4. **`PUT /api/v1/recordings/{id}/legal-hold` (`C-04`):** Added governance reason dialog (`3–240` chars) sending `LegalHoldRequest`: `{ legal_hold, reason }` and restricted UI trigger to `recordings:delete`.
5. **`POST /api/v1/recordings/{id}/match-candidates/{candidate_id}/review` (`C-05`):** Replaced `"selected"` / `"rejected"` with `MatchCandidateReviewRequest`: `{ decision: "select" | "reject" }`, preserving `D-02` `pending` guard.
6. **Strong Request Typing (`M-04`, `P-01`):** Typed `bffFetch<TResponse, TBody = never>` against `ApiSchemas["...Request"]` across all mutation callsites; gated Job Replay on `recordings:upload` and Suggested Task Acceptance on `ai:review && crm:write`.

---

## 5. Authentication Architecture Decision & Rationale (`S-01`)

Verified in `node_modules/next/dist/server/web/spec-extension/adapters/request-cookies.js` that `next@15.5.29` seals `cookies()` in Server Components (`ReadonlyRequestCookiesError`). Implemented **Route-Handler-Exclusive Refresh + Middleware Path Forwarding**:
- `middleware.ts` forwards `x-callsync-pathname` onto workspace requests without performing `/auth/refresh`.
- `WorkspaceLayout` calls `getServerSessionState()` (`allowCookieMutation: false`) and redirects to `GET /api/auth/session-refresh?next=...` when refresh is needed (or `/sign-in` if no refresh token exists).
- `GET /api/auth/session-refresh` executes `refreshSessionSingleFlight`, sets rotated HTTP-only cookies on the redirect response (`sanitizeInternalRedirectPath` prevents open redirects), or clears cookies and redirects to `/sign-in` on failure.
- Full rationale documented in [CallSync_NextJS15_BFF_Refresh_Decision.md](file:///d:/CallSync/docs/architecture/CallSync_NextJS15_BFF_Refresh_Decision.md).

---

## 6. Refresh-Token Concurrency Design (`S-02`)

Implemented `refreshSessionSingleFlight` in [refresh.ts](file:///d:/CallSync/apps/web/src/lib/auth/refresh.ts):
- Keys in-flight promises by `SHA-256(refreshToken)` (`inFlightRefreshes`), coalescing concurrent expired requests inside the Node.js BFF runtime onto one `POST /api/v1/auth/refresh`.
- Maintains a `5s` bounded `recentlyRotatedCache` for overlapping requests that departed the browser prior to `Set-Cookie` settlement, and a `60s` `knownRevokedTokens` cache so `401`/`403` revoked tokens are never retried.
- `logout` and `change-password` immediately invalidate the token hash in `knownRevokedTokens`.
- **Topology Boundary:** Single-flight guarantees hold strictly within a single Node.js instance; cross-isolate serverless deployments without shared BFF state (since `TDD` §3.1 forbids direct frontend-to-Redis connections) fall back to backend reuse detection as the authoritative fail-closed control.

---

## 7. Proxy & SSE Hardening (`S-03`, `S-04`)

- **Generic Proxy (`/api/proxy/[...path]`):** Enforces `ALLOWED_PROXY_METHODS`, `validateProxySegments` (allowlist: `ai`, `analytics`, `audit-events`, `crm`, `organizations`, `recordings`, `support-access-grants`; rejects `..`, `%2e%2e`, backslashes, `@`, control chars, `/auth/*`, `/events/*`), strips client `Cookie`/`Authorization`/`X-Organization-ID` headers, and wraps `fetch` with `503` structured errors and `Cache-Control: no-store`.
- **Binary Chunk Upload (`PUT /recordings/upload-sessions/{uuid}/chunks/{idx}`):** Validates `X-Chunk-SHA256` (64-hex), enforces `10 MiB` (`10,485,760` bytes, matching `settings.max_chunk_size_bytes`) via `readBoundedChunkBuffer` stream byte counting prior to buffering, and supports single-flight token refresh before/on `401`.
- **SSE Proxy (`/api/events/stream`) & Client (`WorkspaceShell`):** Refreshes expired access tokens before connecting (and retries once on `401`), attaches `Set-Cookie` headers onto the stream response, propagates `request.signal` on disconnect, sets `X-Accel-Buffering: no`, and binds `EventSource.addEventListener` for backend events (`connected`, `recording.job_queued`, `recording.job_completed`, `recording.job_failed`).

---

## 8. Security Headers & CSRF Changes (`S-05`)

- **CSRF Defense-in-Depth (`csrf.ts`):** All mutating `/api/auth/*` and `/api/proxy/*` handlers invoke `validateCsrfRequest`, rejecting `Sec-Fetch-Site: cross-site` and mismatched `Origin`/`Referer` with `403 CSRF_REJECTED`.
- **Password Change Revocation:** `POST /api/auth/change-password` clears HTTP-only session cookies and invalidates cached refresh tokens on `200 OK`; `WorkspaceShell` closes the modal and navigates to `/sign-in`.
- **Response Headers (`next.config.ts`):** Added `Content-Security-Policy` (`connect-src 'self'`, `media-src 'self' blob: https:`, `frame-ancestors 'none'`, `'unsafe-eval'` dev-only), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy: camera=(), microphone=(), geolocation=()`.

---

## 9. Design Token Alignment (`D-01`, `M-03`, `L-05`)

- Replaced pre-remediation values in [tokens.css](file:///d:/CallSync/apps/web/src/styles/tokens.css) with exact `DESIGN_TOKENS.md` v0.3 Light & Dark tokens (`#6554A4` / `#C4B8F0` primary, `#767E89` / `#777D89` strong borders, `#F4F7F9` / `#171920` canvas, `#20232A` / `#F3F2F7` text, v0.3 status, AI claim/signal, data-state, and chart series `1`–`5` tokens; zero green brand accents).
- Updated `ClaimBadge` ([claim-badge.tsx](file:///d:/CallSync/apps/web/src/components/ui/claim-badge.tsx)) to render `Explicit Fact`, `Extracted Fact`, `Inference`, `Recommendation`, `Insufficient Evidence` with required `1px` borders and `12px` (`text-xs`) sizing.
- Updated `Input`/`Textarea`/`NativeSelect` disabled styling (`--bg-surface-disabled`, `--border-disabled`, `--text-disabled`), upgraded `DataTable` and sidebar group headers to `12px` sentence case, and added Recharts `LabelList`, `role="img"` + `aria-label`, dark-mode-safe `Tooltip` styling, and visible value legends in [analytics-view.tsx](file:///d:/CallSync/apps/web/src/features/analytics/analytics-view.tsx).

---

## 10. Recalculated WCAG 2.1 AA Contrast Results

Recalculated directly from `apps/web/src/styles/tokens.css` using the WCAG 2.1 sRGB luminance formula (`(L1 + 0.05) / (L2 + 0.05)`):

| Theme | Pair Description | Foreground (`HEX`) | Background (`HEX`) | Ratio | Threshold | Result |
|---|---|---|---:|---:|---:|---|
| Light | Primary button text | `#ffffff` | `#6554a4` | **6.25:1** | `>= 4.5:1` | **PASS** |
| Light | Primary button hover | `#ffffff` | `#58478f` | **7.74:1** | `>= 4.5:1` | **PASS** |
| Light | Body text on card / canvas | `#20232a` | `#ffffff` / `#f4f7f9` | **15.73:1 / 14.62:1** | `>= 4.5:1` | **PASS** |
| Light | Secondary / Muted / Placeholder on card | `#59616d` / `#626b78` | `#ffffff` | **6.26:1 / 5.39:1** | `>= 4.5:1` | **PASS** |
| Light | Control border (`--border-strong`) on card | `#767e89` | `#ffffff` | **4.10:1** | `>= 3.0:1` | **PASS** |
| Light | Chart series `1`–`5` on card | `#6554a4` / `#3b6e9c` / `#b36a2e` / `#a84a5c` / `#5e6775` | `#ffffff` | **6.25 / 5.39 / 4.19 / 5.53 / 5.72:1** | `>= 3.0:1` | **PASS** |
| Light | Claim `explicit_fact` / `inference` / `recommendation` / `unknown` fg/bg | v0.3 pairs | v0.3 pairs | **9.67 / 9.50 / 8.89 / 7.79:1** | `>= 4.5:1` | **PASS** |
| Light | Claim `explicit_fact` border on card | `#6389a8` | `#ffffff` | **3.70:1** | `>= 3.0:1` | **PASS** |
| Light | Data-state `zero` / `unavailable` fg/bg | `#404652` / `#7a2e38` | `#f1f3f6` / `#f8e9eb` | **8.53:1 / 7.84:1** | `>= 4.5:1` | **PASS** |
| Dark | Primary button text / hover | `#20232a` | `#c4b8f0` / `#d2c9f5` | **8.58:1 / 10.05:1** | `>= 4.5:1` | **PASS** |
| Dark | Body text on card / canvas | `#f3f2f7` | `#20232c` / `#171920` | **14.09:1 / 15.76:1** | `>= 4.5:1` | **PASS** |
| Dark | Secondary / Placeholder on card | `#c4c6cf` / `#9ca1ae` | `#20232c` | **9.21:1 / 6.07:1** | `>= 4.5:1` | **PASS** |
| Dark | Control border (`--border-strong`) on card | `#777d89` | `#20232c` | **3.80:1** | `>= 3.0:1` | **PASS** |
| Dark | Chart series `1`–`5` on card | `#c4b8f0` / `#89bce6` / `#e8b282` / `#e69aa8` / `#aeb4c0` | `#20232c` | **8.56 / 7.77 / 8.31 / 7.14 / 7.54:1** | `>= 3.0:1` | **PASS** |
| Dark | Claim `explicit_fact` fg/bg & border | `#d8eaf8` / `#6590b4` | `#253746` / `#20232c` | **9.95:1 / 4.63:1** | `>= 4.5 / 3.0` | **PASS** |
| Dark | Data-state `zero` fg/bg | `#d8dce5` | `#2c303a` | **9.61:1** | `>= 4.5:1` | **PASS** |

*(Mathematical contrast only; browser-rendered hover/focus/disabled/tooltip validation remains gated in Phase 9.)*

---

## 11. Organization Isolation Changes (`P0-D`)

- **`OrganizationSessionProvider` ([provider.tsx](file:///d:/CallSync/apps/web/src/lib/organization-context/provider.tsx)):** Added `switchSeqRef` monotonic guard so rapid consecutive switches discard superseded responses, `switchError` surfacing (never mutating `active_organization_id` on `403`/network errors), and `401` redirect to `/sign-in`.
- **`WorkspaceShell` ([workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx)):** Unmounts prior-org children immediately while `isSwitchingOrg === true` (rendering an isolation transition skeleton), mounts children inside `<React.Fragment key={active_organization_id + orgSwitchEpoch}>`, displays `switchError` alerts, and exposes `#mobile-org-switcher` inside the mobile drawer.
- **Data Modules:** Added `AbortController` signal cancellation and explicit state clearing (`setDashboard(null)`, `setRows([])`, `setOpportunities([])`, `setSelectedPipelineId("")`, `setRecordings([])`, `setJobs([])`, `setMemberships([])`, `setEvents([])`, etc.) on org switch and error across all 16 workspace views/hooks.

---

## 12. New Automated Tests

- [p0a-api-contracts.test.ts](file:///d:/CallSync/apps/web/tests/p0a-api-contracts.test.ts) (`6` tests): Validates `C-01`–`C-05` payload keys/enums directly against `contracts/api/v1/openapi.json` + `P-01` permission gates.
- [p0b-bff-security.test.ts](file:///d:/CallSync/apps/web/tests/p0b-bff-security.test.ts) (`7` tests): Validates RSC read-only safety (`S-01`), `/api/auth/session-refresh` + open-redirect protection, 5x concurrent single-flight refresh coalescing + revoked-token blocking (`S-02`), proxy traversal/prefix blocking + `413` bounded chunk enforcement (`S-03`), SSE refresh + `Set-Cookie`, and CSRF + `change-password` cookie cleanup (`S-05`).
- [p0c-design-tokens.test.ts](file:///d:/CallSync/apps/web/tests/p0c-design-tokens.test.ts) (`2` tests): Verifies exact `DESIGN_TOKENS.md` v0.3 hex tokens and recalculates Light & Dark WCAG 2.1 AA contrast ratios.
- [p0d-org-isolation.test.tsx](file:///d:/CallSync/apps/web/tests/p0d-org-isolation.test.tsx) (`3` tests): Verifies Org A → Org B isolation, `403` non-leakage + mobile org switcher, network error safety, rapid consecutive switches, in-flight Org A abort, and `selectedPipelineId` reset.
- Updated [bff-and-workspace-nav.test.tsx](file:///d:/CallSync/apps/web/tests/bff-and-workspace-nav.test.tsx) (`S-04` named SSE listener verification) & [data-state-and-claims.test.tsx](file:///d:/CallSync/apps/web/tests/data-state-and-claims.test.tsx) (v0.3 `ClaimBadge` terminology).

---

## 13. Exact Test Commands & Exit Codes

Executed in Stage F after final edits:

| Command | Exit Code | Observed Result |
|---|---:|---|
| `npm.cmd run typecheck:web` | `0` | `tsc --noEmit` passed cleanly (`0` errors) |
| `npm.cmd --workspace=@callsync/api-contracts run typecheck` | `0` | `tsc --noEmit` passed cleanly (`0` errors) |
| `npm.cmd run lint:web` | `0` | `eslint .` passed cleanly (`0` errors) |
| `npm.cmd run test:web` | `0` | `7` test files passed, `24` tests passed (`8.61s`) |
| `npm.cmd run build:web` | `0` | `next build` (`Next.js 15.5.29`) compiled `18/18` static pages, `39` routes, Middleware `34.4 kB` |

---

## 14. Remaining Risks & Open Non-P0 Items

1. **Live Stack Integration Unverified:** FastAPI (`:8000`), WSL2 Redis (`:6379`), Celery Worker/Beat, and Supabase Dev PostgreSQL/Storage have not yet been executed end-to-end with the remediated Next.js 15 BFF (`apps/web/.env.local` absent; `wsl.exe -l -v` returned `Wsl/E_ACCESSDENIED` in this environment).
2. **Multi-Instance Serverless Refresh Coordination:** Per `CallSync_TDD_v0.1.md` §3.1, Next.js BFF does not connect to Redis; single-flight coalescing is process-local (authoritative backend reuse detection remains active across horizontally scaled isolates).
3. **Non-P0 Audit Items Still Open (Pre-Phase-9 / P1):** `M-02` (hardcoded `limit=50&offset=0` pagination, `settings/members` `Promise.all` partial-permission fragility & `Revoke` error handling, `settings/audit` `.catch(() => [])` error swallowing) and `L-01`–`L-04` remain outside this P0 remediation pass.

---

## 15. Final P0 Verdict

**`PASS WITH CONDITIONS`**

All P0 security, API contract, design token, and multi-tenant organization isolation defects (`C-01`–`C-05`, `P-01`, `M-04`, `S-01`–`S-05`, `D-01`/`M-03`/`L-05`, `M-01`) are remediated and verified via automated offline checks and production build (`exit 0`). Step 4 remains open pending live FastAPI + Redis + Celery + Supabase Dev integration verification, optional `M-02` P1 fixes, Phase 9 live browser accessibility QA, and Product Owner sign-off.
