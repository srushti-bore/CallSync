# CALLSYNC — STEP 4 P0 CRITICAL REMEDIATION MASTER PROMPT

## ROLE

Act as a Principal Full-Stack Architect, Next.js 15 Specialist, Application Security Engineer, API Integration Engineer, Multi-Tenant SaaS Security Specialist, and Senior QA Engineer.

You are working on CallSync, a multi-tenant Universal CRM + AI Call Intelligence SaaS platform.

Your task is to remediate the P0 findings identified in:

`CALLSYNC_STEP4_POST_IMPLEMENTATION_AUDIT_REPORT.md`

The previous audit verdict was FAIL.

This is a controlled remediation task. Fix the existing implementation. Do not rebuild the application.

---

# 1. AUTHORITATIVE PROJECT BASELINES

Before modifying anything, read:

- `AGENTS.md`
- `docs/CallSync_PRD.md`
- `docs/CallSync_SRS_Consolidated_Final.md`
- `docs/architecture/CallSync_TDD_v0.1.md`
- Relevant ADRs
- `contracts/api/v1/openapi.json`
- `docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md`
- `docs/CallSync_Design_Reference_Package/WCAG_CONTRAST_REPORT.md`
- `docs/CallSync_Design_Reference_Package/IMPLEMENTATION_PLAN.md`
- `CALLSYNC_STEP4_POST_IMPLEMENTATION_AUDIT_REPORT.md`

PRD is authoritative for product scope and priorities.
SRS translates product requirements into system behavior.
TDD and ADRs govern architecture and technical decisions.
OpenAPI is authoritative for backend request and response contracts.
DESIGN_TOKENS.md v0.3 is authoritative for visual tokens.

Preserve all existing user-authored changes, especially `AGENTS.md`.

---

# 2. EXECUTION RULES

1. Inspect the existing implementation before editing.
2. Record the current Git status and target commit.
3. Do not discard uncommitted user changes.
4. Work only on identified remediation findings.
5. Make small, focused changes.
6. Add regression tests alongside fixes.
7. Run relevant tests after each remediation workstream.
8. Do not claim a fix passes without actual test evidence.
9. Do not suppress errors to make tests pass.
10. Do not silently alter approved product or architecture decisions.

Use the installed Next.js documentation available in the project's dependencies to verify Next.js 15 runtime semantics.

Do not assume Next.js middleware/proxy cookie mutation or Server Component behavior. Verify the actual version-specific supported behavior before choosing the refresh design.

---

# 3. SCOPE — P0-A: API CONTRACT CORRECTNESS

Resolve findings:

- C-01
- C-02
- C-03
- C-04
- C-05
- P-01
- M-04

## 3.1 Strong OpenAPI request typing

Generated OpenAPI types already exist in:

`packages/api-contracts/src/generated/openapi.ts`

Make the frontend mutation requests use the actual generated request schemas.

Do not use `body?: unknown` for known API mutation endpoints.

Use centralized typed request helpers where appropriate.

Every relevant mutation must be checked against the actual OpenAPI schema and backend route implementation.

Do not manually invent alternate payload types.

## 3.2 C-01 — Manual audio upload

File:

`apps/web/src/app/(workspace)/calls/recordings/page.tsx`

Correct `POST /api/v1/recordings/upload-sessions`.

Backend requires:

- `client_upload_id`
- `filename`
- Valid `duration_ms` with minimum 1

Correct the frontend payload and upload-session workflow.

Requirements:

- Generate or reuse the correct client upload identifier according to the existing idempotency design.
- Use the exact backend field names.
- Do not send zero duration when the schema requires a positive value.
- Provide safe MIME fallback behavior.
- Do not falsely identify unsupported file formats as valid audio.
- Preserve manual file selection/import behavior.
- Preserve chunked SHA-256 upload behavior.
- Validate file metadata and upload size.
- Preserve retry and resumable-upload semantics.

Do not introduce automatic call recording or microphone recording.

## 3.3 C-02 — AI review completion

File:

`apps/web/src/features/intelligence/intelligence-workspace.tsx`

Correct:

`POST /recordings/{id}/review`

Backend requires:

`review_status`

Allowed values:

- `approved`
- `corrected`
- `rejected_insufficient_evidence`

Remove unsupported `needs_follow_up`.

Keep reviewer notes only if supported by the actual schema.

Preserve immutable AI output and human review provenance.

## 3.4 C-03 — Human corrections

Correct:

`POST /recordings/{id}/corrections`

Backend-supported target category:

`extracted_field`

Fix incorrect pluralization and remove unsupported `sentiment_signal`.

Inspect the actual backend enum and schema before defining any correction UI options.

Preserve original AI output separately from human corrections.

Do not introduce unsupported AI categories.

