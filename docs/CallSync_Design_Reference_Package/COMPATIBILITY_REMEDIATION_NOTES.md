# Compatibility & Validation Remediation Notes

**Status:** All `V-01`–`V-06` findings from `CALLSYNC_DESIGN_PACKAGE_VALIDATION_REPORT.md` addressed in package documentation (`DESIGN_TOKENS.md` v0.3). Step 4 remains **NOT authorized**.

## 1. Prior Audit Remediation (`F-01`–`F-07`)

| Finding | Resolution Status | Summary |
|---|---|---|
| `F-01` palette conflict | **Resolved** | `DESIGN_TOKENS.md` is the single canonical palette (violet/lavender, sky, peach, coral, rose); green removed from brand/decorative guidance. |
| `F-02` font conflict | **Resolved** | `Geist` is canonical across all active docs; `General Sans` and `Inter` excluded. |
| `F-03` contrast failures | **Resolved** | Core, border, focus, status, highlight, badge, placeholder, and chart tokens adjusted and verified mathematically in `WCAG_CONTRAST_REPORT.md`. |
| `F-04` greenfield & Android SAF | **Resolved** | `IMPLEMENTATION_PLAN.md` targets greenfield `apps/web/` initialization; Android locked to Kotlin + Jetpack Compose + SAF (`OpenMultipleDocuments`) manual import. |
| `F-05` / `F-06` API scope mismatches | **Resolved** | Unsupported AI metrics/charts/buttons, unsupported analytics trends/deltas/leaderboards, and `Catalog & Inventory` removed/deferred. |
| `F-07` concept image conflicts | **Clarified (`V-01`)** | Prior note overstated image recolouring; see Section 2 (`V-01`) below for accurate status. |

## 2. Validation Report Remediation (`V-01`–`V-06`)

| Finding | Severity | Remediation Applied |
|---|---|---|
| **`V-01`** Visual assets vs. remediation note | Medium | Rather than distorting raster UI PNGs, all 9 original/concept PNGs are preserved intact and accurately cataloged in `images/README.md`. Explicitly documented that partial green/teal hues (`01`, `02`, `03`), `"Catalog & Inventory"` (`01`), `"Scorring"` / `"Real-Time"` / emotion curve / `Share` & `Download` (`02`), `"Record Call"` live mic UI (`03`), and `General Sans` / `#79545E` (`05`, `00`) **still exist visually inside those PNGs** and are non-authoritative—only `DESIGN_TOKENS.md` v0.3 and OpenAPI govern implementation. |
| **`V-02`** Missing semantic tokens | Medium | Updated `DESIGN_TOKENS.md` to v0.3 restoring/defining **AI claim & signal highlight tokens** (`claim.explicit_fact`, `claim.inference`, `claim.recommendation`, `claim.insufficient_evidence`, `signal.objection`, `signal.commitment`), **Analytics `data_state` badge tokens** (`measured`, `incomplete`, `unavailable`, `stale`, `zero` with distinct `zero` vs. `unavailable` treatment), **5 non-green `chart.series.1`–`5` tokens** with non-colour markers, and **`text.placeholder` / `text.disabled`** light/dark pairings. Recalculated all pairs in `WCAG_CONTRAST_REPORT.md`. |
| **`V-03`** Plan & architecture details | Medium | Updated `IMPLEMENTATION_PLAN.md` with `packages/api-contracts/` OpenAPI TypeScript codegen workflow, essential (`Next.js`, `Tailwind`, `shadcn/ui`, `Geist`, `Recharts`) vs. motion (`Framer Motion`, `GSAP`, `Lenis`) dependencies, `CallSync_TDD_v0.1.md` §9 BFF HTTP-only/Secure cookie auth handling, and mandatory `AnalyticsService` `data_state`/`limitations`/`disclosure` rendering. |
| **`V-04`** Scoped backend dependencies | Medium | Explicitly documented in `IMPLEMENTATION_PLAN.md` & `ANTIGRAVITY_MASTER_PROMPT.md`: **(A)** `GET /crm/opportunities` (`limit <= 100`) cannot power org-wide pipeline-stage funnel totals (deferred/limited pending backend rollup endpoint); **(B)** `GET /events/stream` is live SSE status only, not a persisted notification inbox (deferred); **(C)** `GET /crm/search` covers CRM records only; transcript search is a future backend dependency. |
| **`V-05`** Master prompt leftover text | Low | Removed the obsolete `"Package correction task (authorized now)"` block from `ANTIGRAVITY_MASTER_PROMPT.md` so it serves cleanly as the future PO-gated implementation prompt. |
| **`V-06`** `README.md` contents list | Low | Updated `README.md` to list all package files including `SOURCE_PROMPT_NOTES.md`, `images/README.md`, and `CALLSYNC_DESIGN_PACKAGE_REMEDIATION_REPORT.md`. |
