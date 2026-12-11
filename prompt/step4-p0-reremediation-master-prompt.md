# CALLSYNC — STEP 4 P0 RE-REMEDIATION MASTER PROMPT

## 1. Role

Act as a Senior Staff Full-Stack Engineer, Application Security Engineer, Next.js Architect, and Multi-Tenant SaaS Specialist.

Your task is to remediate the independently verified defects F-01 through F-06 identified in:

`docs/reports/CALLSYNC_STEP4_P0_CODE_LEVEL_VERIFICATION_REPORT.md`

Also address the partial OpenAPI TypeScript request typing issue M-04.

This is a controlled remediation of existing code. Do not rewrite the frontend.

## 2. Source-of-truth documents

Use these documents in order:

1. `SalesLoop_PRD_v1.2_Final.md` / current CallSync PRD — product scope and priorities.
2. Current authoritative SRS — system behavior.
3. `CallSync_TDD_v0.1.md` and applicable ADRs — architecture.
4. `contracts/api/v1/openapi.json` — backend API contract.
5. `DESIGN_TOKENS.md` v0.3 — approved design baseline.
6. `CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md` — previous remediation claims.
7. `CALLSYNC_STEP4_P0_CODE_LEVEL_VERIFICATION_REPORT.md` — independent findings and evidence.

If any authoritative document is missing or conflicting, report the discrepancy. Do not invent a resolution.

## 3. Absolute execution restrictions

- Preserve all existing uncommitted remediation work.
- Do not reset, clean, stash, checkout, or overwrite existing work.
- Do not commit, push, or amend commits.
- Do not modify `backend/`, `apps/api/`, `apps/worker/`, database schemas/migrations, `contracts/`, `apps/android/`, or `AGENTS.md`.
- Do not modify the approved design token source.
- Do not disable backend refresh-token reuse detection.
- Do not introduce direct frontend-to-Redis connectivity.
- Do not change the local/production Supabase separation.
- Do not introduce V-04 deferred capabilities.
- Do not change the landing hero.
- Do not install dependencies unless an essential dependency is missing and separately approved.
- Do not expose secrets in reports or terminal output.
- No production database or credentials may be used.
- No commit or push without explicit Product Owner authorization.

Only modify `apps/web/` and create the requested reports.

If a backend or contract change is genuinely required, STOP that specific workstream and document the blocker. Do not silently change the backend.

## 4. Stage 0 — Establish baseline

Before changing code:

1. Inspect branch, HEAD, working tree and untracked files.
2. Confirm the previous P0 remediation is present.
3. Record the current test/typecheck/lint/build baseline.
4. Inspect the exact current source code and both audit reports.
5. Preserve all pre-existing changes.

Create a work plan mapping each finding to source files, root cause, correction, and regression tests.

Do not proceed with a destructive operation.

## 5. P0-R1 — Authentication and refresh correctness

### F-01: Logout token revocation

Inspect:

- `apps/web/src/app/api/auth/logout/route.ts`
- `apps/web/src/lib/auth/refresh.ts`
- `apps/web/src/lib/api/server.ts`
- `apps/web/src/lib/auth/cookies.ts`

Correct the lifecycle so that backend refresh-token revocation is attempted before local cache invalidation prevents a legitimate refresh.

Requirements:

- Handle an expired or missing access token.
- Allow the existing supported refresh mechanism to obtain a valid access token when necessary.
- Revoke the backend session successfully.
- Only then invalidate the appropriate local cache entries and clear browser cookies.
- Handle backend failure explicitly.
- Do not claim logout succeeded if backend revocation failed.
- Ensure local cookies are not retained indefinitely after a failed logout.
- Do not log tokens or secrets.

Add tests for:
1. Valid access token logout.
2. Expired access token logout.
3. Missing access token with valid refresh token.
4. Already revoked refresh token.
5. Backend unavailable.
6. Repeated logout.
7. Cache invalidation ordering.

### F-02: Organization-aware recently rotated refresh cache

