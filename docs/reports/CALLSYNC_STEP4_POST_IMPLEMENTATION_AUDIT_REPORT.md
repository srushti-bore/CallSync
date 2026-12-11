# CallSync — Step 4 Post-Implementation Technical Audit Report

**Audit Date:** 2026-12-11  
**Mode:** Strictly Read-Only Technical, Security, Contract, Design & QA Audit (`0` application, backend, migration, test, or `AGENTS.md` files modified; `0` secrets accessed or printed)  
**Target Commit Audited:** `bf8ed6a` (`main`) — *"Complete CallSync Step 4 Web Admin Dashboard and approved design baseline"*  
**Authoritative Baselines:** [AGENTS.md](file:///d:/CallSync/AGENTS.md), [CallSync_PRD.md](file:///d:/CallSync/docs/CallSync_PRD.md), [CallSync_SRS_Consolidated_Final.md](file:///d:/CallSync/docs/CallSync_SRS_Consolidated_Final.md), [CallSync_TDD_v0.1.md](file:///d:/CallSync/docs/architecture/CallSync_TDD_v0.1.md), [DESIGN_TOKENS.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md) (v0.3), [WCAG_CONTRAST_REPORT.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/WCAG_CONTRAST_REPORT.md), [IMPLEMENTATION_PLAN.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/IMPLEMENTATION_PLAN.md), [openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) (`3.1.0`, `78` paths, `87` schemas)

---

## 1. Executive Summary

The Step 4 workspace (`packages/api-contracts/` and `apps/web/`) establishes a clean Next.js `15.5.29` App Router + TypeScript + Tailwind v4 architecture, generates exact OpenAPI TypeScript schemas (`openapi-typescript`), enforces all **V-04 deferrals** (no org-wide pipeline funnel rollup, no persisted notification inbox, no transcript full-text search, no Catalog & Inventory), preserves the landing hero without green brand accents, and passes all four local static checks (`typecheck:web`, `lint:web`, `test:web` with 6 unit tests, and `build:web`).

**However, independent line-by-line verification against the live FastAPI/OpenAPI backend contracts, Next.js 15 runtime semantics, and `DESIGN_TOKENS.md` v0.3 reveals blocking runtime, security, and accessibility defects:**

1. **Five guaranteed `422 Unprocessable Entity` API contract mismatches** break manual web audio upload, AI review completion, AI human corrections (default category + `sentiment_signal`), recording legal hold toggling, and recording match-candidate selection/rejection.
2. **Critical/High BFF session & streaming defects** break Server Component token refresh in Next.js 15 (discarding rotated refresh tokens or crashing SSR on 401), introduce a concurrent refresh-token reuse race (triggering backend `family_id` session revocation), bypass refresh/size-validation on binary chunk uploads and SSE, omit proxy path allowlisting/traversal checks, and prevent `WorkspaceShell` from receiving named backend SSE events (`event: connected` / `event: <type>`).
3. **Design token drift & mathematical WCAG 2.1 AA contrast failures** in [tokens.css](file:///d:/CallSync/apps/web/src/styles/tokens.css), which uses pre-remediation hex values (`#7c5cff` primary button at `4.35:1` white-text contrast — failing `4.5:1`; `#d6cee3` light and `#3b3b4d` dark control borders at `1.52:1` / `1.61:1` — failing `3.0:1`) instead of `DESIGN_TOKENS.md` v0.3 (`#6554A4` at `6.25:1`, `#767E89` at `4.10:1`).
4. **Live integration and Phase 9 browser QA remain unexecuted** (FastAPI `:8000` and Redis `:6379` are offline; root `.env` and `apps/web/.env.local` are absent; WSL2 returned `Wsl/E_ACCESSDENIED` in this environment).

### Final Audit Verdict

**`FAIL` — Remediation Required Before Phase 9 Live Browser QA**  
*(Step 4 remains OPEN. Static build success does not equate to functional correctness or live browser QA readiness.)*

---

## 2. Actual Files and Modules Inspected

### Root, Packages & Contracts
- [package.json](file:///d:/CallSync/package.json), [apps/web/package.json](file:///d:/CallSync/apps/web/package.json), [apps/web/next.config.ts](file:///d:/CallSync/apps/web/next.config.ts), [apps/web/eslint.config.mjs](file:///d:/CallSync/apps/web/eslint.config.mjs), [apps/web/vitest.config.ts](file:///d:/CallSync/apps/web/vitest.config.ts), [apps/web/.env.example](file:///d:/CallSync/apps/web/.env.example)
- [packages/api-contracts/package.json](file:///d:/CallSync/packages/api-contracts/package.json), [packages/api-contracts/src/index.ts](file:///d:/CallSync/packages/api-contracts/src/index.ts), [packages/api-contracts/src/generated/openapi.ts](file:///d:/CallSync/packages/api-contracts/src/generated/openapi.ts)
- [contracts/api/v1/openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json)

### BFF, Auth, Context & Shared Libraries (`apps/web/src/`)
- [cookies.ts](file:///d:/CallSync/apps/web/src/lib/auth/cookies.ts), [server.ts](file:///d:/CallSync/apps/web/src/lib/api/server.ts), [client.ts](file:///d:/CallSync/apps/web/src/lib/api/client.ts)
- [provider.tsx](file:///d:/CallSync/apps/web/src/lib/organization-context/provider.tsx), [permissions/index.ts](file:///d:/CallSync/apps/web/src/lib/permissions/index.ts), [formatting/index.ts](file:///d:/CallSync/apps/web/src/lib/formatting/index.ts), [types/api.ts](file:///d:/CallSync/apps/web/src/types/api.ts)
- BFF Route Handlers: [login/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/login/route.ts), [logout/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/logout/route.ts), [me/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/me/route.ts), [switch-organization/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/switch-organization/route.ts), [register-organization/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/register-organization/route.ts), [accept-invitation/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/accept-invitation/route.ts), [change-password/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/change-password/route.ts), [password-reset/request/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/password-reset/request/route.ts), [password-reset/confirm/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/password-reset/confirm/route.ts), [proxy/[...path]/route.ts](file:///d:/CallSync/apps/web/src/app/api/proxy/%5B...path%5D/route.ts), [events/stream/route.ts](file:///d:/CallSync/apps/web/src/app/api/events/stream/route.ts)

### Styles, Shell, UI Primitives, Features & Pages (`apps/web/src/`)
- [tokens.css](file:///d:/CallSync/apps/web/src/styles/tokens.css), [globals.css](file:///d:/CallSync/apps/web/src/app/globals.css), [theme-provider.tsx](file:///d:/CallSync/apps/web/src/components/theme-provider.tsx), [layout.tsx](file:///d:/CallSync/apps/web/src/app/layout.tsx), [page.tsx](file:///d:/CallSync/apps/web/src/app/page.tsx)
- `(auth)` pages: [layout.tsx](file:///d:/CallSync/apps/web/src/app/%28auth%29/layout.tsx), [sign-in](file:///d:/CallSync/apps/web/src/app/%28auth%29/sign-in/page.tsx), [register-organization](file:///d:/CallSync/apps/web/src/app/%28auth%29/register-organization/page.tsx), [forgot-password](file:///d:/CallSync/apps/web/src/app/%28auth%29/forgot-password/page.tsx), [reset-password](file:///d:/CallSync/apps/web/src/app/%28auth%29/reset-password/page.tsx), [invitation](file:///d:/CallSync/apps/web/src/app/%28auth%29/invitation/page.tsx)
- Shell & UI primitives: [workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx), [badge.tsx](file:///d:/CallSync/apps/web/src/components/ui/badge.tsx), [button.tsx](file:///d:/CallSync/apps/web/src/components/ui/button.tsx), [card.tsx](file:///d:/CallSync/apps/web/src/components/ui/card.tsx), [claim-badge.tsx](file:///d:/CallSync/apps/web/src/components/ui/claim-badge.tsx), [data-state-badge.tsx](file:///d:/CallSync/apps/web/src/components/ui/data-state-badge.tsx), [dialog.tsx](file:///d:/CallSync/apps/web/src/components/ui/dialog.tsx), [empty-state.tsx](file:///d:/CallSync/apps/web/src/components/ui/empty-state.tsx), [input.tsx](file:///d:/CallSync/apps/web/src/components/ui/input.tsx), [table.tsx](file:///d:/CallSync/apps/web/src/components/ui/table.tsx), [tabs.tsx](file:///d:/CallSync/apps/web/src/components/ui/tabs.tsx)
- Workspace routes & feature modules: `(workspace)/layout.tsx`, `dashboard/page.tsx`, `analytics/page.tsx`, [analytics-view.tsx](file:///d:/CallSync/apps/web/src/features/analytics/analytics-view.tsx), `crm/*` ([entity-config.ts](file:///d:/CallSync/apps/web/src/features/crm/entity-config.ts), [entity-list-view.tsx](file:///d:/CallSync/apps/web/src/features/crm/entity-list-view.tsx), [entity-detail-view.tsx](file:///d:/CallSync/apps/web/src/features/crm/entity-detail-view.tsx), [opportunity-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/crm/opportunity-detail-client.tsx), [custom-fields-editor.tsx](file:///d:/CallSync/apps/web/src/features/crm/custom-fields-editor.tsx), [timeline-activities.tsx](file:///d:/CallSync/apps/web/src/features/crm/timeline-activities.tsx), `opportunities/page.tsx`, `activities/page.tsx`, `tasks/page.tsx`, `merge/page.tsx`), `calls/*` (`recordings/page.tsx`, `jobs/page.tsx`, [recording-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx), [crm-link.ts](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts), [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx)), `settings/*` (`organization/page.tsx`, `members/page.tsx`, `audit/page.tsx`)
- Tests: [bff-and-workspace-nav.test.tsx](file:///d:/CallSync/apps/web/tests/bff-and-workspace-nav.test.tsx), [crm-link-and-guards.test.ts](file:///d:/CallSync/apps/web/tests/crm-link-and-guards.test.ts), [data-state-and-claims.test.tsx](file:///d:/CallSync/apps/web/tests/data-state-and-claims.test.tsx)

### Backend Reference Inspection (Read-Only)
- [apps/api/src/main.py](file:///d:/CallSync/apps/api/src/main.py), [auth.py](file:///d:/CallSync/apps/api/src/routes/auth.py), [crm.py](file:///d:/CallSync/apps/api/src/routes/crm.py), [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py), [events.py](file:///d:/CallSync/apps/api/src/routes/events.py), [review.py](file:///d:/CallSync/apps/api/src/routes/review.py), [analytics.py](file:///d:/CallSync/apps/api/src/routes/analytics.py), [organization.py](file:///d:/CallSync/apps/api/src/routes/organization.py)
- [backend/platform/config/settings.py](file:///d:/CallSync/backend/platform/config/settings.py), [backend/modules/review/application/service.py](file:///d:/CallSync/backend/modules/review/application/service.py), [backend/modules/analytics/application/service.py](file:///d:/CallSync/backend/modules/analytics/application/service.py), [backend/modules/recording/application/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py), [backend/modules/crm/application/service.py](file:///d:/CallSync/backend/modules/crm/application/service.py)
- [apps/api/.env.example](file:///d:/CallSync/apps/api/.env.example), [apps/worker/.env.example](file:///d:/CallSync/apps/worker/.env.example)

---

## 3. Requirements Traceability

| Requirement / Baseline | Target Scope | Implementation Status | Gaps / Defects Identified |
|---|---|---|---|
| **Phase 1: Monorepo & `@callsync/api-contracts`** (`IMPLEMENTATION_PLAN.md` §1) | `packages/api-contracts` from `contracts/api/v1/openapi.json` | **Partial Pass** | `openapi.ts` matches `openapi.json` (`SHA-256` verified), `tsc` passes; however `apps/web/src/types/api.ts` manually defines 5 untyped backend `dict` responses and request bodies in UI components do not bind `ApiSchemas["...Request"]`. |
| **Phase 2: BFF HTTP-only Cookies & Auth** (`TDD` §5 & §9) | HTTP-only `Secure`, `SameSite=Lax`, refresh rotation, logout revocation, password reset | **Fail** | Cookie flags are sound, **but** RSC `getServerSessionUser()` cannot mutate cookies in Next.js 15 (`S-01`), concurrent refresh triggers family revocation (`S-02`), `change-password` leaves revoked cookies (`S-05`), and `revoke_all_sessions` option is omitted (`L-04`). |
| **Phase 2: Shell, Header Search & SSE Bell** (`V-04.B`, `V-04.C`) | CRM-only search + ephemeral SSE indicator | **Partial Fail** | V-04 boundaries are respected in UI copy and wiring, **but** `EventSource.onmessage` misses named backend SSE events (`event: connected`, `event: <type>`) (`S-04`), and mobile header lacks an org switcher (`M-01`). |
| **Phase 3: Core CRM** (`SRS`, `D-04`, `IMPLEMENTATION_PLAN.md` §3) | Accounts, Contacts, Leads, Opportunities, Pipelines, Activities, Tasks, Merge, Custom Fields | **Partial Pass** | CRUD, archive/unarchive, stage rules, duplicate override, merge, custom fields, and timeline exist; missing pagination beyond 50 rows (`M-02`), stale org-switch state (`M-01`), and `selectedPipelineId` reset on org switch. |
| **Phase 4: Dashboard & Analytics** (`V-03.D`, `V-04.A`) | `data_state`, `coverage_ratio`, `limitations`, `disclosure`, deferred funnel | **Partial Pass** | V-04.A funnel is truthfully marked deferred and `limitations`/`disclosure` render; however Recharts charts lack legends, accessible labels, and dark-mode tooltip styling (`M-03`). |
| **Phase 5: AI Transcript & Review** (`SRS` §10–11, `DESIGN_TOKENS.md` §8) | Timestamped transcript, claims, immutable AI output, corrections, review, task accept | **Fail** | UI structure and provenance separation are strong, **but** `CompleteReviewRequest` (`C-02`) and `CorrectionRequest` (`C-03`) fail with `422` due to wrong payload keys/enum values. |
| **Phase 6: Recordings, Jobs, Org & Governance** (`D-02`, `D-04`, `ADM-001`) | Chunked upload, legal hold, match candidates, `crm-link`, jobs, org/members/audit/grants | **Fail** | `crm-link` (`D-04`) is compliant, **but** upload initiation (`C-01`), legal hold (`C-04`), and match-candidate review (`C-05`) fail with `422`; `jobs` replay & `legal-hold` permission checks mismatch backend; `audit` swallows errors (`M-02`). |
| **Phase 7: Design Tokens, WCAG Contrast, Motion** (`DESIGN_TOKENS.md` v0.3) | `Geist`, pastel violet, no green brand accent, `v0.3` hex tokens, reduced motion | **Fail** | `Geist`, `MotionConfig reducedMotion="user"`, `prefers-reduced-motion` CSS, and `Lenis` isolation on `/` are verified; **but** `tokens.css` uses non-v0.3 hex tokens with WCAG 2.1 AA failures (`D-01`). |
| **V-04 Deferrals & `AGENTS.md` Boundaries** | No funnel rollup, no inbox, no transcript search, no Catalog, no Android edits | **Pass** | All V-04 deferrals enforced; `apps/android/` untouched; landing hero preserved without green brand accents. |

---

## 4. Security Findings

### Authentication & Cookie Boundary
- **Cookie Flags ([cookies.ts](file:///d:/CallSync/apps/web/src/lib/auth/cookies.ts#L36-L66)):** `callsync_access_token` (`maxAge: Math.max(60, expiresInSeconds)`), `callsync_refresh_token` (`maxAge: 2592000`), and `callsync_org_id` (`maxAge: 2592000`) are correctly configured with `httpOnly: true`, `sameSite: "lax"`, `path: "/"`, and `secure: process.env.NODE_ENV === "production"`. Browser JS cannot read JWTs or refresh tokens.
- **S-01 (High) — Next.js 15 Server Component Cookie Mutation Failure ([server.ts](file:///d:/CallSync/apps/web/src/lib/api/server.ts#L41-L143), [layout.tsx](file:///d:/CallSync/apps/web/src/app/%28workspace%29/layout.tsx#L14)):**
  - `WorkspaceLayout` calls `getServerSessionUser()` during Server Component rendering. When `callsync_access_token` expires (`>900s`) and `callsync_refresh_token` is valid, `backendFetch` calls `tryRefreshTokens()` which hits `POST /api/v1/auth/refresh` (rotating and revoking the old refresh token in PostgreSQL), then invokes `await setSessionCookies(...)`.
  - In Next.js 15 App Router, `cookies().set()` and `cookies().delete()` throw an error inside Server Components. `tryRefreshTokens` silently swallows that exception (`catch { return null; }`), **discarding the newly rotated tokens** and redirecting a valid session to `/sign-in` while leaving the revoked refresh token in the browser cookie. Additionally, `await clearSessionCookies()` at `server.ts:141` is outside `try/catch` and will throw an unhandled SSR error if a `401` occurs during RSC rendering and refresh fails.
- **S-02 (High) — Concurrent Refresh Race Triggers Token-Family Revocation ([server.ts](file:///d:/CallSync/apps/web/src/lib/api/server.ts#L93-L99,L136-L143)):**
  - Because `backendFetch` performs no per-session single-flight/mutex deduplication on `tryRefreshTokens`, parallel client calls (e.g., `Promise.all` on CRM, Settings, and Analytics pages) with an expired access token simultaneously send the same `refresh_token` to `/api/v1/auth/refresh`. The first request rotates it; the second request triggers backend reuse detection, **revoking the entire token family** (`CallSync_TDD_v0.1.md` §5).
- **S-05 (Medium) — Stale Cookies After `change-password` & Missing CSRF/Security Headers:**
  - [change-password/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/change-password/route.ts#L4-L14) does not call `clearSessionCookies()` on `200 OK`, even though backend `AuthService.change_password` increments `auth_epoch` and revokes all refresh tokens ([auth.py](file:///d:/CallSync/apps/api/src/routes/auth.py#L267-L280)).
  - [next.config.ts](file:///d:/CallSync/apps/web/next.config.ts#L3-L7) defines no security response headers (`Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`).
  - Mutating BFF routes rely exclusively on `SameSite=Lax` cookies with no `Origin`/`Sec-Fetch-Site` verification (CSRF defense-in-depth gap, especially across sibling subdomains on shared hosting).

### BFF Proxy & SSE Streaming
- **S-03 (High) — Unvalidated Proxy Path Forwarding & Missing Refresh/Size Guard in Binary Upload & SSE:**
  - [proxy/[...path]/route.ts](file:///d:/CallSync/apps/web/src/app/api/proxy/%5B...path%5D/route.ts#L10-L13) constructs `${getApiBaseUrl()}/api/v1/${path.join("/")}${search}` without validating path segments against `..` traversal, encoded `%2e%2e`, backslashes, or non-API paths (or blocking direct `/auth/*` bypass through `/api/proxy/auth/...`).
  - The binary chunk upload branch (`L19-L55`) does not validate `Content-Length` before `await request.arrayBuffer()` (Node memory DoS risk), lacks `try/catch` around `fetch()`, and **never attempts `tryRefreshTokens` when `accessToken` is expired or `401` is returned**.
  - [events/stream/route.ts](file:///d:/CallSync/apps/web/src/app/api/events/stream/route.ts#L7-L31) similarly fails with `401` whenever `callsync_access_token` expires (`>15 min`) without attempting refresh, and lacks `try/catch` around upstream `fetch()`.
- **S-04 (High) — SSE `EventSource` Listener Misses Named Backend Events:**
  - Backend [events.py](file:///d:/CallSync/apps/api/src/routes/events.py#L138,L152,L188) emits named SSE frames (`event: connected`, `event: <event_type>`), while [workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx#L139) binds only `source.onmessage`, which per the WHATWG `EventSource` specification receives **only** unnamed (`message`) events. Named backend events will be silently ignored.

### Multi-Tenancy, Client Bundles & Playback
- **Client-Bundle Secret Scan:** Inspected `apps/web/src/` and all compiled chunks in `apps/web/.next/static/chunks/*.js`: **0 occurrences** of `CALLSYNC_JWT`, `CALLSYNC_DATABASE`, `SERVICE_ROLE`, `GEMINI_API_KEY`, `BREVO_API_KEY`, or `dangerouslySetInnerHTML` in application source.
- **Playback URLs:** [recording-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx#L101-L113) and [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx#L109-L123) fetch short-lived signed URLs on explicit user click via `GET /recordings/{id}/playback-url` (server-enforced tenant + scope RBAC) and never persist signed URLs in `localStorage`.
- **Cross-Org Client State (M-01):** [provider.tsx](file:///d:/CallSync/apps/web/src/lib/organization-context/provider.tsx#L58-L59) increments `orgSwitchEpoch`, **but** [workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx#L467) does not key `{children}` by `active_organization_id`, and client pages do not reset prior-org React state before loading the new organization (exposing prior-org state in UI if the new org denies permission with `403` or errors).

---

## 5. Backend Contract Findings

All frontend `bffFetch` paths were cross-checked against [contracts/api/v1/openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) and FastAPI route/service implementations. **Zero fabricated endpoints exist**, **but 5 request payload/enum mismatches will fail with HTTP `422`**, plus 2 RBAC UI mismatches (`403`):

| ID | Frontend File & Lines | Frontend Request / Behavior | Backend OpenAPI / Service Requirement | Runtime Failure |
|---|---|---|---|---|
| **C-01** | [recordings/page.tsx](file:///d:/CallSync/apps/web/src/app/%28workspace%29/calls/recordings/page.tsx#L84-L96,L297) | Sends `{ idempotency_key, original_filename, mime_type: file.type \|\| "audio/mpeg", duration_ms (min 0) }` to `POST /recordings/upload-sessions` | `InitiateUploadRequest` requires **`client_upload_id`** and **`filename`**; `duration_ms` requires `>= 1` | **`422 Unprocessable Entity`** on every manual web upload |
| **C-02** | [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx#L204-L209,L710-L713) | Sends `{ status: reviewStatus, reviewer_notes }` with `"needs_follow_up"` option to `POST /recordings/{id}/review` | `CompleteReviewRequest` requires **`review_status`**; `ReviewService._VALID_REVIEW_STATUSES` allows `"approved" \| "corrected" \| "rejected_insufficient_evidence"` | **`422 Unprocessable Entity`** on every review submission |
| **C-03** | [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx#L64,L752-L755) | Defaults `corrCategory` to `"extracted_fields"` and offers `"sentiment_signal"` on `POST /recordings/{id}/corrections` | `ReviewService._VALID_TARGET_CATEGORIES` ([service.py](file:///d:/CallSync/backend/modules/review/application/service.py#L26-L34)) requires `"extracted_field"` (singular) and rejects `"sentiment_signal"` | **`422 Unprocessable Entity`** on default or sentiment correction |
| **C-04** | [recording-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx#L48-L51,L121-L124) | Sends `{ legal_hold: !recording.legal_hold }` without `reason`; UI grants button for `["org:update", "recordings:delete"]` | `LegalHoldRequest` requires **`legal_hold` AND `reason`** (`minLength: 3`); [recordings.py](file:///d:/CallSync/apps/api/src/routes/recordings.py#L376) requires **`recordings:delete`** | **`422`** (missing `reason`) / **`403`** (`org:update` without `recordings:delete`) |
| **C-05** | [recording-detail-client.tsx](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx#L166-L179,L433-L444) | Sends `{ decision: "selected" \| "rejected" }` to `POST .../match-candidates/{id}/review` | `MatchCandidateReviewRequest` enforces `pattern: "^(select\|reject)$"` | **`422 Unprocessable Entity`** on every candidate review |
| **P-01** | [jobs/page.tsx](file:///d:/CallSync/apps/web/src/app/%28workspace%29/calls/jobs/page.tsx#L134-L145) & [intelligence-workspace.tsx](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx#L665) | `jobs/page.tsx` shows Replay to `recordings:read` users; `intelligence-workspace` gates Accept Task only on `ai:review` | `/jobs/{id}/replay` requires `recordings:upload`; `/suggested-tasks/{idx}/accept` requires `ai:review` + `crm:write` | **`403 Forbidden`** when clicked by read/review-only roles |

**Verified Compliant Contracts:**
- `PATCH /recordings/{id}/crm-link` (`D-04`): [crm-link.ts](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts#L7-L26) unconditionally sends all 4 link keys (`account_id`, `contact_id`, `lead_id`, `opportunity_id`) + `reason`.
- `match-candidates` pending guard (`D-02`): [crm-link.ts](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts#L28-L30) and `recording-detail-client.tsx:395-450` disable non-`pending` candidates.
- All CRM `GET`/`POST`/`PATCH`/`archive`/`unarchive`/`stage`/`merge`/`timeline`/`search` and Organization/Support-Grant routes match OpenAPI paths and methods.
- `packages/api-contracts/src/generated/openapi.ts` is **100% in sync** (`SHA-256` identical) with `contracts/api/v1/openapi.json`.

---

## 6. Feature-Level Findings

| Area | Implemented Behavior & State Handling | Defects / Gaps |
|---|---|---|
| **Dashboard & Analytics** (`analytics-view.tsx`) | Renders `data_state` badges (`measured`, `incomplete`, `unavailable`, `stale`, `zero`), `coverage_ratio`, `freshness_timestamp`, `limitations`, and `disclosure`; marks V-04.A pipeline funnel deferred; enforces `team`/`hierarchy`/`organization` scope note for `/analytics/members`. | **M-01:** Does not clear prior-org `dashboard`/`members` state on org switch before reload. **M-03:** Recharts `BarChart` lacks `Legend`, accessible `aria-label`, direct value labels, and dark-mode tooltip styling; `Follow-up Tasks` synthesizes `"measured"`/`"zero"` badge without a backend `tasks.data_state` field. |
| **Accounts / Contacts / Leads** (`entity-list-view.tsx`, `entity-detail-view.tsx`) | List, archive filter, dynamic `CustomFieldsInputs`, `409` duplicate override, `PATCH` edit, `archive`/`unarchive`, and `CrmTimelineAndActivityPanel`. Loading/error/empty states present. | **M-02:** Hardcoded `limit=50&offset=0` with no pagination UI; **M-01:** stale list/record state during org switch. **L-02:** Timeline renders `"Timeline event"` heading because backend returns `summary` without `title`. |
| **Opportunities** (`opportunities/page.tsx`, `opportunity-detail-client.tsx`) | Multi-pipeline selector, stage columns, `requires_lost_reason` + `required_fields` validation notice, edit/archive, stage history via timeline. | **M-01:** `selectedPipelineId` retains prior org's UUID across org switch; hardcoded `limit=50&offset=0`. |
| **Activities & Tasks** (`activities/page.tsx`, `tasks/page.tsx`) | Entity-type filter on `GET /crm/activities`; `Tasks` list, create (`due_at` ISO conversion), inline status `PATCH` (`pending`/`in_progress`/`completed`). | **M-02:** Hardcoded `limit=50&offset=0` with no pagination controls. |
| **Merge & Custom Fields** (`merge/page.tsx`) | `crm:merge` controlled merge + `MergeLineageResponse` ID display; `org:update` custom field creation (`text`/`number`/`boolean`). | **L:** `handleCreateField` writes custom-field errors into `mergeError` state; no `select` options editor UI. |
| **Recordings & Jobs** (`recordings/page.tsx`, `recording-detail-client.tsx`, `jobs/page.tsx`) | Chunked SHA-256 upload modal, playback URL fetch, `D-04` 4-field `crm-link`, `D-02` candidate list, legal hold, deletion request, dead-letter/failed job replay. | **C-01, C-04, C-05** (`422` bugs); **S-03** (binary upload doesn't refresh expired access token); **P-01** (`Replay` lacks `recordings:upload` check); `limit=50&offset=0` only. |
| **AI Intelligence** (`intelligence-workspace.tsx`) | Two-column timestamped transcript + clickable audio jump, speaker-attribution warning, `ClaimBadge`/`SignalBadge`, `insufficient_evidence_flags`, `security_flags`, immutable `original_ai_output` vs `human_corrections`. | **C-02, C-03** (`422` bugs); **L-03** (`handleAcceptSuggestedTask` doesn't reload `bundle`, missing `crm:write` UI check, string-only correction value). |
| **Organization, Members & Audit** (`settings/*`) | Org profile `PATCH`, retention policy `PUT`, `ADM-001` support grant approve/reject/revoke, members/units/roles/invitations/CSV preview+commit, audit events & AI usage ledger. | **M-02:** `settings/members` bundles 4 endpoints in one `Promise.all` (fails for partial-permission roles) and `Revoke` lacks `try/catch`; `settings/audit` swallows errors with `.catch(() => [])`; **L-01:** retention form defaults to `365`/`false` (no `GET` endpoint). |
| **Auth Flows & Landing** (`(auth)/*`, `app/page.tsx`) | Sign-in, org registration, forgot password, reset password, invitation accept, change password dialog, editorial landing page with `GSAP` + `Lenis` + `Motion` respecting `prefers-reduced-motion`. | **S-01, S-02, S-05** (RSC refresh, concurrency race, `change-password` cookie invalidation); **L-04** (`revoke_all_sessions` toggle absent). |
| **V-04 Deferrals** | Explicitly enforced across header search, bell popover, dashboard, and navigation. | **Zero violations found.** |

---

## 7. Design Compliance Findings

Comparing `apps/web/src/styles/tokens.css` and components against [DESIGN_TOKENS.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md) v0.3 and [WCAG_CONTRAST_REPORT.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/WCAG_CONTRAST_REPORT.md):

- **Compliant:**
  - **Typography:** `GeistSans` and `GeistMono` loaded in [layout.tsx](file:///d:/CallSync/apps/web/src/app/layout.tsx#L2-L3) and mapped in [globals.css](file:///d:/CallSync/apps/web/src/app/globals.css#L5-L6); no competing General Sans / Inter defaults; `.tabular-nums` applied on KPIs and timestamps.
  - **No Green Brand Accents:** Pastel violet/lavender brand identity; semantic green reserved strictly for `--status-positive-*` / `--signal-positive-*`.
  - **Themes & Motion:** Light theme default with `[data-theme="dark"]` / `.dark` support in [theme-provider.tsx](file:///d:/CallSync/apps/web/src/components/theme-provider.tsx); `MotionConfig reducedMotion="user"` and CSS `@media (prefers-reduced-motion: reduce)`; `Lenis` restricted solely to `/` landing page (`app/page.tsx`), excluded from operational CRM pages.
  - **Data-State Separation:** `DataStateBadge` visually separates `zero` from `unavailable` via distinct colours, borders, icons (`MinusCircle` vs `Slash`), and text labels.
- **Non-Compliant (D-01 — High):**
  1. **Unremediated HEX Values in [tokens.css](file:///d:/CallSync/apps/web/src/styles/tokens.css):**
     - `--brand-primary: #7c5cff` (light) vs `DESIGN_TOKENS.md` v0.3 `#6554A4`. Computed white-on-primary contrast is **`4.35:1`** — **FAILS WCAG 2.1 AA 4.5:1** (`v0.3` `#6554A4` = `6.25:1`).
     - `--border-strong: #d6cee3` (light) and `#3b3b4d` (dark) vs `v0.3` `#767E89` / `#777D89`. Computed border-on-surface contrast is **`1.52:1` (light)** and **`1.61:1` (dark)** — **FAILS WCAG 2.1 AA 1.4.11 (3.0:1)** (`v0.3` = `4.10:1` light / `3.80:1` dark).
     - Canvas (`#faf8f7` vs `#F4F7F9`), primary text (`#18181b` vs `#20232A`), dark brand (`#9d85ff` vs `#C4B8F0`), and chart series (`#7c5cff`, `#3b82f6`, etc. vs `#6554A4`, `#3B6E9C`, `#B36A2E`, `#A84A5C`, `#5E6775`) diverge from `DESIGN_TOKENS.md` v0.3.
  2. **Claim Badge Styling ([claim-badge.tsx](file:///d:/CallSync/apps/web/src/components/ui/claim-badge.tsx#L26-L90)):** Omits borders required in `DESIGN_TOKENS.md` §3.4 (`light border` / `dark border`), shifts `stated` to lavender instead of `claim.explicit_fact` blue, and uses `text-[11px]`.
  3. **Typography Size/Case Drift:** `WorkspaceShell` group headers ([workspace-shell.tsx](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx#L221)) and table headers ([table.tsx](file:///d:/CallSync/apps/web/src/components/ui/table.tsx#L25)) use `text-[11px] uppercase` (`DESIGN_TOKENS.md` §4 specifies `12px` minimum metadata where practical and sentence case).

---

## 8. Test Results & Coverage Assessment

Independently executed on 2026-12-11 (note: host PowerShell blocks `npm.ps1` execution policy, so commands were executed directly via `npm.cmd`):

| Check | Exact Command | Observed Result | Notes |
|---|---|---|---|
| **Web Typecheck** | `npm.cmd run typecheck:web` | **PASS** (`EXIT: 0`, `tsc --noEmit`) | Did not catch `C-01`–`C-05` because `bffFetch` bodies weren't typed against `ApiSchemas["...Request"]`. |
| **Contracts Typecheck** | `npm.cmd --workspace=@callsync/api-contracts run typecheck` | **PASS** (`EXIT: 0`, `tsc --noEmit`) | Verified generated `openapi.ts` compiles cleanly. |
| **OpenAPI Sync Check** | `.\node_modules\.bin\openapi-typescript.cmd contracts/api/v1/openapi.json -o <scratch>` | **PASS** (`SHA-256 == True`) | `packages/api-contracts/src/generated/openapi.ts` matches `openapi.json`. |
| **ESLint** | `npm.cmd run lint:web` | **PASS** (`EXIT: 0`, `eslint .`) | Zero errors or warnings. |
| **Vitest Unit Tests** | `npm.cmd run test:web` | **PASS** (`EXIT: 0`, `3` files, `6 passed` in `5.44s`) | Covers `crm-link` helper, `canReviewMatchCandidate`, badge labels, and `WorkspaceShell` nav/bell labels only. |
| **Next.js Production Build** | `npm.cmd run build:web` | **PASS** (`EXIT: 0`, `18/18` static pages, `38` total routes) | Compiled cleanly (`Next.js 15.5.29`). |
| **Live E2E / Browser QA** | — | **NOT RUN** | Backend `:8000` & Redis `:6379` offline; Phase 9 browser accessibility QA pending. |

### Missing High-Risk Tests
- Zero tests for `apps/web/src/lib/api/server.ts` (`tryRefreshTokens`, RSC safety, concurrent refresh deduplication) or `cookies.ts`.
- Zero tests for `/api/proxy/[...path]` (path traversal rejection, binary upload refresh/size cap, SSE route auth & event parsing).
- Zero tests verifying API request payload shapes against `ApiSchemas["...Request"]` (`InitiateUploadRequest`, `CompleteReviewRequest`, `CorrectionRequest`, `LegalHoldRequest`, `MatchCandidateReviewRequest`).
- Zero tests for `orgSwitchEpoch` clearing stale client state across organization switches or `401`/`403`/`422`/`503` UI error states.
- Zero browser-rendered Playwright/Axe accessibility checks (keyboard navigation, focus outlines, contrast, reduced motion, responsive mobile overflow).

---

## 9. Environment and Integration Status

Verified read-only (zero `.env` secrets read or printed):

| Component | Observed State | Status |
|---|---|---|
| **Root `.env` (`d:\CallSync\.env`)** | `False` (absent) | Missing (note: `Settings` in [settings.py](file:///d:/CallSync/backend/platform/config/settings.py#L26-L30) now reads `apps/api/.env`, `apps/worker/.env`, and `.env`) |
| **API `.env` (`d:\CallSync\apps\api\.env`)** | `True` (present) | Present (uninspected) |
| **Worker `.env` (`d:\CallSync\apps\worker\.env`)** | `False` (absent) | Optional if running from repo root (`settings.py` falls back to `apps/api/.env`) |
| **Web `.env.local` (`d:\CallSync\apps\web\.env.local`)** | `False` (absent) | Absent; defaults to `CALLSYNC_API_BASE_URL=http://localhost:8000` |
| **FastAPI (`127.0.0.1:8000`)** | TCP connect failed (`False`) | **Not running** |
| **Redis (`127.0.0.1:6379`)** | TCP connect failed (`False`) | **Not running** |
| **WSL2 (`wsl.exe -l -v`)** | `Wsl/E_ACCESSDENIED` | Inaccessible / blocked in current shell context |
| **`ffmpeg` on PATH** | Not found | Absent (affects >25 min compressed audio segmentation only) |
| **Supabase Dev PostgreSQL & Storage** | Alembic `0005` noted in prior closure report; not re-queried live here | **Unverified live with Step 4 Web** |

---

## 10. Findings Summary by Severity

### Critical
*None* (no client-side secret leakage or direct DB bypass; tenant isolation remains enforced server-side).

### High
1. **`C-01` (`recordings/page.tsx`):** `POST /recordings/upload-sessions` sends `idempotency_key` & `original_filename` instead of `client_upload_id` & `filename` (`422` on all web uploads).
2. **`C-02` (`intelligence-workspace.tsx`):** `POST /recordings/{id}/review` sends `status` instead of `review_status` and invalid `"needs_follow_up"` enum (`422` on all AI reviews).
3. **`C-03` (`intelligence-workspace.tsx`):** `POST /recordings/{id}/corrections` defaults to `"extracted_fields"` (vs `"extracted_field"`) and offers unsupported `"sentiment_signal"` (`422`).
4. **`C-04` (`recording-detail-client.tsx`):** `PUT /recordings/{id}/legal-hold` omits required `reason` (`422`) and checks `org:update` instead of `recordings:delete` (`403`).
5. **`C-05` (`recording-detail-client.tsx`):** `POST .../match-candidates/{id}/review` sends `"selected"`/`"rejected"` instead of `"select"`/`"reject"` (`422`).
6. **`S-01` (`server.ts` + `layout.tsx`):** Next.js 15 RSC `cookies().set()`/`delete()` failure during `getServerSessionUser()` discards rotated refresh tokens on expired access tokens and risks crashing SSR on `401`.
7. **`S-02` (`server.ts`):** Concurrent `tryRefreshTokens()` calls race with the same refresh token, triggering backend reuse detection and `family_id` revocation.
8. **`S-03` (`proxy/[...path]/route.ts`, `events/stream/route.ts`):** Unvalidated proxy paths (`..` traversal / `/auth/*` reachable via generic proxy), unbuffered/uncapped `arrayBuffer()` on chunk uploads, missing `try/catch`, and no token refresh in binary upload or SSE routes.
9. **`S-04` (`workspace-shell.tsx`):** `EventSource.onmessage` misses named SSE events (`event: connected`, `event: <type>`) emitted by `apps/api/src/routes/events.py`.
10. **`D-01` (`tokens.css`):** Pre-remediation hex tokens violate `DESIGN_TOKENS.md` v0.3 and fail WCAG 2.1 AA contrast (`4.35:1` primary button text; `1.52:1` light & `1.61:1` dark interactive control borders).

### Medium
1. **`S-05`:** Missing CSP & security headers in `next.config.ts`, missing CSRF `Origin`/`Sec-Fetch-Site` check on mutating BFF routes, and `api/auth/change-password` fails to clear revoked session cookies.
2. **`M-01`:** `WorkspaceShell` does not key `{children}` by `active_organization_id`, client pages do not clear prior-org state before refetching on `orgSwitchEpoch`, `opportunities/page.tsx` retains stale `selectedPipelineId`, and mobile header (`<640px`) hides the org switcher.
3. **`M-02`:** No pagination controls (`limit=50&offset=0` hardcoded everywhere); `settings/members` `Promise.all` fails on partial permissions and `Revoke` lacks error handling; `settings/audit` swallows fetch errors via `.catch(() => [])`.
4. **`M-03`:** Recharts `<BarChart>` lacks legends, accessible labels, direct value labels, and dark-mode tooltip styling; `Follow-up Tasks` card synthesizes `data_state` client-side.
5. **`M-04`:** Request payloads in feature components are untyped (`body?: unknown`) instead of enforcing `ApiSchemas["...Request"]`.
6. **`M-05`:** Insufficient automated test coverage (`6` unit tests; no BFF, proxy, refresh, contract-payload, org-switch, or Playwright/Axe tests).
7. **`M-06`:** Local live stack (FastAPI, Redis, Celery, `apps/web/.env.local`) is not running/configured for live E2E verification.

### Low
1. **`P-01`:** `jobs/page.tsx` Replay button and `intelligence-workspace.tsx` Accept Task button do not gate UI on `recordings:upload` / `crm:write`.
2. **`L-01`:** `settings/organization/page.tsx` hardcodes initial `retentionDays="365"` / `autoDelete=false` (no backend `GET` retention-policy route) and uses free-text `industryType`.
3. **`L-02`:** `timeline-activities.tsx` displays generic `"Timeline event"` heading because backend returns `summary` without `title`.
4. **`L-03`:** `intelligence-workspace.tsx` does not reload bundle after accepting a suggested task and accepts string-only `corrected_value`.
5. **`L-04`:** Sign-out UI does not expose optional `revoke_all_sessions`.
6. **`L-05`:** `workspace-shell.tsx` and `table.tsx` use `11px` uppercase headers vs `DESIGN_TOKENS.md` §4 (`12px` sentence-case guidance).

---

## 11. Remediation Plan (Prioritized)

1. **P0-A — Fix All 5 OpenAPI Contract & RBAC UI Mismatches (`C-01`–`C-05`, `P-01`, `M-04`):**
   - Strongly type `bffFetch` mutation payloads with `ApiSchemas["...Request"]` in `recordings/page.tsx`, `recording-detail-client.tsx`, and `intelligence-workspace.tsx`.
   - Fix `InitiateUploadRequest` (`client_upload_id`, `filename`, `duration_ms >= 1`, extension-to-MIME fallback), `CompleteReviewRequest` (`review_status`, `"rejected_insufficient_evidence"`), `CorrectionRequest` (`"extracted_field"`, remove `"sentiment_signal"`), `LegalHoldRequest` (prompt for `reason`, gate on `recordings:delete`), `MatchCandidateReviewRequest` (`"select"` / `"reject"`), and gate Replay (`recordings:upload`) & Accept Task (`crm:write`).
2. **P0-B — Harden BFF Auth, Refresh, Proxy & SSE (`S-01`–`S-05`):**
   - Avoid mutating cookies during RSC renders: handle refresh rotation in Next.js `middleware.ts` (which *can* set/delete cookies and forward updated headers to RSC) or via BFF route handlers, and deduplicate concurrent refresh calls per refresh-token hash/family using a single-flight lock.
   - Add path segment validation (reject `..`, `%2e`, backslashes, non-API prefixes, and `/auth/*`) and `10 MiB` chunk limit + `try/catch` + refresh support to `/api/proxy/[...path]` and `/api/events/stream`.
   - Update `WorkspaceShell` SSE client to listen for `connected` and backend recording/job event names via `addEventListener` (or emit standard unnamed `message` / wildcard handling).
   - Clear session cookies on `POST /api/auth/change-password` success (and redirect to `/sign-in`), validate `Origin`/`Sec-Fetch-Site` on mutating BFF routes, and add CSP + `X-Frame-Options` + `X-Content-Type-Options` + `Referrer-Policy` headers in `next.config.ts`.
3. **P0-C — Align `tokens.css` & UI Primitives to `DESIGN_TOKENS.md` v0.3 (`D-01`, `M-03`, `L-05`):**
   - Replace hex tokens in `apps/web/src/styles/tokens.css` with exact `DESIGN_TOKENS.md` v0.3 values (`#6554A4` primary, `#767E89`/`#777D89` borders, `#F4F7F9`/`#171920` canvas, `#20232A`/`#F3F2F7` text, v0.3 claim/data-state/chart tokens), add claim borders + align `claim-badge.tsx` categories, and enhance Recharts accessibility (labels, legends, dark-mode tooltip).
4. **P1 — Fix Multi-Org State Reset, Pagination & Error Visibility (`M-01`, `M-02`):**
   - Key `WorkspaceShell` content on `user.active_organization_id`, clear component state before async reloads, reset `selectedPipelineId` on org switch, and expose the org switcher in the mobile navigation drawer.
   - Add Prev/Next pagination (`limit`/`offset`) to list views, handle partial permissions & `Revoke` errors in `settings/members`, and surface errors instead of `.catch(() => [])` in `settings/audit`.
5. **P1 — Expand Automated Web Tests & Configure Local Live Stack (`M-05`, `M-06`):**
   - Add Vitest suites for BFF auth/refresh/proxy/SSE routes, payload contract shapes, and org-switch state reset.
   - Provision `apps/web/.env.local`, resolve WSL2 Redis access (`127.0.0.1:6379`), start FastAPI (`:8000`) + Celery against Supabase Dev, and execute **Step 4 Phase 9 live browser QA**.

---

## 12. Phase 9 Readiness Verdict

- **Phase 9 Readiness:** **BLOCKED (`FAIL`)**
- **Rationale:** Although `typecheck:web`, `@callsync/api-contracts` `typecheck`, `lint:web`, `test:web` (`6 passed`), and `build:web` (`next build`) all pass cleanly, live end-to-end QA cannot succeed until **`C-01`–`C-05`** (`422` payload mismatches), **`S-01`–`S-04`** (Next.js 15 RSC cookie refresh, concurrent refresh race, proxy/SSE gaps), and **`D-01`** (WCAG contrast token drift) are remediated and local FastAPI + Redis + Supabase Dev services are running.
- **Step 4 Status:** **OPEN** (pending remediation, live integration testing, Phase 9 browser accessibility QA, and Product Owner sign-off).
