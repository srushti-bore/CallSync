# CallSync Design Reference Package — Validated Baseline

**Primary reference:** [CRM Dashboard Design — Jidan for Zain's Studio](https://dribbble.com/shots/26844445-CRM-Dashboard-Design)  
**Typography:** Geist (`SRS DEC-021`, `CallSync_TDD_v0.1.md`)  
**Token Version:** `DESIGN_TOKENS.md` v0.3  

## Canonical decisions
- **Typography:** `Geist` (`General Sans` and `Inter` are excluded).
- **Themes:** Light theme first; complete semantic dark-theme tokens included.
- **Palette:** Pastel violet/lavender (`#6554A4` light primary / `#C4B8F0` dark primary), pale blue, peach, dusty coral, and rose. **No green brand or decorative accent** (functional `status.success` is strictly semantic and paired with text/icon).
- **Semantic coverage:** Core, status, `claim.*`/`signal.*` transcript highlights, `data_state.*` badges (`measured`, `incomplete`, `unavailable`, `stale`, `zero`), `chart.series.1`–`5`, and `text.placeholder`/`text.disabled` tokens.
- **Motion:** Balanced expressive motion (`Framer Motion`, `GSAP`, `Lenis` on non-nested marketing/editorial surfaces), respecting `prefers-reduced-motion`.
- **Android recording:** Manual SAF (`OpenMultipleDocuments`) file selection/import only (`ADR-001`, `AGENTS.md` §9 & §17).
- **Architecture:** One shared FastAPI backend (`contracts/api/v1/openapi.json` → `packages/api-contracts/`), BFF HTTP-only cookie auth (`TDD §9`), web-first (`apps/web/`), Android (`apps/android/`) separately authorized later.

## Package contents
- `README.md` — package index, canonical decisions, and authority boundaries.
- `DESIGN_TOKENS.md` — canonical v0.3 sRGB tokens (light/dark, status, AI claim highlights, `data_state` badges, chart series, text states, spacing, radii, motion).
- `IMPLEMENTATION_PLAN.md` — greenfield web implementation plan (`packages/api-contracts/` codegen, BFF auth, `AnalyticsService` disclosures, `V-04` backend dependencies, and gated Phase 8 Android workstream).
- `ANTIGRAVITY_MASTER_PROMPT.md` — implementation prompt ready for future PO-authorized Step 4 execution.
- `COMPATIBILITY_REMEDIATION_NOTES.md` — audit traceability covering `F-01`–`F-07` and `V-01`–`V-06`.
- `WCAG_CONTRAST_REPORT.md` — mathematical WCAG 2.1 contrast report across all v0.3 token pairings (plus mandatory browser-QA scope).
- `CALLSYNC_DESIGN_PACKAGE_REMEDIATION_REPORT.md` — final remediation and revalidation audit report.
- `SOURCE_PROMPT_ORIGINAL.md` — original user prompt retained strictly as historical traceability.
- `SOURCE_PROMPT_NOTES.md` — traceability note linking original prompt to package evolution.
- `images/README.md` — per-image authority classification and explicit artifact inventory across all 9 PNGs in `images/`.
- `images/*.png` — 9 preserved concept and historical reference images.

## Authority & implementation status
Where any image in `images/` or historical file conflicts with `DESIGN_TOKENS.md` (v0.3), `IMPLEMENTATION_PLAN.md`, `CallSync_TDD_v0.1.md`, or `contracts/api/v1/openapi.json`, the canonical text tokens and backend OpenAPI contract govern.

**STEP 4 FRONTEND IMPLEMENTATION REMAINS NOT AUTHORIZED.** Obtain explicit Product Owner approval before initializing `apps/web/` or `packages/api-contracts/`.
