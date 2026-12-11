# CallSync — Step 4 P0 Remediation Code-Level Verification Report

**Audit Date:** 2026-12-11  
**Audit Mode:** Strictly Read-Only Independent Technical Verification  
**Baseline Commit Verified:** `bf8ed6a2e7013dfd4747120394add18d27d61be7` (`main`, uncommitted remediation preserved untouched)  
**Document Audited Against:** [CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md](file:///d:/CallSync/docs/reports/CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md)

---

## 1. Executive Verdict

**Overall Verdict: `FAIL`**

Although static compilation, lint, unit/component tests (`24/24`), and the Next.js `15.5.29` production build pass (`exit code 0`), and the core Step 4 P0 architecture changes (RSC read-only session check + Route Handler refresh, `bffFetch` generic typing, proxy path allowlist + chunk size bound, SSE named listeners, `DESIGN_TOKENS.md` v0.3 palette + recalculated contrast, and `WorkspaceShell` child unmounting) are genuinely implemented, independent code-level inspection identified **3 High/Medium security & multi-tenant race defects**, **1 Medium upload re-import contract collision defect**, **overstated remediation claims** (`text-[11px]` / `text-[10px]` residuals and only 2 of 16 workspace views covered in org-isolation tests), and **unverified (`BLOCKED`) live runtime integration** (`FastAPI`, `Redis`, `Celery`, `Supabase Dev`, and Phase 9 browser QA).

### Verdict Breakdown

| Verdict | Count | Items |
|---|---:|---|
| **`PASS`** | 8 | `C-02`, `C-03`, `C-04`, `C-05`, `P-01`, `S-01` (offline RSC/Route Handler semantics), `S-03` (proxy traversal/chunk bounds), `S-04` (SSE named listeners) |
| **`FAIL`** | 6 | `C-01` (intentional re-upload collision & upfront buffer), `M-04` (weakened by unnarrowed OpenAPI strings + `replay` generic `bffFetch`), `S-02` (cross-org `recentlyRotatedCache` revert + single-instance boundary), `S-05` (`logout` cache pre-poisoning leaves DB refresh token active), `D-01 / L-05` (`text-[11px]`/`text-[10px]` residuals + single-series Recharts styling), `M-01` (`A -> B -> A` rapid switch bypass + un-aborted shell search + 14/16 untested views) |
| **`BLOCKED`** | 5 | Live FastAPI (`127.0.0.1:8000` closed), live Redis (`127.0.0.1:6379` closed), Celery worker SSE end-to-end delivery, Supabase Dev DB/Storage (`apps/web/.env.local` absent), Phase 9 live browser WCAG/focus/CSP verification |
| **`NOT APPLICABLE`** | 1 | Cross-instance distributed Redis lock inside Next.js BFF (excluded by `CallSync_TDD_v0.1.md` §3.1; multi-isolate safety relies on backend token-family reuse detection) |

---

## 2. Audit Baseline & Git Working-Tree Preservation

- **Current Branch:** `main`
- **HEAD Commit:** `bf8ed6a2e7013dfd4747120394add18d27d61be7` (matches baseline in `CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md`).
- **Working Tree Status (`git status --short`, `git diff --stat`):**
  - `46` modified files in `apps/web/` (`+2080 / -825` lines) matching the remediation report list.
  - `15` untracked files: the `11` remediation files (`7` web runtime/helper modules + `4` test suites + [CallSync_NextJS15_BFF_Refresh_Decision.md](file:///d:/CallSync/docs/architecture/CallSync_NextJS15_BFF_Refresh_Decision.md)), `2` prior audit/remediation reports, and `3` prompt files in `prompt/` (including the verbatim prompt saved for this audit). This report (`docs/reports/CALLSYNC_STEP4_P0_CODE_LEVEL_VERIFICATION_REPORT.md`) is the sole file created by this audit.
- **Preservation Verified:** Zero modifications to `backend/`, `apps/api/`, `apps/worker/`, `apps/android/`, `contracts/`, `packages/`, or `AGENTS.md`. No dependencies installed, no commits/pushes/resets executed.

---

## 3. Finding-by-Finding Verification Table

| Finding | Remediation Claim | Code-Level Verdict | Actual Verification Finding |
|---|---|---|---|
| **`C-01`** | Manual audio upload `InitiateUploadRequest` fixed, pre-read checks, idempotent retry (`PASS`) | **`FAIL`** | Payload keys (`client_upload_id`, `filename`, `mime_type`, `file_size_bytes`, `sha256_checksum`, `duration_ms` >= 1 or `null`), pre-read size (`1..100 MiB`) & MIME checks match OpenAPI. **Defect (`F-04`):** deterministic `web-<org8>-<sha32>` ([upload.ts:92-96](file:///d:/CallSync/apps/web/src/features/recordings/upload.ts#L92-L96)) permanently collides in [service.py:370-383](file:///d:/CallSync/backend/modules/recording/application/service.py#L370-L383) on intentional re-upload after deletion or expiry because backend `client_upload_id` lookup does not filter out `deleted` recordings or `completed`/`expired` sessions. Also buffers full `file.arrayBuffer()` upfront and restarts at chunk `0` on retry. |
| **`C-02`** | `POST /recordings/{id}/review` uses `review_status` (`PASS`) | **`PASS`** | [contracts.ts:21-33,73-85](file:///d:/CallSync/apps/web/src/features/intelligence/contracts.ts#L21-L33) and [intelligence-workspace.tsx:244-253,752-765](file:///d:/CallSync/apps/web/src/features/intelligence/intelligence-workspace.tsx#L244-L253) strictly send `review_status` in `{"approved", "corrected", "rejected_insufficient_evidence"}`, removing `"needs_follow_up"`. |
| **`C-03`** | `POST /recordings/{id}/corrections` uses singular `extracted_field` (`PASS`) | **`PASS`** | [contracts.ts:6-16,35-71](file:///d:/CallSync/apps/web/src/features/intelligence/contracts.ts#L6-L16) aligns 1:1 with `ReviewService._VALID_TARGET_CATEGORIES` ([service.py:26-34](file:///d:/CallSync/backend/modules/review/application/service.py#L26-L34)), removes `"sentiment_signal"`, and enforces `field_key` when `target_category === "extracted_field"`. |
| **`C-04`** | `PUT /recordings/{id}/legal-hold` requires reason (`3–240` chars) & `recordings:delete` (`PASS`) | **`PASS`** | [crm-link.ts:45-57](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts#L45-L57) and [recording-detail-client.tsx:56,140-158](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx#L56-L158) validate `3 <= reason.trim().length <= 240`, handle errors in modal + alert, and gate UI on `recordings:delete`, matching [recordings.py:373-387](file:///d:/CallSync/apps/api/src/routes/recordings.py#L373-L387). |
| **`C-05`** | Match candidate review uses `select` / `reject` & `pending` guard (`PASS`) | **`PASS`** | [crm-link.ts:32-43](file:///d:/CallSync/apps/web/src/features/recordings/crm-link.ts#L32-L43) and [recording-detail-client.tsx:203-218,476-500](file:///d:/CallSync/apps/web/src/features/recordings/recording-detail-client.tsx#L203-L218) send `decision: "select" \| "reject"` matching `^[select\|reject]$` and disable review buttons unless `status === "pending"`. |
| **`P-01`** | Job replay `recordings:upload`; Suggested task `ai:review && crm:write` (`PASS`) | **`PASS`** | Matches backend FastAPI route decorators at [recordings.py:255](file:///d:/CallSync/apps/api/src/routes/recordings.py#L255) (`recordings:upload`) and [review.py:186-187](file:///d:/CallSync/apps/api/src/routes/review.py#L186-L187) (`ai:review` + `crm:write`). |
| **`M-04`** | `bffFetch` strictly typed to `ApiSchemas["...Request"]` (`PASS`) | **`FAIL`** *(Partial)* | [client.ts:53-57](file:///d:/CallSync/apps/web/src/lib/api/client.ts#L53-L57) removes `body?: unknown`, but [openapi.ts:1712,1812,2028,2527](file:///d:/CallSync/packages/api-contracts/src/generated/openapi.ts#L1712) exposes `review_status`, `target_category`, and `decision` as bare `string` and omits numeric/length constraints, so TypeScript alone does not enforce those constraints without manual builders. |
| **`S-01`** | Read-only RSC + Route Handler `session-refresh` (`PASS`) | **`PASS`** *(Live `BLOCKED`)* | `getServerSessionState` uses `allowCookieMutation: false`; [middleware.ts](file:///d:/CallSync/apps/web/src/middleware.ts) forwards `x-callsync-pathname`; `GET /api/auth/session-refresh` validates internal `next` via `sanitizeInternalRedirectPath` and rotates cookies on `NextResponse.redirect`. Minor edge cases: transient `503` refresh failure still redirects to `/sign-in`; `applySessionCookiesToResponse` (`cookies.ts:103`) does not clear `callsync_org_id` if `activeOrgId` is `null`. |
| **`S-02`** | Single-flight refresh coalescing + revoked blocking (`PASS`) | **`FAIL`** | Process-local `inFlightRefreshes` and `knownRevokedTokens` work within one Node.js process, and multi-isolate limitations are honestly documented. **Defect (`F-02`):** `recentlyRotatedCache` ([refresh.ts:88-92](file:///d:/CallSync/apps/web/src/lib/auth/refresh.ts#L88-L92)) caches `{ accessToken, refreshToken, activeOrgId }` for `5s` keyed solely by token hash without matching `params.orgId === activeOrgId` or invalidating on `switch-organization`, enabling an overlapping request to overwrite cookies back to the prior organization. |
| **`S-03`** | Proxy traversal/prefix blocking, `10 MiB` chunk cap, SSE refresh (`PASS`) | **`PASS`** *(Live `BLOCKED`)* | Enforces allowlist (`ai`, `analytics`, `audit-events`, `crm`, `organizations`, `recordings`, `support-access-grants`), blocks `/auth/*`, `/events/*`, `..`, `%2e%2e`, `\`, `@`, control chars, enforces streaming `10 MiB` cap without trusting `Content-Length`, checks 64-hex `X-Chunk-SHA256`, wraps upstream fetch (`503`), and propagates `request.signal` in SSE. |
| **`S-04`** | Explicit `EventSource.addEventListener` handlers (`PASS`) | **`PASS`** *(Live `BLOCKED`)* | [workspace-shell.tsx:42-47,203-225](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx#L42-L47) binds and cleans up `connected`, `recording.job_queued`, `recording.job_completed`, `recording.job_failed`, matching [events.py:138,152,188](file:///d:/CallSync/apps/api/src/routes/events.py#L138) and [workflow_jobs/application/service.py:174,312,469,505](file:///d:/CallSync/backend/modules/workflow_jobs/application/service.py#L174). |
| **`S-05`** | CSRF protection, `change-password` cleanup, CSP & headers (`PASS`) | **`FAIL`** | **Defect (`F-01`):** [logout/route.ts:11-20](file:///d:/CallSync/apps/web/src/app/api/auth/logout/route.ts#L11-L20) calls `invalidateRefreshTokenCache(session.refreshToken)` *before* `backendFetch("/auth/logout")`, causing backend revocation to fail with `401` whenever the 15-min access token is expired/missing. Also `csrf.ts` allows mutating calls when both `Origin` and `Referer` are absent; `change-password/route.ts` invalidates pre-call `session.refreshToken` rather than a newly rotated token; CSP permits `'unsafe-inline'` scripts. |
| **`D-01 / M-03 / L-05`** | Exact v0.3 tokens, contrast AA, `ClaimBadge`, chart cues, `12px` metadata (`PASS`) | **`FAIL`** *(D-01 `PASS`; L-05 `FAIL`)* | `tokens.css` hex values and light/dark contrast math (`>= 5.39:1` active text, `>= 3.43:1` interactive borders) match `DESIGN_TOKENS.md` v0.3. However, `25` instances of `text-[11px]` and `1` of `text-[10px]` remain across `apps/web/src/` (including `workspace-shell.tsx` and `intelligence-workspace.tsx`), and Recharts single-series `<Bar>` uses per-`<Cell>` fills without non-color bar patterns or legend toggles (`DESIGN_TOKENS.md` §3.6). |
| **`M-01 (P0-D)`** | Complete multi-tenant org state isolation + mobile switcher (`PASS`) | **`FAIL`** | `WorkspaceShell` unmounts children while `isSwitchingOrg === true`, keys `<React.Fragment>` by org + epoch, renders `#mobile-org-switcher`, and all 16 workspace views use `AbortController` on effect mount. **Defect (`F-03`):** [provider.tsx:54](file:///d:/CallSync/apps/web/src/lib/organization-context/provider.tsx#L54) short-circuits `orgId === activeOrgRef.current` before bumping `switchSeqRef.current`, breaking rapid `A -> B -> A` switches; [workspace-shell.tsx:230-249](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx#L230-L249) `handleCrmSearch` lacks an `AbortController`/epoch check; and tests only cover `2/16` views. |

---

## 4. Actual Source Files & Line References Inspected

- **Auth & Refresh (`Section 4`):**
  - `apps/web/src/lib/auth/refresh.ts` (`L1-148`)
  - `apps/web/src/lib/api/server.ts` (`L1-252`)
  - `apps/web/src/lib/auth/cookies.ts` (`L1-137`)
  - `apps/web/src/app/api/auth/session-refresh/route.ts` (`L1-43`)
  - `apps/web/src/middleware.ts` (`L1-23`)
  - `apps/web/src/app/(workspace)/layout.tsx` (`L1-29`)
  - `apps/web/src/app/api/auth/logout/route.ts` (`L1-22`)
  - `apps/web/src/app/api/auth/change-password/route.ts` (`L1-34`)
  - `apps/web/src/app/api/auth/switch-organization/route.ts` (`L1-55`)
  - `apps/web/src/app/api/auth/me/route.ts` (`L1-23`)
  - `docs/architecture/CallSync_NextJS15_BFF_Refresh_Decision.md` (`L1-36`)
- **Proxy, CSRF, SSE, Headers (`Section 5`):**
  - `apps/web/src/lib/api/proxy-security.ts` (`L1-138`)
  - `apps/web/src/app/api/proxy/[...path]/route.ts` (`L1-218`)
  - `apps/web/src/app/api/events/stream/route.ts` (`L1-110`)
  - `apps/web/src/lib/auth/csrf.ts` (`L1-137`)
  - `apps/web/next.config.ts` (`L1-53`)
  - `apps/api/src/routes/events.py` (`L1-193`)
  - `backend/modules/workflow_jobs/application/service.py` (`L124-554`)
- **Contracts, Upload, Review, Governance (`Section 6`):**
  - `apps/web/src/lib/api/client.ts` (`L1-104`)
  - `apps/web/src/types/api.ts` (`L1-222`)
  - `apps/web/src/lib/permissions/index.ts` (`L1-26`)
  - `apps/web/src/features/recordings/upload.ts` (`L1-133`)
  - `apps/web/src/features/recordings/crm-link.ts` (`L1-57`)
  - `apps/web/src/features/intelligence/contracts.ts` (`L1-85`)
  - `apps/web/src/app/(workspace)/calls/recordings/page.tsx` (`L1-373`)
  - `apps/web/src/features/recordings/recording-detail-client.tsx` (`L1-260, L451-550`)
  - `apps/web/src/features/intelligence/intelligence-workspace.tsx` (`L61-260, L681-914`)
  - `apps/web/src/app/(workspace)/calls/jobs/page.tsx` (`L1-166`)
  - `contracts/api/v1/openapi.json` (`L836-860, L1184-1214, L1756-1786, L2311-2330, L2524-2537`)
  - `packages/api-contracts/src/generated/openapi.ts` (`L1468-1474, L1709-1715, L1801-1813, L2014-2100, L7859-8246`)
  - `backend/modules/recording/application/service.py` (`L326-620`), `backend/modules/review/application/service.py` (`L15-50`), `apps/api/src/routes/recordings.py` (`L253-263, L373-387`), `apps/api/src/routes/review.py` (`L182-198`)
- **Multi-Tenancy & All 16 Workspace Views (`Section 7`):**
  - `apps/web/src/lib/organization-context/provider.tsx` (`L1-140`)
  - `apps/web/src/components/shell/workspace-shell.tsx` (`L1-600`)
  - Workspace data views: `analytics-view.tsx` (`dashboard/page.tsx`, `analytics/page.tsx`), `entity-list-view.tsx` (`accounts`, `contacts`, `leads`), `entity-detail-view.tsx` (`accounts/[id]`, `contacts/[id]`, `leads/[id]`), `opportunity-detail-client.tsx`, `timeline-activities.tsx`, `opportunities/page.tsx`, `activities/page.tsx`, `tasks/page.tsx`, `merge/page.tsx`, `calls/recordings/page.tsx`, `calls/jobs/page.tsx`, `recording-detail-client.tsx`, `intelligence-workspace.tsx`, `settings/organization/page.tsx`, `settings/members/page.tsx`, `settings/audit/page.tsx`.
- **Design Tokens & Contrast (`Section 8`):**
  - `docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md` (`L1-234`)
  - `apps/web/src/styles/tokens.css` (`L1-257`)
  - `apps/web/src/components/ui/claim-badge.tsx` (`L1-157`), `data-state-badge.tsx` (`L1-80`), `badge.tsx` (`L1-36`), `button.tsx` (`L1-55`), `input.tsx` (`L1-64`), `table.tsx` (`L1-58`)
- **All 7 Test Suites (`Section 9`):**
  - `p0a-api-contracts.test.ts`, `p0b-bff-security.test.ts`, `p0c-design-tokens.test.ts`, `p0d-org-isolation.test.tsx`, `bff-and-workspace-nav.test.tsx`, `crm-link-and-guards.test.ts`, `data-state-and-claims.test.tsx`.

---

## 5. Verified Behavior (Supported by Code Evidence)

1. **RSC Cookie Safety (`S-01`):** `WorkspaceLayout` calls strictly read-only `getServerSessionState()`, `middleware.ts` passes `x-callsync-pathname`, and cookie mutation happens in `GET /api/auth/session-refresh` with `sanitizeInternalRedirectPath` blocking `//evil.com`, `https://`, and `/api/*`.
2. **Process-Local Coalescing & Revocation Cache (`S-02`):** Within one Node.js process, `refreshSessionSingleFlight` coalesces concurrent calls by `SHA-256(refreshToken)` via `inFlightRefreshes` and caches `401`/`403` revoked tokens in `knownRevokedTokens` (`60s` TTL, bounded `MAX_CACHE_ENTRIES=500`).
3. **Proxy & Upload Guardrails (`S-03`):** Generic proxy rejects `/auth/*`, `/events/*`, `..`, `%2e%2e`, `\`, invalid methods, and strips client `Cookie`/`Authorization`/`X-Organization-ID`; binary chunk handler enforces `10 MiB` (`10,485,760` bytes) streaming byte counting before full buffering, validates 64-hex `X-Chunk-SHA256`, refreshes safely before/on `401` (bounded single retry), and returns `503` JSON on fetch failure.
4. **SSE Event Listeners (`S-04`):** `WorkspaceShell` binds `EventSource.addEventListener` for the exact backend events emitted by `events.py` / `workflow_jobs`: `connected`, `recording.job_queued`, `recording.job_completed`, `recording.job_failed`, and removes listeners + closes on unmount/org switch.
5. **P0-A Review, Correction, Legal Hold, Candidate & Guard Fixes (`C-02`–`C-05`, `P-01`):** Exact field names, enum values, reason length checks (`3–240` for legal hold), `pending`-only candidate guard, and backend-aligned RBAC UI checks (`recordings:upload`, `recordings:delete`, `ai:review && crm:write`) are implemented.
6. **Design Tokens & Contrast (`D-01`):** Light and Dark palettes in `tokens.css` match `DESIGN_TOKENS.md` v0.3 hex values with zero green brand accents; independent sRGB calculations confirm Light (`6.25:1` primary button, `15.73:1` body, `5.39:1` muted/placeholder, `4.10:1` `--border-strong`, `>= 4.19:1` charts) and Dark (`8.58:1` primary button, `14.09:1` body, `6.07:1` placeholder, `3.80:1` `--border-strong`, `>= 7.14:1` charts) pass AA thresholds (inactive disabled text `4.13:1` light / `4.66:1` dark and disabled border `2.55:1` light / `3.16:1` dark match v0.3).

### Independent Static Checks Executed (Exit Codes Verified)

| Command | Exit Code | Observed Result |
|---|---:|---|
| `npm.cmd run typecheck:web` | `0` | Passed (`0` errors) |
| `npm.cmd --workspace=@callsync/api-contracts run typecheck` | `0` | Passed (`0` errors) |
| `npm.cmd run lint:web` | `0` | Passed (`0` errors) |
| `npm.cmd run test:web` | `0` | `7` files, `24` tests passed in `6.63s` (with `3` Recharts `width(0)/height(0)` stderr warnings in jsdom) |
| `npm.cmd run build:web` | `0` | `next build` (`Next.js 15.5.29`) built `18/18` static pages, `39` routes, Middleware `34.4 kB` |

---

## 6. Defects Found

1. **`F-01` (`High` — Incomplete Logout Token Revocation) — [logout/route.ts:11-20](file:///d:/CallSync/apps/web/src/app/api/auth/logout/route.ts#L11-L20):**
   `invalidateRefreshTokenCache(session.refreshToken)` executes on line `12` **before** `backendFetch("/auth/logout", { requireAuth: Boolean(session.accessToken) })` on lines `14–18`. If the 15-minute `accessToken` cookie has expired (`session.accessToken === null`), `requireAuth` is `false` (no bearer token sent), and if an expired bearer JWT triggers `401`, `backendFetch` sees the poisoned `knownRevokedTokens` entry and skips refresh. FastAPI returns `401` on `/auth/logout` and **never revokes the refresh token in PostgreSQL**, while the browser clears its cookies.
2. **`F-02` (`High` — Cross-Organization Cookie Revert via 5s Grace Cache) — [refresh.ts:88-92,133-136](file:///d:/CallSync/apps/web/src/lib/auth/refresh.ts#L88-L92) & [switch-organization/route.ts](file:///d:/CallSync/apps/web/src/app/api/auth/switch-organization/route.ts):**
   `recentlyRotatedCache` is keyed only by `SHA-256(refreshToken)` for `5000 ms` without checking `params.orgId === recent.result.activeOrgId` or invalidating on `POST /api/auth/switch-organization` (which keeps the same `refreshToken` while issuing an Org B `accessToken` and `callsync_org_id`). Any overlapping request using the same refresh token within 5s returns cached Org A tokens/org ID and writes `callsync_org_id = Org A` back to browser `Set-Cookie`.
3. **`F-03` (`Medium/High` — Rapid `A -> B -> A` Switch Bypass & Un-Aborted Shell Search) — [provider.tsx:52-55](file:///d:/CallSync/apps/web/src/lib/organization-context/provider.tsx#L52-L55) & [workspace-shell.tsx:230-249](file:///d:/CallSync/apps/web/src/components/shell/workspace-shell.tsx#L230-L249):**
   While switch `A -> B` is in flight, `activeOrgRef.current` remains `"A"`. Clicking `"A"` before B resolves hits `if (!orgId || orgId === activeOrgRef.current) return;` at line `54` **without** incrementing `switchSeqRef.current`; when B resolves, the UI switches to B instead of A. Additionally, `handleCrmSearch` in `WorkspaceShell` passes no `AbortSignal` and performs no epoch check, allowing an in-flight `crm/search` from Org A to populate state after `orgSwitchEpoch` increments.
4. **`F-04` (`Medium` — Intentional Re-Upload Collision & Upfront Buffering in `C-01`) — [upload.ts:92-96](file:///d:/CallSync/apps/web/src/features/recordings/upload.ts#L92-L96) & [recordings/page.tsx:106-148](file:///d:/CallSync/apps/web/src/app/%28workspace%29/calls/recordings/page.tsx#L106-L148):**
   `buildClientUploadId(sha256, orgId)` derives `web-${cleanOrg}-${cleanSha}` strictly deterministically. Against [service.py:370-383](file:///d:/CallSync/backend/modules/recording/application/service.py#L370-L383), `initiate_upload` matches `Recording.client_upload_id` across **all** recordings including `deleted` and `completed`/`expired` rows (unlike the SHA-256 check at line `389`). Intentionally re-uploading an identical previously deleted or expired audio file returns the old completed/expired session and fails at chunk upload with `409 Conflict`. Furthermore, `recordings/page.tsx:106` buffers up to `100 MiB` via `await file.arrayBuffer()` and always loops from chunk `0` with no cross-reload session recovery.
5. **`F-05` (`Low/Medium` — Residual `< 12px` Metadata Typography & Single-Series Chart Cues) — `apps/web/src/`:**
   `25` instances of `text-[11px]` and `1` instance of `text-[10px]` remain across `workspace-shell.tsx` (`L334, 344, 481, 509, 513`), `intelligence-workspace.tsx` (`L431, 481, 553, 564, 575, 632, 661`), `opportunities/page.tsx`, `recordings/page.tsx`, `jobs/page.tsx`, `(auth)/layout.tsx`, and detail pages. Recharts charts (`analytics-view.tsx:387-466`) differentiate bars inside a single `<Bar>` series by `<Cell>` color fill without distinct bar pattern/texture cues or interactive legend toggles (`DESIGN_TOKENS.md` §3.6).
6. **`F-06` (`Low` — Secondary BFF Edge Cases):**
   - `session-refresh/route.ts:32-38` clears cookies and redirects to `/sign-in` on transient `503` backend outages (`!refreshed.revokedOrInvalid`) rather than distinguishing transient `503` from `401/403` revocation.
   - `applySessionCookiesToResponse` (`cookies.ts:103`) leaves stale `callsync_org_id` intact if `tokens.activeOrgId` is `null`.
   - `change-password/route.ts:11-20` calls `invalidateRefreshTokenCache(session.refreshToken)` on the pre-call cookie rather than `res.refreshedTokens?.refreshToken` if `backendFetch` rotated during the request (mitigated by backend `auth_epoch` revocation).
   - `csrf.ts` permits mutating requests when **both** `Origin` and `Referer` headers are absent (relying solely on `SameSite=Lax` when `Sec-Fetch-Site` is omitted). `next.config.ts` retains `script-src 'self' 'unsafe-inline'`.

---

## 7. False or Unsupported Claims in Remediation Report

| Claim in `CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md` | Reality Observed in Source Code |
|---|---|
| "`D-01 / M-03 / L-05` ... upgraded `DataTable` and sidebar group headers to `12px` sentence case" & listed overall as **`PASS`** | Only `DataTable` and sidebar group headers were updated; **26 micro-text violations** (`25x text-[11px]`, `1x text-[10px]`) remain in `workspace-shell.tsx`, `intelligence-workspace.tsx`, `opportunities/page.tsx`, `recordings/page.tsx`, `jobs/page.tsx`, etc. |
| "Added `AbortController` signal cancellation and explicit state clearing ... **across all 16 workspace views/hooks**" (`P0-D PASS`) | Initial/switch `useEffect` loaders use `AbortController`, **but** post-mutation reloads, `loadAudioUrl` / `fetchPlaybackUrl`, and `WorkspaceShell.handleCrmSearch` do not pass `AbortSignal` or verify `orgSwitchEpoch`, `provider.tsx:54` breaks `A -> B -> A` races, and `p0d-org-isolation.test.tsx` tests only `2` of the `16` views. |
| "`C-01` ... deterministic org+SHA256 `client_upload_id` ... (`PASS`)" | Does not support **intentional re-upload** of deleted/expired files against `backend/modules/recording/application/service.py:371-383` (triggers permanent `409 Conflict`). |
| "`S-05` ... `logout` & `change-password` immediately invalidate the token hash ... (`PASS`)" | `logout/route.ts:12` poisons `knownRevokedTokens` *before* calling `/auth/logout`, causing DB revocation to fail on expired access tokens. |
| "`M-04` ... JSON mutations require explicit `ApiSchemas["...Request"]` (`PASS`)" | Generated `openapi.ts` widens `review_status`, `target_category`, `decision` to `string`; type safety only holds insofar as callers use helper builders (and `jobs/page.tsx:63` replay / archive calls still omit body type checking cleanly only when bodyless). |

---

## 8. Test-Quality Assessment

- **Unit & Contract Tests (`p0a-api-contracts.test.ts`, `crm-link-and-guards.test.ts`, `p0c-design-tokens.test.ts`):** High value for schema/constant verification (not source-string regexes); actually exercise builder functions against parsed `contracts/api/v1/openapi.json` and recompute sRGB contrast ratios from `tokens.css`. *Gap:* `p0a` tests builder helpers in isolation rather than rendered `RecordingsListPage` / `RecordingDetailClient` / `IntelligenceWorkspace` / `ProcessingJobsPage` form submits, and never tests intentional re-upload after deletion (`F-04`).
- **BFF Security Tests (`p0b-bff-security.test.ts`):** Genuine unit tests using `NextRequest` and `fetch` mocks. *Gaps:* Mocks `next/headers` cleanly instead of testing live `ReadonlyRequestCookiesError` in Next.js runtime; misses `logout` with expired access token (`F-01`), `recentlyRotatedCache` after `switch-organization` (`F-02`), double-encoded `%252e%252e`, missing-Origin+Referer fallback, and multi-process Node execution (`NOT APPLICABLE` via TDD §3.1 — single-process only).
- **Component & Isolation Tests (`p0d-org-isolation.test.tsx`, `bff-and-workspace-nav.test.tsx`, `data-state-and-claims.test.tsx`):** `p0d` genuinely tests asynchronous out-of-order `switchOrganization` (`B` then `C` with delayed `Org A` & `Org B` resolution) plus `403` and network failures. *Gaps:* Covers **only 2 of 16 workspace views** (`AnalyticsWorkspaceView` and `OpportunitiesPage`). **Unverified by tests:** `entity-list-view.tsx`, `entity-detail-view.tsx`, `opportunity-detail-client.tsx`, `timeline-activities.tsx`, `activities/page.tsx`, `tasks/page.tsx`, `merge/page.tsx`, `calls/recordings/page.tsx`, `calls/jobs/page.tsx`, `recording-detail-client.tsx`, `intelligence-workspace.tsx`, `settings/organization/page.tsx`, `settings/members/page.tsx`, `settings/audit/page.tsx` — and does not test `A -> B -> A` (`F-03`) or `WorkspaceShell` in-flight `handleCrmSearch` across org switches.

---

## 9. Security & Multi-Tenant Risk Assessment

- **Process-Local Guarantees (Verified):** Single-flight refresh coalescing per Node.js worker (`inFlightRefreshes`), `60s` revoked-token memory cache, proxy path allowlisting/traversal rejection, streaming `10 MiB` chunk limit, and `WorkspaceShell` child unmounting while `isSwitchingOrg === true`.
- **Multi-Instance Serverless Limitations:** On horizontally scaled Next.js serverless isolates (e.g., Vercel), `inFlightRefreshes`, `recentlyRotatedCache`, and `knownRevokedTokens` are isolated per process/isolate. Concurrent requests landing on two different isolates with an expired access token will still race against `/api/v1/auth/refresh` and rely on FastAPI's database refresh-token reuse detection (`token_family` revocation -> fail closed to `/sign-in`).
- **Authoritative Backend Isolation:** Tenant scoping and RBAC permissions (`require_perm`, `TenantQueryGuard`, `verify_subscriber_active`, `authorize_and_filter_sse_event`) remain strictly enforced on FastAPI regardless of client state, preventing server-side cross-tenant data leakage even when UI defects `F-02` or `F-03` revert client `org_id` cookies/state back to Org A. However, `F-01` (unrevoked DB refresh token after logout with expired JWT) and `F-02` (UI/cookie snapback to prior org) are actionable client/session security defects requiring remediation before Phase 9.

---

## 10. Unverified Live Integration Dependencies (`BLOCKED`)

1. **FastAPI Backend (`127.0.0.1:8000`):** Closed / not running during audit (`PORT_8000_OPEN=False`). Live `session-refresh`, `logout`, `change-password`, `upload-sessions`, and RBAC `401/403` roundtrips are unverified (`BLOCKED`).
2. **Redis (`127.0.0.1:6379`) & Celery Workers:** Closed / not running (`PORT_6379_OPEN=False`). Live Pub/Sub delivery through `/api/events/stream` to `WorkspaceShell` `EventSource` is unverified (`BLOCKED`).
3. **Dedicated Supabase Dev DB & Storage:** `apps/web/.env.local` is absent (`Test-Path` -> `False`); end-to-end DB persistence, signed URL audio playback (`media-src`), and storage chunk assembly remain `BLOCKED`.
4. **Phase 9 Browser & Accessibility QA:** Live Chromium rendering of focus rings, dark-theme chart tooltips, reduced-motion behavior, mobile drawer contrast, and CSP enforcement remains `BLOCKED`.

---

## 11. Recommended Next Actions

1. Fix **`F-01`** in `apps/web/src/app/api/auth/logout/route.ts`: call `backendFetch("/auth/logout", ...)` *before* `invalidateRefreshTokenCache(session.refreshToken)` (allowing `backendFetch` to refresh once if the short-lived access token expired, or pass a valid bearer), then poison cache and clear cookies; add an expired-access-token logout test.
2. Fix **`F-02`** in `apps/web/src/lib/auth/refresh.ts` + `switch-organization/route.ts`: include `orgId` matching in `recentlyRotatedCache` hits and invalidate `recentlyRotatedCache` entries for the active refresh token whenever `switch-organization` updates `callsync_org_id` / `access_token`.
3. Fix **`F-03`** in `apps/web/src/lib/organization-context/provider.tsx` & `workspace-shell.tsx`: compare against an active in-flight target ref (not just settled `activeOrgRef.current`) so rapid `A -> B -> A` bumps `switchSeqRef.current` and cancels `B`, and add `AbortController` + epoch guard to `WorkspaceShell.handleCrmSearch` plus isolation tests across remaining CRM/recording/settings views.
4. Fix **`F-04`** in `apps/web/src/features/recordings/upload.ts`: include a stable per-selection upload attempt suffix (stored alongside the selected `File` instance or `sessionStorage` while uploading, and reset on explicit new upload / `409` from deleted/expired prior uploads) so retry idempotency holds while intentional re-upload after deletion/expiry is never blocked.
5. Clean up **`F-05` / `F-06`**: upgrade remaining `text-[11px]` / `text-[10px]` labels to `>= 12px` (`text-xs`), improve `session-refresh` handling of transient `503` vs `401/403`, clear `callsync_org_id` in `applySessionCookiesToResponse` when `null`, and invalidate `res.refreshedTokens?.refreshToken` in `change-password`.
6. After P0 re-remediation passes code-level re-verification, boot dedicated Supabase Dev + WSL2/local Redis + FastAPI + Celery + Next.js (`apps/web/.env.local`) for live integration testing and Phase 9 browser accessibility QA.