## 3.5 C-04 — Recording legal hold

File:

`apps/web/src/features/recordings/recording-detail-client.tsx`

Correct:

`PUT /recordings/{id}/legal-hold`

Backend requires:

- `legal_hold`
- `reason` with minimum length 3

Requirements:

- Provide a clear reason input when changing legal hold.
- Validate it before submission.
- Require the actual `recordings:delete` permission.
- Do not grant access merely because the user has `org:update`.
- Display meaningful API errors.
- Preserve existing legal-hold governance behavior.

## 3.6 C-05 — Match candidate review

Correct:

`POST /recordings/{id}/match-candidates/{candidate_id}/review`

Backend accepts:

- `select`
- `reject`

Replace unsupported values:

- `selected`
- `rejected`

Preserve D-02: only pending candidates may be reviewed.

## 3.7 P-01 — Permission guards

Correct UI permission checks:

- Job replay requires `recordings:upload`.
- Suggested task acceptance requires both `ai:review` and `crm:write`.

The frontend guard is supplementary.

Backend authorization remains authoritative.

Do not bypass or weaken backend permission enforcement.

## 3.8 Contract regression tests

Add tests that verify the exact request body keys and enum values for all five affected operations.

Where practical, derive test validation directly from generated OpenAPI request schemas.

The tests must fail if a developer later reintroduces incorrect field names or enum values.

---

# 4. SCOPE — P0-B: BFF AUTHENTICATION AND SECURITY

Resolve:

- S-01
- S-02
- S-03
- S-04
- S-05

This is the highest-risk workstream.

Do not use a quick workaround.

## 4.1 S-01 — Next.js 15 Server Component cookie mutation

Inspect:

- `apps/web/src/lib/api/server.ts`
- `apps/web/src/lib/auth/cookies.ts`
- `apps/web/src/app/(workspace)/layout.tsx`
- All authentication Route Handlers.

Problem:

The current Server Component refresh flow attempts to mutate cookies during rendering. Next.js 15 does not permit this.

Design a supported refresh architecture.

Requirements:

- Cookie mutations must occur in a context where Next.js permits them.
- Server Components must not attempt direct cookie mutation.
- A rotated refresh token must never be discarded.
- A revoked refresh token must never remain usable in the browser.
- Failed refresh must lead to controlled session invalidation.
- SSR must not crash because cookie mutation was attempted in a read-only context.
- Preserve backend refresh-token rotation and revocation semantics.

Evaluate the appropriate supported Next.js 15 approach using the installed framework documentation.

Possible approaches may involve a Route Handler, middleware/proxy request flow, or a controlled client/server refresh mechanism.

Choose only after verifying the actual runtime semantics and deployment constraints.

Document the selected architecture and trade-offs.

## 4.2 S-02 — Concurrent refresh-token race

The backend detects refresh-token reuse and can revoke the entire token family.

Prevent concurrent requests from attempting to rotate the same refresh token independently.

Requirements:

- Use a single-flight refresh strategy.
- Account for multiple simultaneous requests.
- Account for multiple server instances if the deployment architecture requires distributed coordination.
- Do not assume an in-memory mutex solves cross-instance concurrency.
- Preserve refresh-token rotation.
- Do not disable backend reuse detection.
- Do not retry a token already known to be revoked.
- Handle expired, revoked and invalid sessions safely.

Tests must cover concurrent refresh requests and token rotation behavior.

Document any concurrency guarantees that depend on the deployment topology.

## 4.3 S-03 — Harden BFF proxy and binary uploads

File:

`apps/web/src/app/api/proxy/[...path]/route.ts`

Requirements:

- Validate path segments.
- Reject `..` traversal.
- Reject encoded traversal such as `%2e%2e`.
- Reject backslashes and malformed path segments.
- Restrict forwarding to explicitly allowed API prefixes.
- Prevent generic proxy access to backend authentication endpoints.
- Validate HTTP methods.
- Prevent open proxy behavior.
- Avoid forwarding sensitive or inappropriate headers.
- Add request-size enforcement before buffering binary bodies.
- Add controlled error handling around upstream fetches.
- Preserve legitimate binary upload behavior.
- Ensure authentication refresh is supported safely for chunk uploads.
- Do not silently retry non-idempotent operations unless safe retry semantics are established.

The request-size limit must be compatible with the actual recording chunk contract and deployment limits.

Do not invent an arbitrary limit without checking the upload architecture.

Protect against excessive memory consumption.

## 4.4 SSE authentication and reliability

File:

`apps/web/src/app/api/events/stream/route.ts`

Requirements:

- Handle expired access tokens using the approved refresh architecture.
- Validate the session before opening the upstream stream.
- Handle upstream connection errors.
- Preserve streaming behavior.
- Preserve cancellation and client disconnect handling.
- Avoid buffering the complete event stream.
- Set correct SSE response headers.
- Ensure revoked sessions cannot keep receiving protected events.

## 4.5 S-04 — Named SSE events

File:

`apps/web/src/components/shell/workspace-shell.tsx`

Inspect actual backend event names in:

`apps/api/src/routes/events.py`

Use explicit `EventSource.addEventListener()` handlers for the named events emitted by the backend.

Do not assume `source.onmessage` receives named events.

Verify:
- `connected`
- Actual recording events.
- Actual job events.
- Other currently supported backend event types.

Do not invent event names.

Keep the notification inbox deferred.

The SSE connection remains an ephemeral status indicator, not a persisted notification system.

## 4.6 S-05 — Additional security hardening

Implement:

- Session cookie cleanup after successful password change.
- Controlled redirect or reauthentication after password change.
- Appropriate Origin validation for mutating BFF requests.
- Appropriate Sec-Fetch-Site validation as defense in depth.
- CSRF protection compatible with the existing authentication design.
- Security response headers in `next.config.ts`.

Evaluate and configure as appropriate:

- Content-Security-Policy
- X-Frame-Options
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy where appropriate

Do not break Next.js scripts, styles, fonts, image rendering, or legitimate API requests with an over-restrictive CSP.

Test the actual application behavior.

Do not expose secrets in headers, HTML or logs.

---

# 5. SCOPE — P0-C: DESIGN TOKEN COMPLIANCE

Resolve:

- D-01
- Related M-03 issues
- Related L-05 typography drift

Authoritative source:

`docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md` v0.3

Files include:

- `apps/web/src/styles/tokens.css`
- `apps/web/src/components/ui/claim-badge.tsx`
- `apps/web/src/components/ui/data-state-badge.tsx`
- Chart components
- Shared table and shell components.

## 5.1 Token alignment

Replace implementation-specific colors with the exact approved v0.3 values.

Pay special attention to:

Light:
- Brand primary: `#6554A4`
- Strong border: `#767E89`
- Canvas: `#F4F7F9`
- Primary text: `#20232A`

Dark:
- Brand primary: `#C4B8F0`
- Strong border: `#777D89`
- Canvas: `#171920`
- Primary text: `#F3F2F7`

Also align:
- Chart series 1–5.
- AI claim tokens.
- AI signal tokens.
- Data-state badge tokens.
- Placeholder and disabled text.
- Focus indicators.
- Borders and surfaces.

Do not create a competing token system.

Do not introduce green brand/decorative accents.

Semantic status colors remain permitted.

## 5.2 Claim badge alignment

Align `claim-badge.tsx` with the approved v0.3 claim token categories.

Requirements:

- Correct semantic category-to-token mapping.
- Required light and dark borders.
- Correct foreground/background contrast.
- Correct terminology.
- No unsupported claim categories.
- Preserve the distinction between AI-generated claims and human corrections.

## 5.3 Charts and typography

Improve Recharts accessibility:

- Accessible chart labels.
- Legends where relevant.
- Clear value representation.
- Dark-theme tooltip styling.
- Distinguishable series.
- Non-color cues where appropriate.

Align text sizing and case with the design system.

Avoid 11px uppercase metadata when the approved design system calls for 12px minimum metadata where practical and sentence case.

## 5.4 Contrast verification

Recalculate all changed foreground/background and applicable non-text component contrast ratios.

Use the approved WCAG_CONTRAST_REPORT.md requirements.

Do not reuse previous ratios without recalculation.

Add or update a verification report with exact values and pass/fail results.

Do not claim browser-tested accessibility at this stage.

---

# 6. SCOPE — P0-D: MULTI-TENANT ORGANIZATION STATE ISOLATION

Escalate finding M-01 to P0.

Files include:

- `apps/web/src/lib/organization-context/provider.tsx`
- `apps/web/src/components/shell/workspace-shell.tsx`
- CRM feature components.
- Analytics components.
- Opportunities pages.
- Any client-side cached data layer.

## Requirements

When the active organization changes:

1. Immediately invalidate or hide previous organization data.
2. Reset organization-specific local state.
3. Reset selected pipeline IDs.
4. Invalidate organization-scoped cached queries.
5. Cancel or ignore in-flight requests associated with the previous organization.
6. Re-fetch data using the newly authorized organization context.
7. Handle 401, 403 and network errors without displaying stale data.
8. Prevent old organization data from being briefly rendered during the transition.
9. Verify that server-side organization authorization remains authoritative.
10. Ensure the organization switcher remains accessible in mobile navigation.

Do not rely only on a client-supplied organization ID.

The backend must continue to validate organization membership and authorization.

