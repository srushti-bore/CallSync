# CallSync UI Implementation Plan
**Primary reference:** [CRM Dashboard Design — Jidan for Zain's Studio](https://dribbble.com/shots/26844445-CRM-Dashboard-Design)  
**Typography:** Geist (`SRS DEC-021`, `CallSync_TDD_v0.1.md` §2 & §9)  
**Status:** Remediated plan ready for Product Owner review; **Step 4 implementation is NOT authorized.**

## Important repository reality
`apps/web/`, `apps/android/`, and `packages/*` currently contain `.gitkeep` placeholders only. Step 4 is a **greenfield frontend initialization**, not a redesign of an existing dashboard. Both web and Android clients share the single Python/FastAPI backend (`contracts/api/v1/openapi.json` — OpenAPI `3.1.0`, `78` paths, `87` schemas) and Supabase PostgreSQL database. Android remains a separate, later native Kotlin + Jetpack Compose workstream (`ADR-001`).

---

## Phase 0 — Pre-implementation approval (analysis only)
1. Review corrected `DESIGN_TOKENS.md` (v0.3), `WCAG_CONTRAST_REPORT.md`, `COMPATIBILITY_REMEDIATION_NOTES.md`, and this plan.
2. Confirm any open Product Owner / backend scope decisions (V-04 pipeline funnel summary endpoint, persisted notification inbox, transcript search).
3. Explicitly authorize **Step 4** (`apps/web/` + `packages/api-contracts/`).
**Exit gate:** Explicit Product Owner authorization. Zero code before this gate.

---

## Phase 1 — Greenfield web foundation & API contract pipeline
1. Inspect `AGENTS.md`, PRD/SRS/TDD/ADRs, repository conventions, and host Node/package tooling (`Node v24.19.0`; note host `npm.ps1` execution policy / `pnpm` prerequisite).
2. **OpenAPI TypeScript Contract Generation (`packages/api-contracts/`):**
   - Treat `contracts/api/v1/openapi.json` (exported from FastAPI via `tools/codegen/export_openapi.py`) as the **single source of truth**.
   - Configure automated TypeScript schema/client generation into `packages/api-contracts/` (`openapi-typescript` / typed fetch wrapper) without creating a second manually maintained API schema.
   - Do **not** initialize `packages/api-contracts/` or generate code during this documentation task.
3. **Approved Frontend Dependencies (Do not install until Step 4 authorization):**
   - **Essential core dependencies:** Next.js App Router, React, TypeScript, Tailwind CSS, `shadcn/ui`, `Geist` font setup, and **`Recharts`** (data visualizations paired with `data_state` badges and `chart.series.1`–`5` tokens).
   - **Approved motion enhancements (purposeful, non-blocking):** **`Framer Motion` (`Motion`)** for routine React UI/drawer/panel transitions (`160–260ms`); **`GSAP`** only where coordinated timelines or verified KPI value transitions add clear value; **`Lenis`** strictly for marketing/editorial pages (explicitly excluded from nested operational CRM scroll containers, tables, and drawers).
4. Initialize `apps/web/` matching the repository's target layout (`docs/CallSync_Folder_Structure.md` §2.1) and map `DESIGN_TOKENS.md` v0.3 into one canonical CSS-variable / Tailwind theme layer.
5. Configure lint, typecheck, unit/component test, and build scripts.
**Exit gate:** Foundation build, typecheck, and lint pass; zero backend/database changes.

---

## Phase 2 — Application shell & BFF authentication (`CallSync_TDD_v0.1.md` §9)
1. **BFF & HTTP-Only Cookie Authentication Boundary:**
   - Implement Next.js App Router BFF Route Handlers / server actions under `apps/web/` so browser JavaScript **never** accesses raw refresh tokens, JWT signing secrets, Supabase service-role keys, or Gemini/Brevo credentials.
   - Store session tokens in **HTTP-only, `Secure` (in HTTPS/prod), `SameSite=Lax` cookies** managed by the BFF layer.
   - Handle `/api/v1/auth/login` and `/api/v1/auth/register-organization` via BFF cookie issuance; handle silent/explicit `/api/v1/auth/refresh` rotation cleanly; clear cookies and call `/api/v1/auth/logout` (`revoke_all_sessions` option supported) on sign-out.
   - Support `/api/v1/auth/switch-organization` and `X-Organization-ID` tenant validation, **purging all organization-scoped client caches** immediately on workspace switch, logout, or membership revocation.
   - Implement `/auth/password-reset/request`, `/auth/password-reset/confirm`, and `/auth/change-password` flows (`AUTH-016`).
2. Build responsive sidebar, workspace switcher, and header controls:
   - **Header Notification Bell (V-04.B):** Wire strictly as a **live SSE processing status indicator** fed by `GET /api/v1/events/stream` (`recording.*` / job updates). Do **not** present SSE events as a persisted notification inbox; persisted inbox retrieval and read-state tracking remain **deferred** until an approved backend notification-inbox contract exists.
   - **Header Search (V-04.C):** Wire strictly to `GET /api/v1/crm/search` (`accounts`, `contacts`, `leads`, `opportunities`). Do **not** display transcript/insight search as supported; transcript search remains a **future backend dependency**.
3. Provide loading, forbidden (`403`), error (`ErrorEnvelope`), and empty states.
**Exit gate:** BFF cookie boundaries, org-switch cache purging, and RBAC route guards verified against backend auth contracts.

---

## Phase 3 — Core CRM
1. **Accounts, Contacts, Leads:** List (`include_archived` toggle), search (`GET /crm/search`), single-record `GET`, `POST`, `PATCH`, `archive`, `unarchive`, custom fields (`GET/POST /crm/custom-fields`), duplicate warning handling, merge (`POST /crm/merge`), and timeline (`GET /crm/timeline/{entity_type}/{entity_id}`).
2. **Opportunities & Pipelines:** `GET/POST /crm/pipelines`, `GET/POST/PATCH /crm/opportunities/{id}`, `archive`/`unarchive`, and `POST /crm/opportunities/{id}/stage` (enforcing `requires_lost_reason` and `required_fields`).
3. **Activities & Tasks:** `GET/POST /crm/activities` (`entity_type`, `entity_id`, `activity_type` filters), `GET/POST/PATCH /crm/tasks`.
4. **D-04 Contract Rule:** On `PATCH /api/v1/recordings/{recording_id}/crm-link`, always send all four CRM link fields (`account_id`, `contact_id`, `lead_id`, `opportunity_id`) due to approved full-replacement semantics.
**Exit gate:** API-backed CRUD, validation, and role-scope isolation verified.

---

## Phase 4 — Dashboard and analytics (API-backed only)
1. Build the executive overview composition inspired by the Dribbble reference hierarchy using `GET /api/v1/analytics/dashboard` and `GET /api/v1/analytics/members`.
2. **Mandatory `AnalyticsService` Data-State, Limitations & Disclosure Rendering (V-03.D):**
   - Every KPI group and `Recharts` panel must render the backend `data_state` badge (`measured`, `incomplete`, `unavailable`, `stale`, `zero`) using `DESIGN_TOKENS.md` §3.5 tokens—visually distinguishing `zero` (authoritative count `0`) from `unavailable` (missing/ineligible data).
   - Display `coverage_ratio`, `freshness_timestamp`, `recordings_and_ai.limitations` (`"Recording coverage reflects only authorized, uploaded audio; missing or failed recordings do not represent employee performance."`), and member-analytics `disclosure` (`"Counts show uploaded recording volume within authorized scope only; do not equate recording count with employee performance."`).
   - Never present `incomplete`, `unavailable`, or `zero` data as `measured`. Never fabricate values, trends, comparisons, or totals.
3. **Scoped Backend Dependencies & Deferred Widgets (V-04):**
   - **Executive Dashboard Pipeline-Stage Funnel (V-04.A):** `GET /api/v1/crm/opportunities` is capped at `limit <= 100` and no server-side stage-rollup endpoint exists. **Never** compute organization-wide pipeline totals from an incomplete `<= 100` client-side sample. Mark the org-wide pipeline-stage funnel as **deferred / limited** until an approved backend stage-aggregation endpoint exists.
   - Defer daily revenue trend series, prior-period delta percentages, closed-won revenue sums, numeric `82%` call quality, `48` coaching opportunities counter, and `Top Performers` revenue leaderboard until separately approved backend contracts exist.
   - Exclude `Catalog & Inventory` completely.
**Exit gate:** Every dashboard widget traces to an exact OpenAPI field and renders `data_state` + `limitations`/`disclosure` honestly.

---

## Phase 5 — Call intelligence and AI transcript analysis
1. Build the two-column transcript & evidence workspace backed by `GET /api/v1/recordings/{recording_id}/intelligence`:
   - **Primary reading pane:** Speaker-labelled timestamped segments (`segments[]`: `speaker_label`, `start_ms`, `end_ms`, `text`, `confidence`, `speaker_attribution_reliable` warning when false).
   - **Semantic claim & signal highlights (`DESIGN_TOKENS.md` §3.4):** Highlight/filter `claims[]` (`explicit_fact`, `inference`, `recommendation`, `insufficient_evidence` with `transcript_start_ms`/`transcript_excerpt`), `objections[]`, `commitments[]`, and `recommended_next_steps[]`—always paired with explicit text/icon badges.
   - **Supporting rail:** `summary`, `customer_intent`, call-level `sentiment_signal` + `sentiment_confidence`, `extracted_fields` (honoring `insufficient_evidence` status), and `industry_evaluation`.
   - **Human-in-the-loop review:** Separate immutable `original_ai_output` from `human_corrections[]`; wire `POST /recordings/{id}/corrections`, `POST /recordings/{id}/review`, and `POST /recordings/{id}/suggested-tasks/{suggestion_index}/accept` (`ai:review` + `crm:write`).
2. **Deferred unsupported AI UI:** Real-time conversation analysis wording, multi-emotion timeline (`Excitement`/`Hesitation`/`Confidence`), per-call sentiment percentage donut, numeric call-quality score, unified 5-category keyword highlight enum, and `Share`/`Download` buttons.
**Exit gate:** Zero fabricated AI fields; immutable AI provenance preserved.

---

## Phase 6 — Recording operations & administrative surfaces
1. **Recordings & Jobs:** Chunked upload, `GET /api/v1/recordings` & `GET /api/v1/recordings/{recording_id}` (note: use `/recordings/{id}` + `/recordings/jobs/{job_run_id}`, alongside `/events/stream` SSE), signed `playback-url`, `PUT /legal-hold`, `GET/POST /match-candidates` + `POST .../review` (disabling re-review on non-`pending` candidates per `D-02`), `PATCH /crm-link` (all 4 fields per `D-04`), `POST /delete`, `PUT /retention-policy`, and `/recordings/jobs/{id}/replay`.
2. **Organization & Governance:** `/organizations/current`, hierarchical `units`, `roles`, `memberships`, `invitations`, `employee-imports/preview` + `commit`, `GET /audit-events`, `GET /ai/usage`, and `ADM-001` `/support-access-grants/*` (`org:update` owner approval/reject/revoke).
**Exit gate:** Every screen action maps cleanly to an RBAC-gated OpenAPI endpoint.

---

## Phase 7 — Responsive, theme & motion
1. Complete desktop, laptop, tablet, and mobile-web responsive reflow without horizontal overflow.
2. Implement light theme first; enable dark theme only when validated against `DESIGN_TOKENS.md` v0.3 & browser checks.
3. Apply `Framer Motion` (`160–260ms`) and `GSAP` (only where timelines/real KPI transitions add value) respecting `prefers-reduced-motion: reduce`; keep `Lenis` out of operational scroll containers.
**Exit gate:** Responsive, theme, and reduced-motion verification.

---

## Phase 8 — Android native workstream (separate future authorization)
1. Do **not** initialize `apps/android/` during Step 4 web work.
2. Build natively with **Kotlin + Jetpack Compose** (`ADR-001`), using **SAF (`OpenMultipleDocuments`) manual recording import**, `WorkManager` resumable uploads, and `EncryptedSharedPreferences` / Android Keystore—never live microphone call recording or silent auto-upload.
3. Share semantic token semantics (`DESIGN_TOKENS.md` v0.3), not web markup; render mobile-native `Summary` / `Transcript` / `Coaching` tabs strictly from `GET /recordings/{id}/intelligence`.
**Exit gate:** Separate Product Owner authorization and Android toolchain setup.

---

## Phase 9 — QA and release readiness
1. Run lint, TypeScript `tsc`, unit/component/route tests, and production build checks.
2. Verify BFF auth, `auth_epoch` revocation, RBAC gating, org switching, and cross-tenant isolation.
3. Test loading, empty, `data_state` (`measured`/`incomplete`/`unavailable`/`stale`/`zero`), error (`ErrorEnvelope`), validation, disabled, and permission-denied states.
4. Perform **browser-rendered** WCAG 2.1 AA validation (hover, focus, disabled, placeholder, chart tooltips, keyboard navigation, screen-reader labels, `prefers-reduced-motion`).
5. Capture desktop/tablet/mobile screenshots and report exact executed checks and known limitations.
**Exit gate:** Product Owner sign-off.

---

## Non-negotiable constraints
- **Step 4 remains NOT authorized** until explicit Product Owner approval.
- One common FastAPI backend serves web and Android; zero backend/schema/migration changes during Step 4 frontend work without separate approval.
- Do not modify Android, landing hero, or pre-existing user changes (`AGENTS.md`).
- Never fabricate metrics, transcript content, AI outputs, or nonfunctional controls.
