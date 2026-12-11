# CALLSYNC — STEP 4 P0 REMEDIATION CODE-LEVEL VERIFICATION

## 1. Role

Act as a Senior Staff Software Engineer, Application Security Engineer, and Next.js Architecture Auditor.

Conduct an independent, READ-ONLY technical verification of the Step 4 P0 remediation in the CallSync repository.

The objective is to determine whether the actual source code correctly implements the changes documented in:

`CALLSYNC_STEP4_P0_REMEDIATION_REPORT.md`

The remediation report is evidence to investigate, NOT proof that the implementation is correct.

## 2. Strict execution rules

1. READ-ONLY AUDIT ONLY.
2. Do not modify, create, delete, rename, format, or overwrite any source files.
3. Do not install or upgrade dependencies.
4. Do not change environment variables or configuration.
5. Do not run database migrations or modify database records.
6. Do not commit, stash, reset, checkout, or push anything.
7. Preserve all existing uncommitted changes.
8. Do not modify backend, OpenAPI contracts, Android, design tokens, or AGENTS.md.
9. Do not expose secrets, tokens, credentials, or environment variable values in the report.
10. If a verification requires a running service that is unavailable, mark it BLOCKED. Never substitute an assumption for evidence.

## 3. Establish the audit baseline

Inspect:

- Current Git branch.
- HEAD commit.
- Working-tree status.
- Changed and untracked files.
- Whether the working tree still contains the P0 remediation.

Compare the current state against the remediation report's baseline commit:

`bf8ed6a2e7013dfd4747120394add18d27d61be7`

Do not assume the current working tree matches the report.

Record any differences.

## 4. P0-B: Authentication and refresh architecture

Inspect these files and their actual dependencies:

- `apps/web/src/lib/auth/refresh.ts`
- `apps/web/src/lib/api/server.ts`
- `apps/web/src/lib/auth/cookies.ts`
- `apps/web/src/app/api/auth/session-refresh/route.ts`
- `apps/web/src/middleware.ts`
- `apps/web/src/app/(workspace)/layout.tsx`
- `apps/web/src/app/api/auth/logout/route.ts`
- `apps/web/src/app/api/auth/change-password/route.ts`
- `docs/architecture/CallSync_NextJS15_BFF_Refresh_Decision.md`

Verify:

A. Server Components never mutate cookies.

B. Refresh and cookie rotation happen through a supported Route Handler.

C. Refresh-token rotation handles success, failure, expiration, and revoked tokens correctly.

D. Redirect destinations cannot be manipulated into external open redirects or unsafe internal paths.

E. Concurrent refresh requests within one Node.js instance share a single refresh operation.

F. Cache expiry, token hashing, logout invalidation, and password-change invalidation are correct.

G. No false claim of cross-instance refresh coordination exists.

H. Determine whether the current serverless deployment topology can produce cross-instance refresh races.

I. Verify that an old refresh token cannot silently overwrite a newer browser session.

Explicitly distinguish:
- Verified behavior.
- Process-local guarantees.
- Multi-instance limitations.
- Unverified deployment assumptions.

Do not recommend disabling backend refresh-token reuse detection.

## 5. P0-B: BFF proxy and request security

Inspect:

- `apps/web/src/lib/api/proxy-security.ts`
- `apps/web/src/app/api/proxy/[...path]/route.ts`
- `apps/web/src/app/api/events/stream/route.ts`
- `apps/web/src/lib/auth/csrf.ts`
- `apps/web/next.config.ts`

Verify:

A. Proxy path allowlisting is enforced on every supported HTTP method.

B. Encoded traversal, double-encoded traversal, encoded separators, backslashes, repeated separators, control characters, and URL normalization are handled safely.

C. `/auth/*` and `/events/*` cannot be accessed through the generic proxy.

D. Client-controlled authentication and organization headers cannot override trusted server-side values.

E. Request bodies, response bodies, and binary uploads are handled safely.

F. Chunk size enforcement works even when Content-Length is missing or inaccurate.

G. Chunk SHA-256 validation is correct.

H. Expired access tokens are refreshed safely for upload and SSE requests.

I. Retry logic cannot create an infinite retry loop.

J. CSRF validation is applied to every mutating BFF route.

K. Origin, Referer, and Sec-Fetch-Site handling does not accidentally reject legitimate same-origin requests or accept unsafe requests.

L. Security headers and CSP are appropriate for the production Next.js application.

M. Error responses do not leak credentials, tokens, internal stack traces, or sensitive backend details.

## 6. P0-A: API contract correctness