## Security regression tests

Test:

- Organization A to Organization B.
- Organization B denies permission.
- Network error during switch.
- Rapid consecutive switches.
- In-flight old-organization requests.
- Selected pipeline from old organization.
- Previously loaded CRM and analytics state.

A previous organization's data must never remain visible as if it belonged to the newly selected organization.

---

# 7. IMPLEMENTATION ORDER

Work in this exact sequence:

### Stage A — Baseline and design review

- Record Git status.
- Confirm current target commit.
- Read authoritative documents.
- Inspect existing implementation.
- Identify any user changes that must be preserved.

### Stage B — P0-A API contract fixes

Fix C-01 through C-05, P-01 and M-04.

Add contract regression tests.

Run typecheck, lint and relevant tests.

### Stage C — P0-B Authentication and BFF security

Resolve S-01 through S-05.

Document the selected refresh architecture.

Add security and concurrency regression tests.

Run relevant tests.

### Stage D — P0-C Design tokens

Resolve D-01.

Update visual tokens and components.

Recalculate contrast ratios.

Run typecheck, lint, tests and build.

### Stage E — P0-D Multi-tenant isolation

Resolve M-01.

Add organization-switch regression tests.

Run relevant tests.

### Stage F — Full P0 regression

Run:

- `npm.cmd run typecheck:web`
- `npm.cmd --workspace=@callsync/api-contracts run typecheck`
- `npm.cmd run lint:web`
- `npm.cmd run test:web`
- `npm.cmd run build:web`

Run any additional security and contract tests added during remediation.

Do not claim completion if any required check fails.

---

# 8. REQUIRED DELIVERABLES

Create:

`CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md`

Include:

1. Executive summary.
2. Original findings and their resolution status.
3. Files modified.
4. API contract fixes with exact payload changes.
5. Authentication architecture decision and rationale.
6. Refresh-token concurrency design.
7. Proxy and SSE hardening.
8. Security header and CSRF changes.
9. Design token alignment.
10. Recalculated contrast results.
11. Organization isolation changes.
12. New automated tests.
13. Exact test commands and exit codes.
14. Remaining risks.
15. Final P0 verdict.

For each finding include:

- Finding ID.
- Original severity.
- Affected file.
- Root cause.
- Implemented correction.
- Regression test.
- Verification result.

Also create or update an implementation decision record for the chosen Next.js 15 refresh architecture if it introduces a meaningful architectural decision.

Do not modify existing ADRs without documenting the proposed change and obtaining the necessary approval.

---

# 9. STRICT PROHIBITIONS

Do not:

- Modify FastAPI backend source code.
- Change OpenAPI backend contracts.
- Modify database schemas or migrations.
- Change authentication backend token-reuse detection.
- Disable tenant isolation.
- Disable RBAC.
- Weaken file upload validation.
- Remove legal hold requirements.
- Introduce automatic call recording.
- Implement V-04 deferred features.
- Add Catalog & Inventory.
- Start Android implementation.
- Redesign the landing hero.
- Replace Geist.
- Introduce green brand accents.
- Install unnecessary dependencies.
- Modify AGENTS.md.
- Delete existing user files.
- Commit or push changes.

Redis and Celery must remain local for local development.

The local development database must remain the dedicated Supabase Dev project. Never use the production database for development.

---

# 10. STOP CONDITIONS

If a fix requires a backend change, database migration, architecture change, new security dependency, or product decision:

1. Stop that specific change.
2. Document the dependency.
3. Explain why the existing contract is insufficient.
4. Propose the smallest safe solution.
5. Continue with independent frontend fixes only if they remain safe.

Do not invent a backend workaround.

Do not claim a finding is resolved when its actual behavior remains unverified.

---

# 11. FINAL VERDICT

Choose exactly one:

**PASS**
All P0 findings are fixed and regression tests pass.

**PASS WITH CONDITIONS**
All critical P0 defects are addressed, but clearly documented verification dependencies remain.

**FAIL**
Any P0 security, contract, design or tenant-isolation defect remains.

Passing P0 does not automatically authorize Phase 9.

Live FastAPI, Redis, Celery and Supabase Dev integration must still be verified before browser QA.

---

# 12. FINAL RESPONSE

Report:

1. P0 verdict.
2. Number of findings resolved.
3. Findings still open.
4. Files modified.
5. Security improvements.
6. API contract improvements.
7. Design token compliance.
8. Multi-tenant isolation results.
9. Test results with exact exit codes.
10. Report file location.
11. Confirmation backend and Android were untouched.
12. Confirmation no commits or pushes were made.

Stop after completing P0 remediation and wait for Product Owner review.

STEP 4 REMAINS OPEN UNTIL ALL REMAINING GATES PASS.