Inspect:

- `apps/web/src/lib/auth/refresh.ts`
- `apps/web/src/app/api/auth/switch-organization/route.ts`
- Session cookie utilities.
- All code that calls `refreshSessionSingleFlight`.

Correct the cache so a recently rotated token result cannot overwrite a newer organization session.

Requirements:

- Cache reuse must validate the requested organization context.
- Organization switching must invalidate or supersede incompatible cached results.
- Prevent stale refresh responses from writing old organization cookies.
- Account for overlapping refresh and organization-switch requests.
- Preserve the backend's token-family reuse detection.
- Do not claim cross-instance coordination when the implementation is process-local.
- If the existing architecture cannot guarantee a safe result, fail safely and document the limitation.

Add regression tests for:
1. Org A refresh followed by Org B switch.
2. Overlapping Org A refresh and Org B switch.
3. Cached Org A refresh result requested after switching to B.
4. Concurrent refreshes in the same organization.
5. Logout during an in-flight refresh.
6. Password change during an in-flight refresh.
7. Stale Set-Cookie response ordering.

### F-06 authentication edge cases

Address:

- Distinguish transient backend 503 failures from invalid/revoked refresh tokens.
- Preserve valid cookies during transient outages where safe.
- Clear stale `callsync_org_id` when no active organization exists.
- Invalidate the correct newly rotated refresh token after password change.
- Review CSRF handling when both Origin and Referer are absent.
- Review production CSP and avoid unsafe inline scripts where compatible with the actual Next.js architecture.

Do not silently weaken CSRF protection or security headers to make the UI work.

Add tests for every corrected branch.

## 6. P0-R2 — Organization isolation

### F-03: Rapid A → B → A race

Inspect:

- `apps/web/src/lib/organization-context/provider.tsx`
- `apps/web/src/components/shell/workspace-shell.tsx`
- Organization switch route.
- All 16 workspace views/hooks.

Correct organization switching so the most recent user intent wins, not merely the last settled organization.

Requirements:

- Track the latest requested organization independently of the active organization.
- A → B → A must resolve to A.
- Superseded responses must never update active state.
- Abort old requests where possible.
- Validate request epochs before accepting asynchronous responses.
- Immediately hide old organization data during switching.
- Clear stale dependent state.
- Preserve safe error handling for 401, 403 and network failures.
- Ensure mobile and desktop use the same organization-switch behavior.

### CRM search

Add AbortController and organization epoch validation to `WorkspaceShell.handleCrmSearch`.

A response initiated under Org A must never populate search results after switching to Org B.

### Coverage

Inspect all 16 workspace views listed in the independent audit.

Do not claim all 16 are tested merely because they use a shared hook.

Add meaningful tests for:
- A → B.
- A → B → A.
- Rapid A → B → C.
- Delayed old-organization response.
- 403 and network failure.
- Search response arriving after switch.
- Post-mutation reload after switch.
- Audio/playback URL loading after switch.
- Settings pages and recording pages.
- Mobile organization switching.

Prefer reusable test utilities where appropriate.

Do not overengineer or rewrite every component.

## 7. P0-R3 — Recording upload reliability

### F-04: Idempotency versus intentional re-upload

Inspect:

- `apps/web/src/features/recordings/upload.ts`
- `apps/web/src/app/(workspace)/calls/recordings/page.tsx`
- Existing backend upload behavior read-only.
- OpenAPI upload contract.

Preserve the exact backend contract.

Requirements:

- Retrying the same upload attempt must reuse the same `client_upload_id`.
- An intentional new upload of the same file must use a distinct attempt identifier.
- The identifier must remain stable during retry/recovery of that attempt.
- Do not reuse a completed/deleted/expired upload attempt unintentionally.
- Handle backend 409 conflicts clearly.
- Do not fabricate a backend session recovery endpoint.
- Avoid reading the full 100 MiB file into memory unnecessarily.
- Preserve SHA-256 and chunk checksum requirements.
- Preserve 1 MiB chunk behavior unless the backend contract requires otherwise.
- Handle interrupted uploads without restarting blindly from chunk zero if resumable state is available.

