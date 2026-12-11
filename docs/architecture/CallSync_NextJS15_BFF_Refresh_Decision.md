# CallSync — Next.js 15 BFF Session Refresh & Concurrency Architecture Decision

**Date:** 2026-12-11  
**Status:** Implemented (Step 4 P0-B Remediation)  
**Governing References:** [CallSync_TDD_v0.1.md](CallSync_TDD_v0.1.md) (§3.1, §5, §9), [ADR-004](../adr/ADR-004-authentication-and-sessions.md), [CALLSYNC_STEP4_POST_IMPLEMENTATION_AUDIT_REPORT.md](../reports/CALLSYNC_STEP4_POST_IMPLEMENTATION_AUDIT_REPORT.md) (`S-01`, `S-02`, `S-03`)

---

## 1. Context & Verified Framework Constraint

Verified directly in the installed `next@15.5.29` runtime (`node_modules/next/dist/server/web/spec-extension/adapters/request-cookies.js`):
- `cookies()` inside Next.js App Router Server Components (`WorkspaceLayout`) is wrapped by `RequestCookiesAdapter.seal(cookies)` and throws `ReadonlyRequestCookiesError` on `.set()`, `.delete()`, and `.clear()`.
- Cookie mutations are permitted **only** in Route Handlers, Server Actions, and Middleware (`NextResponse`).
- FastAPI's `/api/v1/auth/refresh` atomically rotates the presented refresh token and revokes the entire `family_id` if an already-revoked refresh token is re-presented (`CallSync_TDD_v0.1.md` §5).

## 2. Decision: Route-Handler-Exclusive Refresh + Middleware Path Forwarding + Single-Flight Node Coordinator

1. **Server Components Strictly Read-Only (`apps/web/src/lib/api/server.ts`, `apps/web/src/app/(workspace)/layout.tsx`):**
   - `getServerSessionState()` invokes `backendFetch("/auth/me", { allowCookieMutation: false })`.
   - It never calls `/auth/refresh` and never calls `cookies().set()` or `cookies().delete()`.
   - When `callsync_access_token` is expired/absent (or `/auth/me` returns `401`) while `callsync_refresh_token` exists, `WorkspaceLayout` redirects to `/api/auth/session-refresh?next=<sanitized_path>`.
2. **Middleware Path Context (`apps/web/src/middleware.ts`):**
   - Injects `x-callsync-pathname` onto forwarded request headers via `NextResponse.next({ request: { headers } })` so `WorkspaceLayout` preserves deep-link navigation across refresh redirects.
   - Middleware intentionally does **not** perform `/auth/refresh` itself so Edge isolates and Node.js Route Handlers never compete on refresh rotation (avoiding prefetch-triggered rotations).
3. **Dedicated Refresh Redirect Route Handler (`apps/web/src/app/api/auth/session-refresh/route.ts`):**
   - Validates `next` against internal path allowlist (`sanitizeInternalRedirectPath`) to prevent open redirects.
   - Calls `refreshSessionSingleFlight(...)` inside the Node.js Route Handler runtime, writes rotated HTTP-only cookies via `applySessionCookiesToResponse`, or clears cookies and redirects to `/sign-in` when invalid/revoked.
4. **Unified Node.js Single-Flight Coordinator (`apps/web/src/lib/auth/refresh.ts`):**
   - All Route Handlers (`/api/auth/session-refresh`, `/api/auth/me`, `/api/proxy/[...path]`, `/api/events/stream`) share `refreshSessionSingleFlight` keyed by `SHA-256(refreshToken)`.
   - Concurrent in-flight calls coalesce onto one upstream `POST /api/v1/auth/refresh` request.
   - A short `5s` rotation grace cache (`recentlyRotatedCache`) protects overlapping requests that left the browser before `Set-Cookie` settled; a `60s` negative cache (`knownRevokedTokens`) prevents retrying tokens known to be revoked (`401`/`403`).

## 3. Trade-Offs & Deployment Topology Guarantees

- **Single-Instance Node (`next start` / Render Web Service / Single Warm Serverless Isolate):** Strict single-flight guarantees apply; concurrent requests cannot trigger duplicate refresh rotation.
- **Horizontally Scaled Multi-Instance Serverless (e.g., Multi-Isolate Vercel):** Because `CallSync_TDD_v0.1.md` §3.1 prohibits frontend/BFF direct connections to Redis or PostgreSQL, an in-memory coordinator cannot synchronize across separate serverless isolates. In multi-isolate edge cases where independent isolates receive concurrent expired requests for the same session, backend refresh-token reuse detection remains authoritative (fail-closed) and forces clean re-authentication. Distributed BFF coordination would require an explicit architectural decision introducing a shared BFF session store.
