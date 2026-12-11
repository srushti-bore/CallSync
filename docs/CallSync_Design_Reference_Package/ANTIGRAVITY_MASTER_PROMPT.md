# ANTIGRAVITY MASTER PROMPT — CALLSYNC WEB DESIGN SYSTEM & FUTURE IMPLEMENTATION

## Current authorization state
This prompt defines the **remediated CallSync design baseline** (`DESIGN_TOKENS.md` v0.3, `IMPLEMENTATION_PLAN.md`, `WCAG_CONTRAST_REPORT.md`, and `images/README.md`).  
**STEP 4 FRONTEND IMPLEMENTATION REMAINS NOT AUTHORIZED.** Do not initialize Next.js, install packages, or modify `apps/web/`, `apps/android/`, `packages/`, or backend code until the Product Owner explicitly authorizes Step 4.

## Exact package location
`docs/CallSync_Design_Reference_Package/`

Read before any future authorized Step 4 work:
- `README.md`
- `DESIGN_TOKENS.md` (v0.3 — canonical token source of truth)
- `IMPLEMENTATION_PLAN.md`
- `WCAG_CONTRAST_REPORT.md`
- `COMPATIBILITY_REMEDIATION_NOTES.md`
- `images/README.md` and `images/` (concept/historical visual guidance only — subordinated to `DESIGN_TOKENS.md` and OpenAPI)

## Product and architecture context
CallSync is a multi-tenant Universal CRM + AI Call Intelligence SaaS:
- **Web (`apps/web/`):** Next.js App Router, React, TypeScript, Tailwind CSS, `shadcn/ui`, `Geist`, `Recharts`, `Framer Motion` (`Motion`), `GSAP`, `Lenis` (marketing/non-nested pages only).
- **Android (`apps/android/`):** Separate later native **Kotlin + Jetpack Compose** workstream (`ADR-001`); manual SAF (`OpenMultipleDocuments`) recording import only.
- **API Contract (`packages/api-contracts/`):** Generated strictly from `contracts/api/v1/openapi.json` (`3.1.0`, `78` paths, `87` schemas) — never maintain a duplicate manual API schema.
- **Auth (`CallSync_TDD_v0.1.md` §9):** Next.js BFF Route Handlers with HTTP-only, `Secure`, `SameSite=Lax` cookies; never expose refresh tokens or privileged keys to browser JS.
- **Backend:** One shared Python/FastAPI + Supabase PostgreSQL + Redis/Celery + Google Gemini (`AIProviderPort`) backend.
- **Pilot industries:** Follow `CallSync_PRD.md` (`DISC-001`) and `backend/modules/ai_orchestration/application/prompts.py` rather than hardcoding unapproved segment lists.

## Visual & accessibility rules (`DESIGN_TOKENS.md` v0.3)
- **Typography:** **Geist** only (`General Sans` and `Inter` are excluded).
- **Theme & Palette:** Light theme first (`#F4F7F9` canvas, `#FFFFFF` card, `#6554A4` primary with `#FFFFFF` text), dark semantic tokens ready (`#171920` canvas, `#20232C` card, `#C4B8F0` primary with `#20232A` dark ink), pastel supporting accents (`lavender`, `sky`, `peach`, `coral`, `rose`).
- **No green brand/decorative accent:** Never use green on brand buttons, decorative cards, KPI deltas, or chart series (`chart.series.1`–`5` use violet, blue, amber, berry/coral, and slate with non-colour markers). `status.success` is strictly semantic and paired with text/icon.
- **Complete Semantic Tokens:** Use `claim.*` / `signal.*` tokens for AI transcript claims, `data_state.*` badges (`measured`, `incomplete`, `unavailable`, `stale`, `zero` — keeping `zero` visually distinct from `unavailable`), and `text.placeholder` / `text.disabled` pairings.
- **Browser Accessibility Gate:** `WCAG_CONTRAST_REPORT.md` verifies token-pair math only; verify rendered hover, focus (`focus.ring`), disabled, placeholder, chart tooltip, keyboard, and `prefers-reduced-motion` states in browser QA.

## Strict API-backed UI & deferred scope boundaries
Map every widget and action to `contracts/api/v1/openapi.json`:
1. **Analytics (`GET /analytics/dashboard`, `GET /analytics/members`):** Always render `data_state`, `coverage_ratio`, `freshness_timestamp`, `limitations`, and `disclosure`. Never present `incomplete` or `unavailable` data as `measured`, and never fabricate metrics, trends, or deltas.
2. **Deferred / Limited Capabilities (Do NOT invent or fake):**
   - **Executive Dashboard pipeline-stage funnel (`V-04.A`):** `GET /crm/opportunities` is capped at `limit <= 100` with no server-side stage-rollup endpoint; do not compute org-wide totals from an incomplete client sample. Deferred/limited until an approved backend summary contract exists.
   - **Header notification bell (`V-04.B`):** `GET /events/stream` delivers live SSE recording/job status only; no persisted notification inbox API exists. Mark persisted inbox as deferred.
   - **Search (`V-04.C`):** `GET /crm/search` searches CRM records only; transcript search is a future backend dependency.
   - **Unsupported Concept Extras:** Do not implement `Catalog & Inventory`, `Top Performers` revenue ranking, daily revenue series, period deltas, `Real-Time Conversation Analysis`, multi-emotion timeline (`Excitement`/`Hesitation`/`Confidence`), sentiment % donut, numeric `82%` quality score, unified 5-category highlight enum, or `Share`/`Download` buttons.
3. **Recordings & Review (`D-02`, `D-04`):** Send all four link fields (`account_id`, `contact_id`, `lead_id`, `opportunity_id`) on `PATCH /recordings/{id}/crm-link`; disable re-review on non-`pending` match candidates; keep immutable `original_ai_output` separate from `human_corrections`.

## Execution gates (only after explicit Product Owner Step 4 authorization)
Follow `IMPLEMENTATION_PLAN.md` Phases 1–9 sequentially (`packages/api-contracts/` + `apps/web/` greenfield foundation → BFF shell & auth → Core CRM → API-backed Dashboard → Transcript & Review → Recordings/Admin → Responsive/Theme/Motion → Phase 9 QA & browser WCAG validation). Preserve `AGENTS.md` and all existing repo changes. Android (`Phase 8`) requires separate authorization.
