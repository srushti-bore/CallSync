# CallSync Design Tokens
**Version:** 0.3 — Validation remediation pass (V-02 complete semantic token set)  
**Primary visual reference:** [CRM Dashboard Design — Jidan for Zain's Studio](https://dribbble.com/shots/26844445-CRM-Dashboard-Design)  
**Typography decision:** Geist  
**Status:** Corrected canonical token baseline for final Product Owner review; not authorization to implement Step 4.

## 1. Canonical decisions
- Product visual personality: premium hybrid — modern editorial, distinctive, operationally clear.
- Typography: **Geist**, matching existing CallSync architecture decisions (`SRS DEC-021`, `TDD §2 & §9`). General Sans and Inter are not active design-system choices.
- Light theme: first web implementation target.
- Dark theme: supported by complete semantic token definitions; tune and validate in browser when enabled.
- Brand accents: pastel violet/lavender, pale blue, peach, dusty coral, and rose.
- **No green brand accent**. Green must not be used for decorative cards, brand buttons, charts, KPI deltas, or navigation highlights. Functional `status.success` is strictly semantic and must always be paired with text/icon.
- Balanced dashboard density and generous, consistent spacing.
- Balanced expressive motion (`Framer Motion`, with `GSAP` / `Lenis` only where justified); respect `prefers-reduced-motion`.
- Android recording remains manual file selection/import using Android Storage Access Framework (SAF), following `ADR-001` and `AGENTS.md` §9 & §17. No automatic microphone recording or background call capture is implied.

## 2. Reference interpretation
Use the selected Dribbble reference for information architecture and visual hierarchy: KPI overview, pipeline/deals, activity, and compact navigation. Do not copy its branding, exact screen, content, metrics, or layout pixel-for-pixel.

The user-provided AI Transcript Analysis screenshot (`images/04_user_provided_ai_transcript_analysis_reference.png`) is a **functional layout inspiration only**. It is not an authoritative source for unsupported metrics, emotion taxonomies, sentiment percentages, or API capabilities.

---

## 3. Canonical colour tokens — sRGB

### 3.1 Core Light theme
| Token | HEX | Intended use |
|---|---|---|
| `brand.primary` | `#6554A4` | Primary button fill, active controls, primary emphasis |
| `brand.primary-hover` | `#58478F` | Hover / pressed primary |
| `brand.on-primary` | `#FFFFFF` | Text/icon on `brand.primary` & `brand.primary-hover` |
| `brand.primary-soft` | `#EEEAF8` | Selected nav items and subtle emphasis surfaces |
| `accent.lavender` | `#DCD5F0` | Secondary pastel surface |
| `accent.sky` | `#BFD5E6` | Supporting pale blue accent |
| `accent.sky-soft` | `#EAF2F8` | Information surface |
| `accent.peach` | `#EBC9A7` | Supporting warm accent |
| `accent.peach-soft` | `#FBF0E5` | Warm pastel surface |
| `accent.coral` | `#D99B91` | Secondary attention accent |
| `accent.rose` | `#E5C6D0` | Supporting pastel accent |
| `surface.canvas` | `#F4F7F9` | App background |
| `surface.default` | `#FFFFFF` | Cards and primary panels |
| `surface.subtle` | `#F7F8FA` | Secondary panels |
| `surface.disabled` | `#F1F3F6` | Disabled control / input fill |
| `text.primary` | `#20232A` | Primary text |
| `text.secondary` | `#59616D` | Secondary text |
| `text.tertiary` | `#626B78` | Metadata / helper text |
| `text.placeholder` | `#626B78` | Input placeholder text (`>= 4.5:1` on `#FFFFFF`) |
| `text.disabled` | `#6E7682` | Disabled control label (paired with `disabled` / `aria-disabled` & `surface.disabled`) |
| `border.default` | `#767E89` | Visible interactive control boundary (`>= 3:1`) |
| `border.subtle` | `#D9DEE6` | Decorative card dividers only |
| `border.disabled` | `#9BA3AE` | Disabled input/button boundary |
| `focus.ring` | `#6554A4` | Keyboard focus indicator (`>= 3:1` on light surfaces) |

### 3.2 Core Dark theme
| Token | HEX | Intended use |
|---|---|---|
| `brand.primary` | `#C4B8F0` | Primary action surface |
| `brand.primary-hover` | `#D2C9F5` | Hover / pressed primary |
| `brand.on-primary` | `#20232A` | Dark ink text/icon on `brand.primary` & `brand.primary-hover` (never white text) |
| `brand.primary-soft` | `#39334F` | Selected surface |
| `accent.lavender` | `#62577F` | Secondary surface |
| `accent.sky` | `#83AFCB` | Supporting pale blue accent |
| `accent.sky-soft` | `#293B49` | Information surface |
| `accent.peach` | `#D6AA82` | Warm accent |
| `accent.peach-soft` | `#45372B` | Warm surface |
| `accent.coral` | `#C9877E` | Secondary attention accent |
| `accent.rose` | `#A97E91` | Supporting accent |
| `surface.canvas` | `#171920` | App background |
| `surface.default` | `#20232C` | Cards and primary panels |
| `surface.subtle` | `#282C36` | Secondary panels |
| `surface.disabled` | `#262A34` | Disabled control / input fill |
| `text.primary` | `#F3F2F7` | Primary text |
| `text.secondary` | `#C4C6CF` | Secondary text |
| `text.tertiary` | `#B1B5C0` | Metadata / helper text |
| `text.placeholder` | `#9CA1AE` | Input placeholder text (`>= 4.5:1` on `#20232C` & `#282C36`) |
| `text.disabled` | `#8D93A1` | Disabled control label (paired with `disabled` / `aria-disabled` & `surface.disabled`) |
| `border.default` | `#777D89` | Visible interactive control boundary (`>= 3:1`) |
| `border.subtle` | `#414652` | Decorative card dividers only |
| `border.disabled` | `#6A707E` | Disabled input/button boundary |
| `focus.ring` | `#C4B8F0` | Keyboard focus indicator (`>= 3:1` on dark surfaces) |

### 3.3 Functional status colours
Status colours are strictly semantic, never brand identity. Always pair status colour with explicit label and icon:
| Token | Light foreground | Light surface | Dark foreground | Dark surface |
|---|---|---|---|---|
| `status.success` | `#245B48` | `#E7F3ED` | `#A9D8C2` | `#263D35` |
| `status.warning` | `#805018` | `#FBF0DF` | `#F0C58C` | `#453722` |
| `status.danger` | `#963F4A` | `#F8E9EB` | `#E6A4AC` | `#482E35` |
| `status.info` | `#315D83` | `#E8F1F8` | `#A8CBE6` | `#293B49` |

### 3.4 AI claim & signal highlight tokens (Contract-Grounded)
Aligned strictly with `CallAnalysisOutputSchema` (`backend/modules/ai_orchestration/ports/ai_provider.py`): claim classifications (`explicit_fact`, `inference`, `recommendation`, `insufficient_evidence`) and extracted lists (`objections`, `commitments`). Do not invent unsupported categories (e.g., emotion timeline curves or unified 5-category keyword enums). Always pair highlights with an explicit badge/icon label, never colour alone.

| Token | Backend Field / Classification | Light bg | Light fg | Light border | Dark bg | Dark fg | Dark border |
|---|---|---|---|---|---|---|---|
| `claim.explicit_fact` | `classification="explicit_fact"` | `#E8F1F8` | `#1E3E5C` | `#6389A8` | `#253746` | `#D8EAF8` | `#6590B4` |
| `claim.inference` | `classification="inference"` | `#EEEAF8` | `#3E316E` | `#8878BD` | `#342E4B` | `#E5DFFC` | `#8C7EC2` |
| `claim.recommendation` | `classification="recommendation"` / `recommended_next_steps` | `#FBF0E5` | `#5F3A16` | `#B58042` | `#423325` | `#F7E3CE` | `#B6874E` |
| `claim.insufficient_evidence` | `classification="insufficient_evidence"` / `insufficient_evidence_flags` | `#F1F3F6` | `#454C57` | `#767E89` | `#2C303A` | `#DCE0E7` | `#767D89` |
| `signal.objection` | `objections[]` | `#F8E9EB` | `#6D2B34` | `#BA6873` | `#462B31` | `#F6DADF` | `#B46D76` |
| `signal.commitment` | `commitments[]` | `#F4EFE8` | `#473929` | `#9E8569` | `#3B3227` | `#EFE5D8` | `#9B8972` |

### 3.5 Analytics data-state badge tokens (`CallSync_TDD_v0.1.md` §9 & `AnalyticsService`)
Every KPI card and chart must surface an explicit `data_state` badge with icon + label. **`data_state.zero` (authoritative count of `0`) must remain visually distinct from `data_state.unavailable` (missing/ineligible data).**

| Token | Semantic Meaning | Light bg | Light fg | Light border | Dark bg | Dark fg | Dark border | Required Non-Colour Cue |
|---|---|---|---|---|---|---|---|---|
| `data_state.measured` | Complete scope coverage (`coverage_ratio == 1.0`) | `#E8F1F8` | `#254C6E` | `#6389A8` | `#243849` | `#CFE5F7` | `#6590B4` | `"Measured"` label + check/shield icon |
| `data_state.incomplete` | Partial recording/AI coverage (`0 < coverage_ratio < 1.0`) | `#FBF0DF` | `#6E4312` | `#B58042` | `#44341E` | `#F6DFBE` | `#B6874E` | `"Incomplete"` label + partial/warning icon + `limitations` tooltip |
| `data_state.unavailable` | No eligible source records (`total_recordings == 0`) or metric unavailable | `#F8E9EB` | `#7A2E38` | `#BA6873` | `#462C33` | `#F5D6DA` | `#B46D76` | `"Unavailable"` label + slash/unavailable icon |
| `data_state.stale` | Cached/delayed snapshot past freshness window | `#F4EEF8` | `#4E356B` | `#9478B5` | `#382D47` | `#E6DAF5` | `#9179B0` | `"Stale"` label + clock icon + `freshness_timestamp` |
| `data_state.zero` | Verified measured total of `0` (`crm.data_state == "zero"`) | `#F1F3F6` | `#404652` | `#767E89` | `#2C303A` | `#D8DCE5` | `#767D89` | `"Zero (0)"` label + `MinusCircle` / `0` cue |

### 3.6 Chart series tokens (No green decorative series)
Series colours are selected for hue and luminance separation (`>= 4.19:1` against `#FFFFFF` in light mode; `>= 7.14:1` against `#20232C` in dark mode) without decorative green. Always pair multi-series charts with direct labels, distinct stroke dash patterns or point marker shapes, and interactive legend toggles.

| Token | Light HEX | Dark HEX | Hue Family | Non-Colour Marker / Stroke Cue |
|---|---|---|---|---|
| `chart.series.1` | `#6554A4` | `#C4B8F0` | Primary Violet | Solid stroke / circle marker |
| `chart.series.2` | `#3B6E9C` | `#89BCE6` | Steel Sky Blue | Dashed (`6 3`) / square marker |
| `chart.series.3` | `#B36A2E` | `#E8B282` | Warm Amber | Dotted (`2 3`) / triangle marker |
| `chart.series.4` | `#A84A5C` | `#E69AA8` | Dusty Berry / Rose | Dash-dot (`8 3 2 3`) / diamond marker |
| `chart.series.5` | `#5E6775` | `#AEB4C0` | Cool Neutral Slate | Long-dash (`10 4`) / cross marker |

### 3.7 Required contrast pairings
- Light primary button: `brand.on-primary` (`#FFFFFF`) on `brand.primary` (`#6554A4`) = `6.25:1`.
- Dark primary button: `brand.on-primary` (`#20232A`) on `brand.primary` (`#C4B8F0`) = `8.58:1`.
- Body text: `#20232A` on `#FFFFFF` (`15.73:1`) or `#F4F7F9` (`14.62:1`) in light mode; `#F3F2F7` on `#171920` (`15.76:1`) or `#20232C` (`14.09:1`) in dark mode.
- Secondary, tertiary, placeholder, border, badge, and chart-series colours must not rely on unverified CSS opacity.
- Decorative `border.subtle` dividers must not replace `border.default` on interactive controls.

**Accessibility gate:** Mathematically verified contrast ratios are documented in `WCAG_CONTRAST_REPORT.md`; live browser validation of hover, focus, disabled, placeholder, chart tooltips, and status states remains mandatory in Step 4 Phase 9.

---

## 4. Typography — Geist
- Family: **Geist**. Reuse the repository's documented Geist setup when Step 4 frontend initialization is authorized.
- Do not add General Sans or Inter as a competing default.
- Page title: 28–32px, weight 600, line-height 1.2.
- Section heading: 18–20px, weight 600.
- Card heading: 14–16px, weight 600.
- Body: 14–15px, weight 400–500, line-height 1.45–1.55.
- Supporting text: 12–13px, weight 400.
- Metadata: 12px minimum where practical; avoid low-contrast tiny labels.
- KPI values: 26–34px, weight 600; tabular numerals (`font-variant-numeric: tabular-nums`).
- Use sentence case; avoid unnecessary uppercase labels.

## 5. Spacing and layout
Base unit: 4px.
| Token | Value |
|---|---:|
| `space.1` | 4px |
| `space.2` | 8px |
| `space.3` | 12px |
| `space.4` | 16px |
| `space.5` | 20px |
| `space.6` | 24px |
| `space.8` | 32px |
| `space.10` | 40px |
| `space.12` | 48px |
| `space.16` | 64px |

- Desktop content gutters: 28–36px.
- Major section separation: 24–32px.
- Large card padding: 20–24px; compact card padding: 16–20px.
- Sidebar width target: 240–256px, subject to shell review.
- Use responsive 12-column grid where appropriate.
- Avoid nested cards unless they represent a meaningful grouping.
- Do not compress content just to fit more cards into one row.
- Tables should remain information-rich but readable; tune row height to content and accessibility.

## 6. Shape, borders and elevation
| Token | Value |
|---|---|
| `radius.sm` | 8px |
| `radius.md` | 12px |
| `radius.lg` | 16px |
| `radius.xl` | 20px |
| `radius.pill` | 999px |
| `border.width.default` | 1px |
| `shadow.card` | `0 2px 12px rgba(25, 31, 45, 0.045)` |
| `shadow.popover` | `0 12px 32px rgba(25, 31, 45, 0.12)` |

Use borders as primary separation; shadows are secondary and restrained. Avoid glassmorphism, neon, glow effects, and excessive rounding.

## 7. Component language
- Sidebar: grouped navigation, modest icons, quiet inactive state, and clear selected state (`brand.primary-soft`).
- Header: compact CRM search, SSE live-status bell (clearly distinct from a persisted inbox), workspace switcher, and profile controls.
- KPI: label, actual metric, period context, and `data_state` badge (`measured`, `incomplete`, `unavailable`, `stale`, `zero`); no fabricated delta.
- Charts: accessible axes, labels, legends, non-colour cues, and `chart.series.1`–`5`.
- Pipeline: stage labels/counts/values only when supplied by an approved API contract.
- Tables: clear row hierarchy, aligned numeric columns, and responsive overflow.
- Drawers: entity summary and chronological activity where supported.
- Forms: explicit labels, visible focus (`focus.ring`), validation, placeholder (`text.placeholder`), and disabled (`text.disabled`/`surface.disabled`) states.
- Design loading, empty, error, and permission-denied states intentionally.

## 8. AI transcript-analysis visual language
Web:
- Transcript is the primary reading surface.
- Speaker-labelled timestamped segments (`segments[]`: `speaker_label`, `start_ms`, `end_ms`, `text`, `confidence`).
- Render backend-provided `summary`, `sentiment_signal`, `claims[]`, `objections[]`, `commitments[]`, `recommended_next_steps[]`, and `industry_evaluation` using Section 3.4 tokens.
- Human corrections (`POST /recordings/{id}/corrections`) and task acceptance (`POST /recordings/{id}/suggested-tasks/{idx}/accept`) must follow existing review API contracts and preserve immutable original AI outputs.
- Do not invent emotion categories, multi-emotion timelines, sentiment percentages, call-quality scores, or export/share actions.

Android:
- Native mobile sections (`Summary`, `Transcript`, `Coaching`), subject to supported API data.
- Readable speaker turns, timestamps, and expandable evidence excerpts.
- Compact key moments; never shrink the desktop layout.
- No fabricated transcript or AI analysis.

## 9. Android recording constraints
- Recording workflow is manual selection/import using Android Storage Access Framework (`OpenMultipleDocuments`), following `ADR-001` and `AGENTS.md` §9 & §17.
- Do not design or implement automatic microphone call recording, live mic capture, background recording discovery, or automatic upload from microphone.
- UI may show file selection, upload progress, retry, processing status, and result states only as supported by current contracts.

## 10. Motion
Balanced expressive:
- Page/panel transitions: 160–240ms (`Framer Motion`).
- Dialog/drawer: 180–260ms (`Framer Motion`).
- KPI animation only for real values (`GSAP` where timeline control adds clear value).
- Chart animation on first reveal or meaningful data change, not every rerender.
- `Lenis` only on marketing/editorial pages; excluded from nested operational CRM tables/drawers.
- Subtle hover/focus feedback; respect `prefers-reduced-motion`.
- No constant floating backgrounds, excessive parallax, or decorative 3D in operational CRM.

## 11. Responsive and platform rules
- Web desktop: full sidebar and balanced multi-column analytics.
- Tablet: collapsible navigation and adaptive columns.
- Mobile web: single-column reflow and no horizontal page overflow.
- Android: Kotlin + Jetpack Compose native UI; share semantic tokens, not web markup or desktop dimensions.

## 12. Implementation constraints
These are proposed design tokens. Before coding, inspect the repo and map them into the approved architecture. Do not create a parallel token system. Do not start Step 4 until the Product Owner explicitly authorizes it.