Inspect:

- `apps/web/src/lib/api/client.ts`
- `apps/web/src/types/api.ts`
- `apps/web/src/features/recordings/upload.ts`
- `apps/web/src/features/intelligence/contracts.ts`
- All affected recording, review, correction, legal-hold, and match-candidate pages.

Compare actual payloads against:

`contracts/api/v1/openapi.json`

Verify C-01 through C-05, P-01, and M-04.

Check:
- Exact property names.
- Required and optional fields.
- Enum values.
- Nullability.
- Minimum and maximum constraints.
- Permission gates.
- Error handling.
- Whether generated TypeScript types genuinely preserve contract constraints.

For recording upload, specifically inspect:
- Same-file retry behavior.
- Intentional re-upload behavior.
- Deterministic upload identifier collisions.
- File MIME and extension validation.
- File-size checks before memory allocation.
- Chunk upload and checksum handling.
- Interrupted upload recovery.

Do not modify the OpenAPI specification or backend to make the frontend pass.

## 7. P0-D: Multi-tenant organization isolation

Inspect:

- `apps/web/src/lib/organization-context/provider.tsx`
- `apps/web/src/components/shell/workspace-shell.tsx`
- All 16 workspace views/hooks modified during remediation.
- `apps/web/tests/p0d-org-isolation.test.tsx`

Verify:

A. Organization A data disappears immediately when switching to B.

B. Previous organization requests are aborted or their responses safely ignored.

C. Late responses cannot repopulate stale state.

D. Rapid A → B → C switches cannot activate an obsolete response.

E. Failed 403/network switches do not corrupt the active organization.

F. Query caches, local state, selected pipeline, and dependent UI state are reset correctly.

G. Mobile organization switching follows the same isolation rules.

H. No component renders previous-organization data during loading or error transitions.

I. Organization context is not trusted as a replacement for backend tenant authorization.

Identify every workspace data view that was not actually covered by tests.

## 8. P0-C: Design token compliance

Inspect:

- `DESIGN_TOKENS.md`
- `apps/web/src/styles/tokens.css`
- `apps/web/src/components/ui/claim-badge.tsx`
- `apps/web/src/components/ui/input.tsx`
- `apps/web/src/components/ui/table.tsx`
- `apps/web/src/features/analytics/analytics-view.tsx`

Verify exact semantic token alignment with DESIGN_TOKENS.md v0.3.

Recalculate the documented WCAG contrast ratios independently.

Inspect chart labels, legends, tooltip accessibility, claim badges, disabled states, and theme behavior.

Do not alter the approved design system.

Browser-rendered accessibility remains a separate Phase 9 requirement.

## 9. Test quality review

Inspect all seven test files referenced in the remediation report.

Determine:

- Whether tests assert real behavior or merely inspect source strings.
- Whether important branches are missing.
- Whether mocks conceal integration defects.
- Whether security edge cases are covered.
- Whether tests would fail if the underlying defect returned.
- Whether organization-isolation tests cover asynchronous race conditions.
- Whether refresh tests cover independent Node.js processes.

Do not count a test as meaningful verification merely because it passes.

## 10. Required output

Create a new audit report:

`docs/reports/CALLSYNC_STEP4_P0_CODE_LEVEL_VERIFICATION_REPORT.md`

This is the ONLY permitted new file. Do not modify existing files.

Include:

1. Executive verdict.
2. Audit baseline and Git working-tree preservation.
3. Finding-by-finding verification table.
4. Actual source files and line references inspected.
5. Verified behavior.
6. Defects found.
7. False or unsupported claims in the remediation report.
8. Test-quality assessment.
9. Security and multi-tenant risk assessment.
10. Unverified live integration dependencies.
11. Recommended next actions.

Use these verdicts:

- PASS — Evidence supports the implementation.
- FAIL — A defect or incorrect implementation is found.
- BLOCKED — Verification requires unavailable dependencies.
- NOT APPLICABLE — The claim does not apply to the current architecture.

Overall verdict must be one of:

- PASS
- PASS WITH CONDITIONS
- FAIL
- BLOCKED

## 11. Final response

After completing the audit, report:

- Overall verdict.
- Number of PASS, FAIL, BLOCKED and NOT APPLICABLE findings.
- Any critical security or tenant-isolation issue.
- Any discrepancy with the original remediation report.
- Exact location of the newly created report.
- Confirmation that all original source files and uncommitted changes remain untouched.

Do not claim Step 4 completion or Phase 9 authorization.

**Remember: This is an independent audit, not a remediation task. Do not fix anything.**
