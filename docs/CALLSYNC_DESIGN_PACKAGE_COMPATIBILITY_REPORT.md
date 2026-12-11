# CallSync — Design Package Integration & Frontend Readiness Audit

**Audit Date:** 2026-12-11  
**Mode:** Strictly Analysis-Only (zero existing files modified; zero Next.js, Android, backend, migration, or package changes; zero dependencies installed)  
**Design Package Inspected:** [docs/CallSync_Design_Reference_Package/](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/README.md)  
**Authoritative Repo References Inspected:** [AGENTS.md](file:///d:/CallSync/AGENTS.md), [README.md](file:///d:/CallSync/README.md), [CallSync_PRD.md](file:///d:/CallSync/docs/CallSync_PRD.md), [CallSync_SRS_Consolidated_Final.md](file:///d:/CallSync/docs/CallSync_SRS_Consolidated_Final.md), [CallSync_TDD_v0.1.md](file:///d:/CallSync/docs/architecture/CallSync_TDD_v0.1.md), [CallSync_Folder_Structure.md](file:///d:/CallSync/docs/CallSync_Folder_Structure.md), [ADR-001](file:///d:/CallSync/docs/adr/ADR-001-android-technology.md)–[ADR-011](file:///d:/CallSync/docs/adr/ADR-011-search.md), [CallSync_PROJECT_PROGRESS.md](file:///d:/CallSync/docs/reports/CallSync_PROJECT_PROGRESS.md), [openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) (`3.1.0`, `78` paths, `87` schemas), and backend route/port modules ([review.py](file:///d:/CallSync/apps/api/src/routes/review.py), [analytics.py](file:///d:/CallSync/apps/api/src/routes/analytics.py), [ai_provider.py](file:///d:/CallSync/backend/modules/ai_orchestration/ports/ai_provider.py), [prompts.py](file:///d:/CallSync/backend/modules/ai_orchestration/application/prompts.py), [analytics/service.py](file:///d:/CallSync/backend/modules/analytics/application/service.py), [events.py](file:///d:/CallSync/apps/api/src/routes/events.py), [audit.py](file:///d:/CallSync/apps/api/src/routes/audit.py)).

---

## Executive Readiness Summary

| Dimension | Assessment | Summary |
|---|---|---|
| **Package Completeness** | **Incomplete / Internally Conflicting** | Contains 6 docs and 9 PNGs (3 unlisted in `README.md`), two contradictory colour palettes (`#8D83C7` vs. `#79545E` vs. rendered `#7C3AED`-like purple), green accents violating the no-green rule, and zero code/token JSON/font assets. |
| **Design Token Compatibility** | **Blocked on Revisions (`BLOCKER`)** | Conflicting palette sources, typography conflict (`General Sans` vs. approved `Geist` vs. `Inter`), and multiple **WCAG 2.1 AA contrast failures** in light/dark brand, secondary/tertiary text, border, and status tokens. |
| **API Compatibility** | **Partial (`HIGH` Gaps for Concept Extras)** | Core CRM, Recordings, Legal Hold, Match Candidates, Human Review, Corrections, Usage Ledger, SSE, and Org Admin are **100% API-backed** (`78` endpoints). However, concept-board extras (revenue trend time series, stage-value funnel, top-performers revenue leaderboard, numeric 82% call quality, real-time transcript analysis, emotion timeline, per-call sentiment donut, share/download) lack backend endpoints or conflict with P0 specs. |
| **Web Implementation Readiness (`apps/web/`)** | **NOT READY (`BLOCKER`)** | `apps/web/` and `packages/*` are uninitialized (`.gitkeep` only), `IMPLEMENTATION_PLAN.md` falsely assumes an existing dashboard to redesign, and `BLOCKER` token/font/contrast/API-scope decisions require Product Owner resolution before Step 4 can begin. |
| **Android Implementation Readiness (`apps/android/`)** | **DEFERRED & CONFLICTING (`BLOCKER`)** | `apps/android/` is `.gitkeep` only (deferred until Web completes), Android SDK/Gradle are absent on host, and concept images depict live mic call recording + auto-upload in violation of `ADR-001` / `AGENTS.md` §9 & §17 (SAF manual import baseline). |

---

## 1. Package File Verification

All files inside `docs/CallSync_Design_Reference_Package/` were enumerated and read directly:

| File | Size (bytes) | Present | Listed in `README.md` | Audit Verification |
|---|---:|:---:|:---:|---|
| [README.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/README.md) | 2,053 | Yes | N/A | Lists 5 companion docs and 6 "Updated visual assets"; omits 3 older/intermediate PNGs present in `images/`. |
| [DESIGN_TOKENS.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md) | 11,342 | Yes | Yes | Exploration-only sRGB light/dark/status/highlight tokens, spacing, radii, typography (`General Sans`), motion, and responsive guidance. |
| [IMPLEMENTATION_PLAN.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/IMPLEMENTATION_PLAN.md) | 6,292 | Yes | Yes | 8-phase (0–7) plan assuming an **already-existing** `apps/web/` dashboard to redesign. |
| [ANTIGRAVITY_MASTER_PROMPT.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/ANTIGRAVITY_MASTER_PROMPT.md) | 11,570 | Yes | Yes | Implementation prompt reconciling Dribbble reference, `DESIGN_TOKENS.md`, and `images/`; assumes `apps/web/` exists and declares unapproved pilot industries. |
| [SOURCE_PROMPT_ORIGINAL.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/SOURCE_PROMPT_ORIGINAL.md) | 10,854 | Yes | Yes | Original user brief specifying Plum `#79545E` / Warm Stone `#C8B9A8` / `Inter` / 3D objects; partially superseded by `DESIGN_TOKENS.md`. |
| [SOURCE_PROMPT_NOTES.md](file:///d:/CallSync/docs/CallSync_Design_Reference_Package/SOURCE_PROMPT_NOTES.md) | 353 | Yes | Yes | 5-line traceability note linking `SOURCE_PROMPT_ORIGINAL.md` to `ANTIGRAVITY_MASTER_PROMPT.md`. |
| `images/` (9 PNG files) | 5,589,779 | Yes | 6 of 9 | **3 PNG files** (`01_web_dashboard_concept.png`, `02_android_employee_concepts.png`, `03_design_system_board.png`) are present on disk but unlisted in `README.md`. |

**Package Completeness Verdict:** Design exploration documentation is rich, but **implementation-ready assets are missing**: no W3C/JSON token artifact, no CSS variables/Tailwind theme file, no font binaries (`General Sans`), no vector/SVG logo or icon set, no dark-mode visual mockups, and no screens for Auth, Recording Upload/Jobs/Legal Hold, Match Review, Human AI Correction, Org Admin, or Audit Logs.

---

## 2. Image Quality and Completeness Review

Every PNG inside `docs/CallSync_Design_Reference_Package/images/` was visually inspected:

| Image File | Listed in `README.md` | Visual Quality | Findings & Defects Observed |
|---|:---:|---|---|
| `00_callsync_overall_design_reference.png` | Yes | High (collage) | Combines `01_web_executive_dashboard`, `02_web_ai_transcript_analysis`, `03_android_employee_app`, and `05_design_system_visual_board`. Inherits all green accents, `"Catalog & Inventory"`, `"Scorring"` typo, `"Real-Time Conversation Analysis"`, and Plum `#79545E` board conflict. |
| `01_web_dashboard_concept.png` | **No** | Medium (vector-like) | Matches `#8D83C7` tokens cleanly, **but** has overlapping header text (`CALLSYNCWEB ADMIN / DASHBOARD CONCEPT`) and an **inverted Revenue Y-axis** (`0` at top, `30L` at bottom while line slopes upward). |
| `01_web_executive_dashboard.png` | Yes | High | Polished hierarchy, **but** uses **green delta badges** (`↑ +12%`, `+18%`, `+9%`, `+15%`, `+6%`) violating the no-green rule, includes non-existent **"Catalog & Inventory"** nav item, and depicts unbacked revenue trend / `Top Performers` / `Avg. Call Quality 82%` widgets. |
| `02_web_ai_transcript_analysis.png` | Yes | High | Strong two-column layout, **but** has **"Scorring"** typo, inaccurate **"Real-Time Conversation Analysis"** heading (CallSync is async post-upload), **green** `Keywords` dot / donut slice / `Excitement` curve, unbacked **"Sentiment & Emotion Detection"** multi-emotion chart + percentage donut, and unbacked **`Share` / `Download`** buttons. |
| `02_android_employee_concepts.png` | **No** | High | Depicts `"Tap to start recording"` + `"Manual recording"` + `"High quality (48 kHz)"` + `"Auto upload to CallSync"` (conflating live mic capture & silent auto-upload with SAF manual import) and `Leads` (`My Leads / Team / All`) ignoring `assigned` scope. |
| `03_android_employee_app.png` | Yes | High | Cleaner screens, **but** retains live **"Record Call"** microphone screen (`00:00:24`, `Recording...`, Pause/Stop) and center recording FAB conflicting with `ADR-001` SAF import, plus **green** `Positive (56%)` bar and `New` label. |
| `03_design_system_board.png` | **No** | Medium | Matches `DESIGN_TOKENS.md` HEXs (`#8D83C7`, `#DCD5F0`, `#BFD5E6`, etc.), **but** has overlapping header text (`CALLSYNCDESIGN SYSTEM`), off-center `Create deal` button label, and omits `8px` (`radius.sm`). |
| `04_user_provided_ai_transcript_analysis_reference.png` | Yes | Low (AI artifact) | Garbled AI text (`"inoot suit tite"`, `"Scunning"`), clipped emotion chart (`3am`–`13pm` X-axis), and green highlights. Useful for structural layout reference only. |
| `05_design_system_visual_board.png` | Yes | High | **Directly contradicts `DESIGN_TOKENS.md`**: prints `Primary #79545E` (Plum), `Lavender #D8C4F6`, `Sky #D6E9FF`, `Peach #FFE2D1`, `Rose #F8D9E1`, `Surface #FAF8F5`, while rendered buttons/toggles/checkboxes are bright saturated `#7C3AED`-like purple. |

---

## 3. Existing Frontend Architecture Status

Verified directly across the repository (`apps/web/`, `apps/android/`, `packages/`, `infrastructure/`, `contracts/`):

- **`apps/web/`:** Contains **only `.gitkeep`**. Zero Next.js initialization (`package.json`, `next.config.*`, `tsconfig.json`), zero Tailwind CSS config, zero `shadcn/ui` primitives, zero Geist or General Sans font configuration, and zero routes, layouts, BFF auth handlers, or GSAP/Lenis/Motion/Recharts setup.
- **`apps/android/`:** Contains **only `.gitkeep`**. Zero Kotlin, Jetpack Compose, or Gradle project files (explicitly deferred until Web Admin Dashboard completion and PO approval).
- **`packages/`:** `api-contracts/`, `domain-kernel/`, `lint-config/`, `typescript-config/`, and `ui/` contain **only `.gitkeep`** (no shared TypeScript API client or UI token package generated yet).
- **`contracts/api/v1/`:** Contains [openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) (`OpenAPI 3.1.0`, `78` paths, `87` schemas) and [README.md](file:///d:/CallSync/contracts/api/v1/README.md).
- **Host Tooling Observed:** `Node v24.19.0` and `Java 21` are installed; `npm.ps1` is blocked by default PowerShell ExecutionPolicy (`UnauthorizedAccess`); `pnpm`, `gradle`, `adb`, and `android` CLI are **not installed**.
- **Authoritative Frontend Stack (`SRS DEC-021`, `TDD §2 & §9`, `AGENTS.md` §4 & §16):** Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, **Geist**, GSAP, Lenis, Framer Motion (`Motion`), Recharts on Vercel, with BFF/HTTP-only cookie token handling and `prefers-reduced-motion`.

---

## 4. Design-Token Compatibility & WCAG 2.1 Contrast Verification

### 4.1 Token & Typography Conflicts
1. **Palette Identity Conflict (`BLOCKER`):** Three incompatible palettes exist across the package:
   - `DESIGN_TOKENS.md` + `03_design_system_board.png`: `#8D83C7` (Violet), `#DCD5F0`, `#BFD5E6`, `#EBC9A7`, `#D99B91`, `#E5C6D0`, `#F4F7F9`.
   - `SOURCE_PROMPT_ORIGINAL.md`: `#79545E` (Muted Plum), `#C8B9A8` (Warm Stone), `#F3E8DE` (Soft Sand), `#D8B8B2`, `#D5C3B3`, `#FAF8F5`, `#39343A`.
   - `05_design_system_visual_board.png` + `00` Design System panel: `#79545E` Primary + `#D8C4F6` + `#D6E9FF` + `#FFE2D1` + `#F8D9E1` + `#FAF8F5`, alongside bright `#7C3AED`-like purple controls in all rendered mockups.
2. **Typography Conflict (`BLOCKER`):** `CallSync_SRS_Consolidated_Final.md` (`DEC-021`), `CallSync_TDD_v0.1.md`, `CallSync_Folder_Structure.md`, and `README.md` confirm **`Geist`**. `DESIGN_TOKENS.md`, `IMPLEMENTATION_PLAN.md`, and `ANTIGRAVITY_MASTER_PROMPT.md` mandate **`General Sans`** as if already configured (`0` occurrences in repo), while `SOURCE_PROMPT_ORIGINAL.md` specifies **`Inter`**.
3. **Architecture Fit (`PASS` with Additions):** The 4px spacing scale, border-first elevation (`shadow.card`, `radius.sm`–`radius.xl`), and light/dark CSS variable model fit Tailwind CSS + `shadcn/ui` + Recharts cleanly, **but** lack tokens for `on-primary`, `control-border`, `sidebar.*`, `chart.series.*`, and semantic `data-state` badges (`measured`, `incomplete`, `unavailable`, `stale`, `zero`).

### 4.2 Calculated WCAG 2.1 Contrast Ratios (`DESIGN_TOKENS.md` sRGB Tokens)

| Token Pair (Foreground on Background) | HEX Pair | Contrast Ratio | WCAG 2.1 Result |
|---|---|---:|---|
| Light `text.primary` on `surface.default` | `#20232A` / `#FFFFFF` | **15.73:1** | PASS (AAA) |
| Light `text.primary` on `brand.primary-soft` | `#20232A` / `#EAE6F7` | **12.85:1** | PASS (AAA) |
| Light `text.primary` on all 7 AI highlight surfaces | `#20232A` / `#E7F3E9`..`#F8E7E8` | **12.85:1–13.84:1** | PASS (AAA) |
| Light `text.secondary` on `surface.default` | `#737985` / `#FFFFFF` | **4.37:1** | **FAIL AA** (`< 4.5:1`) |
| Light `text.secondary` on `surface.canvas` | `#737985` / `#F4F7F9` | **4.06:1** | **FAIL AA** (`< 4.5:1`) |
| Light `text.tertiary` on `surface.default` | `#9298A2` / `#FFFFFF` | **2.90:1** | **FAIL AA/Large** (`< 3.0:1`) |
| Light `#FFFFFF` text on `brand.primary` | `#FFFFFF` / `#8D83C7` | **3.39:1** | **FAIL AA** (`< 4.5:1`) |
| Light `#FFFFFF` text on `brand.primary-hover` | `#FFFFFF` / `#796DB8` | **4.48:1** | **FAIL AA** (`< 4.5:1`) |
| Light `text.primary` on `brand.primary` | `#20232A` / `#8D83C7` | **4.65:1** | PASS AA (if dark ink used) |
| Light `status.success` on `surface.default` | `#376F9A` / `#FFFFFF` | **5.38:1** | PASS AA |
| Light `status.warning` on `surface.default` | `#A9682E` / `#FFFFFF` | **4.46:1** | **FAIL AA** (`< 4.5:1`) |
| Light `status.danger` on `surface.default` | `#B45F68` / `#FFFFFF` | **4.40:1** | **FAIL AA** (`< 4.5:1`) |
| Light `status.info` on `surface.default` | `#547DA7` / `#FFFFFF` | **4.31:1** | **FAIL AA** (`< 4.5:1`) |
| Light `border.default` on `surface.default` | `#E5E8EE` / `#FFFFFF` | **1.23:1** | **FAIL Non-Text** (`< 3.0:1` for inputs) |
| Dark `text.primary` / `secondary` / `tertiary` on `#20232C` | `#F3F2F7`, `#B5B8C2`, `#898E9B` | **14.09 / 7.92 / 4.79:1** | PASS AA/AAA (`4.26:1` tertiary on `#282C36`) |
| Dark `#FFFFFF` text on `brand.primary` | `#FFFFFF` / `#B7ADEB` | **2.06:1** | **FAIL AA (Severe)** |
| Dark `surface.canvas` ink on `brand.primary` | `#171920` / `#B7ADEB` | **8.52:1** | PASS AAA |
| Dark `status.*` on `surface.default` | `#8AB8DA`..`#E29AA2` / `#20232C` | **7.01:1–8.24:1** | PASS AAA |
| Dark `text.primary` on dark highlight surfaces | `#F3F2F7` / `#304538`..`#4A3037` | **9.27:1–10.66:1** | PASS AAA |
| `05` Board `#FFFFFF` on Plum `#79545E` | `#FFFFFF` / `#79545E` | **6.48:1** | PASS AA |

---

## 5. API Compatibility Matrix (`contracts/api/v1/openapi.json`)

Every requested capability and concept screen was checked directly against the `78` paths in [openapi.json](file:///d:/CallSync/contracts/api/v1/openapi.json) and backend route/service files:

| Feature / UI View | Design Package Expectation | Verified Backend Contract Status | Support Level | Gap / Required Adjustment |
|---|---|---|---|---|
| **Auth & Org Context** | Sign-in, org switch, forgot/reset password | `POST /auth/login`, `/register-organization`, `/refresh`, `/logout`, `/switch-organization`, `GET /auth/me`, `POST /auth/password-reset/{request,confirm}`, `POST /auth/change-password` | **Full** | None (no visual mockup in package; must build per TDD §5/§9). |
| **Executive Dashboard KPIs** | Total Calls, New Leads, Active Deals, Revenue (`₹48.6L`), period deltas (`+12%`, etc.) | `GET /api/v1/analytics/dashboard` returns `crm` (`accounts_count`, `contacts_count`, `leads_count`, `opportunities_open`, `opportunities_won`, `opportunities_lost`, `open_pipeline_amount`), `tasks`, `recordings_and_ai` (`total_recordings`, `ai_completed_count`, `coverage_ratio`, `data_state`, `limitations`) | **Partial (`HIGH`)** | No closed-won revenue sum, no prior-period comparison deltas, and no `"Calls"` vs uploaded recordings distinction without explicit `limitations` disclosure. |
| **Revenue Trend Chart** | Daily/weekly revenue line/area chart (`Mar 1`–`Mar 29`) | Not in `GET /analytics/dashboard` (returns single period summary only) | **Missing (`HIGH`)** | Either omit time-series chart in P0, add a backend time-series endpoint, or clearly scope chart to client-bucketed open opportunities if authorized. |
| **Deals Pipeline Funnel** | Stage counts & `₹` values (`Qualified`, `Proposal`, etc.) | `GET /crm/pipelines` + `GET /crm/opportunities` (paginated `limit <= 100`) | **Partial (`MEDIUM`)** | No server-side stage-rollup endpoint; client rollup breaks if org has `>100` opportunities without multi-page fetch or summary endpoint. |
| **Top Performers / Team Leaderboard** | Ranked reps with won `₹` revenue & avatars | `GET /api/v1/analytics/members` returns `{membership_id, uploaded_recordings_count}` + explicit disclosure forbidding performance ranking; `GET /organizations/memberships` requires separate `members:read` perm | **Missing / Policy Conflict (`HIGH`)** | Cannot display revenue leaderboard (`₹12.8L`). Must display scoped uploaded-recording counts with mandatory disclosure—or defer leaderboard. |
| **Accounts, Contacts & Leads** | List, detail, create, edit, archive, merge, timeline, search | Full CRUD (`GET` list/single, `POST`, `PATCH`, `archive`, `unarchive`), `POST /crm/merge`, `GET /crm/timeline/{type}/{id}`, `GET /crm/search`, `GET/POST /crm/custom-fields` | **Full** | None. |
| **Opportunities & Pipeline** | Pipeline stages, stage move w/ lost reason, edit, archive | `GET/POST /crm/pipelines`, `GET/POST/PATCH /crm/opportunities/{id}`, `POST /crm/opportunities/{id}/stage`, `archive`/`unarchive` | **Full** | None. |
| **Activities & Tasks** | Calls, meetings, emails, notes, visits, tasks | `GET/POST /crm/activities`, `GET/POST/PATCH /crm/tasks` | **Full** | None. |
| **Calls & Recordings** | Upload, job status, SSE, playback, legal hold, match review, re-link, delete | Upload sessions/chunks/complete, `GET /recordings`, `GET /recordings/{id}`, `playback-url`, `legal-hold`, `match-candidates` + `review`, `PATCH /crm-link` (full replacement per `D-04`), `delete`, `retention-policy`, `/recordings/jobs/*`, `GET /events/stream` | **Full** | Step 4 Web UI must send all 4 link IDs (`account_id`, `contact_id`, `lead_id`, `opportunity_id`) on `PATCH /crm-link` (`D-04`). |
| **AI Transcript Analysis (`02` & `04`)** | Speaker turns + timestamps, Call Summary, Key Moments, Sentiment Donut, Emotion Curve (`Excitement`/`Hesitation`/`Confidence`), Share/Download, Coaching | `GET /api/v1/recordings/{id}/intelligence` returns `transcript` (`segments`: `start_ms`, `end_ms`, `speaker_label`, `text`, `confidence`, `speaker_attribution_reliable`), `original_ai_output` (`summary`, `customer_intent`, `sentiment_signal`, `sentiment_confidence`, `extracted_fields`, `objections`, `commitments`, `recommended_next_steps`, `industry_evaluation`, `insufficient_evidence_flags`, `claims` w/ timestamps), `review`, `human_corrections`; plus `POST /corrections`, `POST /review`, `POST /suggested-tasks/{idx}/accept`, `GET /ai/usage` | **Partial (`HIGH`)** | **Supported:** Speaker turns/timestamps, summary, key moments (`claims`/`objections`/`commitments` w/ `start_ms`/`excerpt`), single call `sentiment_signal`, coaching (`industry_evaluation` + `recommended_next_steps`), human corrections & task acceptance. **Unsupported:** `"Real-Time"` label, emotion time-series chart, sentiment % donut, unified 5-category keyword highlight enum, `Share`/`Download` endpoints, numeric `82%` quality score. |
| **Team, Org & Governance** | Units, members, roles, invites, CSV import, audit, support grants | `GET/PATCH /organizations/current`, `units/*`, `roles`, `memberships/*`, `invitations/*`, `employee-imports/*`, `GET /audit-events`, `/support-access-grants/*` | **Full** | No concept mockups supplied; must build from SRS/OpenAPI. |
| **Catalog & Inventory** | Sidebar nav item in `00` & `01_web_executive_dashboard.png` | **Does not exist** in PRD, SRS, or OpenAPI | **Unsupported (`HIGH`)** | Remove from Web navigation. |
| **Notifications & Global Insight Search** | Header notification bell; search `"calls, or insights"` | `GET /events/stream` (SSE for recording/job status), `GET /crm/search` (CRM entities only) | **Partial (`MEDIUM`)** | No persisted notification inbox API; no transcript/insight search API. |

---

## 6. Web Implementation Readiness (`apps/web/`)

- **Current Status:** **NOT READY (`BLOCKER`)** — Step 4 remains explicitly blocked until Product Owner resolves design-system conflicts and approves final references.
- **Architectural Strengths in Package:** Semantic pastel highlight concept (high contrast in both light and dark modes), two-column AI Transcript Analysis layout prioritizing readable transcript turns, restrained border-first cards, and `prefers-reduced-motion` / no-3D-in-CRM rules align well with `AGENTS.md` §16 and `CallSync_TDD_v0.1.md` §9.
- **Readiness Blockers for Web:**
  1. Unreconciled palette (`#8D83C7` vs. `#79545E` vs. `#7C3AED` mockups) and green leakage in concept boards.
  2. Typography conflict (`General Sans` vs. confirmed `Geist`) with zero font assets.
  3. Multiple WCAG 2.1 AA contrast failures in `DESIGN_TOKENS.md`.
  4. `IMPLEMENTATION_PLAN.md` Phase 0–2 assumes an existing app; must be rewritten for **greenfield Next.js initialization** (`apps/web/` + `packages/api-contracts/` OpenAPI TypeScript client + BFF cookie auth).
  5. Concept dashboard/transcript screens include unbacked analytics/emotion/share/catalog widgets that violate `AGENTS.md` §5 & §10 (*never fabricate metrics or AI outputs*).

---

## 7. Android Implementation Readiness (`apps/android/`)

- **Current Status:** **DEFERRED & NOT READY (`BLOCKER` on Scope/Architecture)** — Intentionally deferred per project roadmap until Web Admin Dashboard is completed and approved.
- **Architectural & Policy Conflicts in Concept Boards (`02_android_employee_concepts.png`, `03_android_employee_app.png`):**
  1. **Recording Intake Conflict (`BLOCKER`):** Both concepts show a live in-app microphone `"Record Call"` screen (`Tap to start recording`, `00:00:24`, `Recording...`, center phone FAB) and `"Auto upload to CallSync"`. This conflicts with `ADR-001`, `AGENTS.md` §9 & §17, and `CallSync_TDD_v0.1.md` §9, which specify **Android Storage Access Framework (`OpenMultipleDocuments`) manual user-selected recording import** + consent + `WorkManager` upload—never live call recording or silent auto-upload.
  2. **Scope & Token Mismatches:** `02_android_employee_concepts.png` shows `Leads -> My Leads | Team | All` (Employee default role has `assigned` scope only, so `Team`/`All` would show empty or same data), `03_android_employee_app.png` uses green (`Positive (56%)`, `New`), and `Call Insights` needs to bind to `GET /recordings/{id}/intelligence` (`Summary` / `Transcript` / `Coaching` tabs without fabricated sentiment percentages).
  3. **Toolchain Gap:** Host has `Java 21`, but lacks Android SDK, Gradle, and `adb`.

---

## 8. Missing Dependencies or Assets

| Category | Missing Item | Impact |
|---|---|---|
| **Web Workspace & Packages** | `apps/web/package.json`, Next.js, TypeScript, Tailwind CSS, `shadcn/ui`, `lucide-react`, Recharts, GSAP, Lenis, Motion, `packages/api-contracts/` TypeScript OpenAPI codegen | Cannot build or test Web Admin Dashboard until initialized after PO sign-off. |
| **Typography Assets** | `General Sans` font files (if chosen over `Geist`) OR confirmation to use `Geist` (`next/font/google` / `geist` npm package) | `General Sans` is unavailable on Google Fonts/repo and requires licensed `.woff2` files if retained. |
| **Brand & Design Assets** | Official CallSync SVG logo mark, monochrome/dark-mode logos, favicon, finalized Figma/token JSON (`tokens.json`), and dark-mode concept screens | Concept PNGs contain AI-generated logo/avatar artifacts and conflicting palette swatches. |
| **Missing UI Flow Specs** | Wireframes/specs for Login, Org Registration, Forgot/Reset Password, Org Switcher, Employee CSV Import, Custom Fields/Pipelines Admin, Recording Chunked Upload + Job Replay + Legal Hold + Match Review, Human AI Correction/Task Acceptance, Audit Logs, and Support Grants (`ADM-001`) | Step 4 Web requires UI designs for all P0 workflows, not only Executive Dashboard & Transcript Analysis. |
| **Host Tooling** | `pnpm` CLI, PowerShell script execution policy allowance (or `npm.cmd` usage), Android Studio / Android SDK / Gradle / `adb` (when Android phase starts) | `npm.ps1` fails under current PowerShell policy; Android builds cannot run on host yet. |

---

## 9. Conflicts and Risks Summary

| ID | Severity | Area | Conflict / Risk Description |
|---|---|---|---|
| **F-01** | **BLOCKER** | Colour System | `DESIGN_TOKENS.md` (`#8D83C7`) vs. `05_design_system_visual_board.png` (`#79545E` + `#D8C4F6`) vs. rendered mockups (`#7C3AED`-like purple) vs. `SOURCE_PROMPT_ORIGINAL.md` (`#79545E` + `#C8B9A8`). |
| **F-02** | **BLOCKER** | Typography | `General Sans` mandated by design package vs. `Geist` ratified in `SRS DEC-021`/`TDD`/`Folder Structure` vs. `Inter` in original prompt; zero font files in repo. |
| **F-03** | **BLOCKER** | Accessibility (WCAG 2.1 AA) | `brand.primary` (`#8D83C7` w/ white = `3.39:1`), `primary-hover` (`4.48:1`), `text.secondary` (`4.37:1`/`4.06:1`), `text.tertiary` (`2.90:1`), `warning`/`danger`/`info` (`4.31–4.46:1`), `border.default` (`1.23:1`), and dark `#FFFFFF` on `#B7ADEB` (`2.06:1`) fail WCAG 2.1 contrast thresholds. |
| **F-04** | **BLOCKER** | Android & Web Baseline Assumptions | `IMPLEMENTATION_PLAN.md` assumes an existing `apps/web/` app to redesign; Android concepts depict live call recording + auto-upload violating `ADR-001` / `AGENTS.md` §9 & §17 SAF manual import baseline. |
| **F-05** | **HIGH** | AI Transcript Workspace vs. API | Concept depicts `"Real-Time Conversation Analysis"`, `"Scorring"` typo, multi-emotion timeline (`Excitement`/`Hesitation`/`Confidence`), sentiment % donut, unified 5-type keyword highlights, and `Share`/`Download` buttons not supported by `GET /recordings/{id}/intelligence`. |
| **F-06** | **HIGH** | Executive Dashboard vs. Analytics API | Concept depicts daily revenue trend, prior-period comparison deltas, stage-value funnel, `Top Performers` revenue ranking, `Avg. Call Quality 82%`, `48 Coaching Opportunities`, and `Catalog & Inventory`, none of which exist in `GET /analytics/dashboard` or `/analytics/members` (and ranking contradicts `AnalyticsService` disclosure). |
| **F-07** | **HIGH** | Brand Compliance & Image Artifacts | Concept images (`00`, `01_web_executive`, `02_web_ai_transcript`, `03_android`, `04`) repeatedly use green pills/charts despite the explicit no-green rule; `01_web_dashboard_concept.png` has an inverted Y-axis and overlapping header text. |
| **F-08** | **MEDIUM** | Missing P0 Screens & Notifications | Package omits Auth, Recording Upload/Jobs/Legal Hold/Match Review, Human Correction/Approval, Org Admin, Audit, and Support Grants screens; header bell & transcript search lack dedicated inbox/transcript-search endpoints. |
| **F-09** | **MEDIUM** | Pilot Industry Scope Drift | `ANTIGRAVITY_MASTER_PROMPT.md` hardcodes `Education, Retail and Banking` pilot segments whereas `CallSync_PRD.md` (`DISC-001`) marks pilot selection open and `prompts.py` supports `real_estate`, `financial_services`, `education`, `healthcare`, `customer_operations`, `universal`. |
| **F-10** | **LOW** | Package Inventory & Docs | `README.md` omits 3 older PNGs present in `images/`; `03_design_system_board.png` omits `8px` radius; `SOURCE_PROMPT_ORIGINAL.md` retains superseded `Inter`/3D guidance. |

---

## 10. Recommended Corrections (Before Authorizing Step 4)

1. **Resolve Palette & Remove Green Leakage:** Product Owner selects **one** authoritative palette (recommended: keep `DESIGN_TOKENS.md`'s Violet `#8D83C7` base darkened for contrast—e.g., `#6D60AD` primary / `#5B4E99` hover—or formally adopt Plum `#79545E` from `05_design_system_visual_board.png`), retire `01_web_dashboard_concept.png` / `03_design_system_board.png` / `04` or label them archived, and replace every green pill/chart series in reference guidelines with approved `sky`/`violet`/`peach`/`rose`/`status` tokens.
2. **Resolve Typography Decision:** Either confirm **`Geist`** (already ratified in `SRS DEC-021` & `TDD` and available natively in Next.js) or supply licensed **`General Sans`** `.woff2` files and update `SRS`/`TDD`/`AGENTS.md`.
3. **Remediate `DESIGN_TOKENS.md` Contrast & Add Missing Semantic Tokens:**
   - Darken light `brand.primary` to `<= #6D60AD` (`>= 4.5:1` with white text) or define `color.brand.on-primary: #20232A` (`4.65:1` on `#8D83C7`).
   - Specify `color.brand.on-primary: #171920` (`8.52:1`) for dark mode `#B7ADEB`.
   - Darken light `text.secondary` (`#737985` → `<= #5C626E`, `>= 5.5:1`), `text.tertiary` (`#9298A2` → `<= #666C77`, `>= 4.8:1`), `status.warning` / `danger` / `info` (`<= 4.5:1` darkened by ~5–10% lightness), and add `color.border.control` (`>= 3.0:1` against `#FFFFFF` / `#20232C`) for form inputs/checkboxes.
4. **Align AI Transcript & Dashboard Scope to Actual Backend Contracts:**
   - Rename `"Real-Time Conversation Analysis"` → `"AI Call Transcript & Evidence Analysis"` and fix `"Scorring"` typo.
   - Map Transcript Highlights strictly to backend-available claim classifications (`explicit_fact`, `inference`, `recommendation`, `insufficient_evidence`), `objections`, `commitments`, and `recommended_next_steps` with `transcript_start_ms` / `transcript_excerpt` jumps—and render `sentiment_signal` + `sentiment_confidence` truthfully without inventing a multi-emotion curve or per-call percentage donut (unless a backend enhancement is separately approved).
   - Remove `"Catalog & Inventory"`, `"Top Performers"` revenue leaderboard, and unbacked `"82% Avg. Call Quality"`; render `GET /analytics/dashboard` & `/analytics/members` data with mandatory `data_state` (`measured`/`incomplete`/`unavailable`/`zero`) and `limitations` badges per `CallSync_TDD_v0.1.md` §9.
   - Decide whether P0 Executive Dashboard needs a dedicated backend time-series/funnel rollup endpoint before Step 4 or should launch with existing P0 aggregates + client-side pipeline view.
5. **Correct `IMPLEMENTATION_PLAN.md` & Android Concept Specs:**
   - Rewrite `IMPLEMENTATION_PLAN.md` Phase 0–2 for **greenfield Next.js App Router initialization** in `apps/web/` + `packages/api-contracts/` TypeScript client generation + BFF cookie auth, and add explicit route specs for Auth, Recording Upload/Jobs/Legal Hold/Match Review, Human Review/Corrections, Org Admin, Audit, and Support Grants (`ADM-001`), honoring `D-04` (all 4 CRM link IDs sent on `PATCH /recordings/{id}/crm-link`).
   - Update Android concepts to replace `"Record Call"` live mic + `"Auto upload"` with **SAF manual audio import (`OpenMultipleDocuments`)**, file validation, and `WorkManager` resumable upload queue UI.

---

## 11. Proposed Implementation Sequence (After Product Owner Resolution)

1. **Gate 0 — Design & Contract Sign-Off (No Code Yet):** Product Owner resolves `F-01` (canonical palette), `F-02` (`Geist` vs. `General Sans` assets), `F-03` (WCAG contrast-adjusted token table), `F-05`/`F-06` (defer unbacked charts vs. approve small backend analytics/emotion endpoints), and `F-09` (pilot profile alignment).
2. **Gate 1 — Update Governance & Package Baseline:** Update `DESIGN_TOKENS.md`, `IMPLEMENTATION_PLAN.md`, and `ANTIGRAVITY_MASTER_PROMPT.md` cleanly so zero conflicting docs remain.
3. **Gate 2 — Step 4 Phase A (Monorepo Web & Contracts Foundation):** Initialize `packages/api-contracts/` (OpenAPI TypeScript types from `contracts/api/v1/openapi.json`), initialize `apps/web/` (Next.js App Router + TypeScript + Tailwind CSS + `shadcn/ui` + approved font + contrast-verified tokens + Recharts + Motion/GSAP), and implement BFF HTTP-only cookie auth + org-context switcher + RBAC route guards.
4. **Gate 3 — Step 4 Phase B (Core CRM & Governance UI):** Build Dashboard (API-backed KPIs + `data_state` badges + Pipeline view), Accounts/Contacts/Leads/Opportunities (including `PATCH`, archive/unarchive, merge), Activities/Tasks, Organization Admin (Units, Members, Roles, Invitations, Employee CSV Import, Custom Fields, Pipelines), Audit Log, and Support Grant approval (`ADM-001`).
5. **Gate 4 — Step 4 Phase C (Recordings, SSE, & AI Transcript Workspace):** Build Recordings list/upload/jobs/replay/legal-hold/match-candidate review + `PATCH /crm-link` (sending all 4 fields per `D-04`), SSE `/events/stream` live status updates, and the AI Transcript Analysis & Human Review/Corrections workspace grounded strictly in `GET /recordings/{id}/intelligence`.
6. **Gate 5 — Step 4 Phase D (Responsive, Dark Mode if Approved, Motion & QA):** Breakpoint verification, keyboard/WCAG contrast audit, `prefers-reduced-motion` checks, and Product Owner Step 4 sign-off.
7. **Gate 6 — Step 5 (Employee Android App `apps/android/`):** Only after Step 4 Web approval and Android SDK setup, implement Kotlin + Jetpack Compose app strictly adhering to SAF manual import (`OpenMultipleDocuments`), `WorkManager`, and mobile-native Summary/Transcript/Coaching tabs.