If cross-reload recovery cannot be supported using the existing backend API, explicitly document that limitation rather than inventing a protocol.

Add tests for:
1. Same attempt retry.
2. Intentional re-upload of identical file.
3. Deleted prior recording.
4. Expired prior upload session.
5. Completed previous upload.
6. 409 response.
7. Interrupted chunk upload.
8. Different organizations uploading the same file.

## 8. P0-R4 — Design and contract completeness

### F-05: Typography and chart accessibility

Inspect all occurrences of:

- `text-[11px]`
- `text-[10px]`

Bring remaining metadata text into compliance with the approved `DESIGN_TOKENS.md` v0.3 baseline.

Do not make arbitrary typography changes elsewhere.

Inspect Recharts visual differentiation.

Ensure important chart series and categories are not distinguished by color alone where the design baseline requires additional cues.

Preserve chart semantics, labels, legends, tooltips, light/dark themes and responsive layout.

Do not change the approved palette.

### M-04: Generated OpenAPI type weakness

Inspect:

- `packages/api-contracts/src/generated/openapi.ts`
- `apps/web/src/types/api.ts`
- `apps/web/src/lib/api/client.ts`
- Mutation callsites and helper builders.

Do not modify the OpenAPI contract to make the frontend pass.

Determine whether the existing generator can preserve literal enum types and required/nullability semantics from the current contract.

Use narrow, explicit request types or validated builders where generated types are inherently widened.

Ensure mutation callsites cannot silently bypass request validation.

Do not claim strict type safety if runtime validation is still required.

## 9. Stage-by-stage execution and validation

Execute in this order:

A. Authentication/logout and refresh lifecycle.
B. Organization-aware refresh cache and switch concurrency.
C. Organization isolation and search cancellation.
D. Recording upload idempotency.
E. Design and chart accessibility.
F. API request typing and final regression.

After each stage:

1. Run relevant tests.
2. Run web typecheck.
3. Inspect the diff.
4. Record results.
5. Stop if the stage introduces a regression.

Do not bundle all changes into one giant unreviewable patch.

## 10. Required automated verification

At completion run:

- `npm.cmd run typecheck:web`
- `npm.cmd --workspace=@callsync/api-contracts run typecheck`
- `npm.cmd run lint:web`
- `npm.cmd run test:web`
- `npm.cmd run build:web`

Add regression tests for all findings F-01 through F-06 and M-04.

Review all warnings and test output.

Passing tests do not replace live integration testing.

## 11. Required reports

Create:

1. `docs/reports/CALLSYNC_STEP4_P0_REREMEDIATION_REPORT.md`
2. `docs/reports/CALLSYNC_STEP4_P0_REREMEDIATION_TEST_MATRIX.md`

Include:

- Original finding ID.
- Root cause.
- Files changed.
- Correction.
- Regression test.
- Test command and result.
- Remaining limitations.
- Any blocked items.
- Updated Git status and commit hash.
- Confirmation of backend/OpenAPI/Android/AGENTS.md preservation.

Clearly distinguish:
- Implemented.
- Unit-tested.
- Integration-tested.
- Browser-tested.
- Blocked.
- Deferred.

## 12. Final verdict

Use:

- PASS
- PASS WITH CONDITIONS
- FAIL
- BLOCKED

Do not mark P0 complete if any High finding remains.

Do not claim Step 4 completion.

Do not authorize Phase 9 automatically.

Do not commit or push.

## 13. Final response

Summarize:
- Findings resolved.
- Findings still open.
- New tests and their results.
- Typecheck/lint/build results.
- Files changed.
- Any backend/contract blockers.
- Whether the original working-tree changes were preserved.
- Final P0 re-remediation verdict.

The goal is correctness, security, tenant isolation, and reliability—not simply making all tests green.
