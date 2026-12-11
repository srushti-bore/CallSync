# WCAG 2.1 AA Contrast Report

**Token Baseline:** `DESIGN_TOKENS.md` v0.3  
**Method:** Mathematically computed using the WCAG 2.1 sRGB relative-luminance contrast formula (`(L1 + 0.05) / (L2 + 0.05)`).  
**Thresholds:** Normal text `>= 4.5:1`; Large text (`>= 18pt` / `14pt bold`) and meaningful non-text UI controls/boundaries/charts `>= 3.0:1`.

> **Important Scope Boundary:** This report verifies **mathematical token-pair contrast only**. It is **NOT** a full WCAG accessibility certification. Browser-rendered validation of hover, focus-visible outlines, disabled visuals, placeholders, chart tooltips, keyboard navigation, screen-reader semantics, and `prefers-reduced-motion` remains mandatory in Step 4 Phase 9.

---

## 1. Core Text, Interactive Controls, Borders & Focus Indicators

| Pair Description | Theme | Foreground Token (`HEX`) | Background Token (`HEX`) | Ratio | WCAG 2.1 Requirement | Result |
|---|---|---|---:|---:|---|---|
| Primary button text | Light | `brand.on-primary` (`#FFFFFF`) | `brand.primary` (`#6554A4`) | **6.25:1** | Normal text `>= 4.5:1` | **PASS** |
| Primary button hover text | Light | `brand.on-primary` (`#FFFFFF`) | `brand.primary-hover` (`#58478F`) | **7.74:1** | Normal text `>= 4.5:1` | **PASS** |
| Body text on card | Light | `text.primary` (`#20232A`) | `surface.default` (`#FFFFFF`) | **15.73:1** | Normal text `>= 4.5:1` | **PASS** |
| Body text on canvas | Light | `text.primary` (`#20232A`) | `surface.canvas` (`#F4F7F9`) | **14.62:1** | Normal text `>= 4.5:1` | **PASS** |
| Secondary text on card | Light | `text.secondary` (`#59616D`) | `surface.default` (`#FFFFFF`) | **6.26:1** | Normal text `>= 4.5:1` | **PASS** |
| Secondary text on canvas | Light | `text.secondary` (`#59616D`) | `surface.canvas` (`#F4F7F9`) | **5.82:1** | Normal text `>= 4.5:1` | **PASS** |
| Tertiary text on card | Light | `text.tertiary` (`#626B78`) | `surface.default` (`#FFFFFF`) | **5.39:1** | Normal text `>= 4.5:1` | **PASS** |
| Tertiary text on canvas | Light | `text.tertiary` (`#626B78`) | `surface.canvas` (`#F4F7F9`) | **5.01:1** | Normal text `>= 4.5:1` | **PASS** |
| Input placeholder on card | Light | `text.placeholder` (`#626B78`) | `surface.default` (`#FFFFFF`) | **5.39:1** | Normal text `>= 4.5:1` | **PASS** |
| Disabled control label | Light | `text.disabled` (`#6E7682`) | `surface.disabled` (`#F1F3F6`) | **4.13:1** | SC 1.4.3 exempt for inactive UI; pair with `disabled`/`aria-disabled` | **EXEMPT (Readable)** |
| Control boundary on card | Light | `border.default` (`#767E89`) | `surface.default` (`#FFFFFF`) | **4.10:1** | Non-text UI `>= 3.0:1` | **PASS** |
| Focus indicator on card | Light | `focus.ring` (`#6554A4`) | `surface.default` (`#FFFFFF`) | **6.25:1** | Non-text UI `>= 3.0:1` | **PASS** |
| Primary button text | Dark | `brand.on-primary` (`#20232A`) | `brand.primary` (`#C4B8F0`) | **8.58:1** | Normal text `>= 4.5:1` | **PASS** |
| Primary button hover text | Dark | `brand.on-primary` (`#20232A`) | `brand.primary-hover` (`#D2C9F5`) | **10.05:1** | Normal text `>= 4.5:1` | **PASS** |
| Body text on canvas | Dark | `text.primary` (`#F3F2F7`) | `surface.canvas` (`#171920`) | **15.76:1** | Normal text `>= 4.5:1` | **PASS** |
| Body text on card | Dark | `text.primary` (`#F3F2F7`) | `surface.default` (`#20232C`) | **14.09:1** | Normal text `>= 4.5:1` | **PASS** |
| Secondary text on canvas | Dark | `text.secondary` (`#C4C6CF`) | `surface.canvas` (`#171920`) | **10.30:1** | Normal text `>= 4.5:1` | **PASS** |
| Secondary text on card | Dark | `text.secondary` (`#C4C6CF`) | `surface.default` (`#20232C`) | **9.21:1** | Normal text `>= 4.5:1` | **PASS** |
| Tertiary text on canvas | Dark | `text.tertiary` (`#B1B5C0`) | `surface.canvas` (`#171920`) | **8.56:1** | Normal text `>= 4.5:1` | **PASS** |
| Tertiary text on card | Dark | `text.tertiary` (`#B1B5C0`) | `surface.default` (`#20232C`) | **7.65:1** | Normal text `>= 4.5:1` | **PASS** |
| Input placeholder on card | Dark | `text.placeholder` (`#9CA1AE`) | `surface.default` (`#20232C`) | **6.07:1** | Normal text `>= 4.5:1` | **PASS** |
| Input placeholder on subtle | Dark | `text.placeholder` (`#9CA1AE`) | `surface.subtle` (`#282C36`) | **5.40:1** | Normal text `>= 4.5:1` | **PASS** |
| Disabled control label | Dark | `text.disabled` (`#8D93A1`) | `surface.disabled` (`#262A34`) | **4.66:1** | SC 1.4.3 exempt; exceeds 4.5:1 | **EXEMPT (PASS >=4.5)** |
| Control boundary on card | Dark | `border.default` (`#777D89`) | `surface.default` (`#20232C`) | **3.80:1** | Non-text UI `>= 3.0:1` | **PASS** |
| Focus indicator on card | Dark | `focus.ring` (`#C4B8F0`) | `surface.default` (`#20232C`) | **8.56:1** | Non-text UI `>= 3.0:1` | **PASS** |

---

## 2. Functional Status Colours (`text` + `icon` mandatory)

| Status | Theme | Foreground (`HEX`) | Surface (`HEX`) | Fg/Bg Ratio | WCAG Requirement | Result |
|---|---|---|---:|---:|---|---|
| `status.success` | Light | `#245B48` | `#E7F3ED` | **6.92:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.warning` | Light | `#805018` | `#FBF0DF` | **6.05:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.danger` | Light | `#963F4A` | `#F8E9EB` | **5.74:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.info` | Light | `#315D83` | `#E8F1F8` | **6.07:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.success` | Dark | `#A9D8C2` | `#263D35` | **7.38:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.warning` | Dark | `#F0C58C` | `#453722` | **7.17:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.danger` | Dark | `#E6A4AC` | `#482E35` | **5.98:1** | Normal text `>= 4.5:1` | **PASS** |
| `status.info` | Dark | `#A8CBE6` | `#293B49` | **6.80:1** | Normal text `>= 4.5:1` | **PASS** |

---

## 3. AI Claim & Signal Highlight Tokens (Transcript Workspace)

| Token | Theme | Foreground (`HEX`) | Background (`HEX`) | Fg/Bg Ratio | Border vs. Card Ratio | Result |
|---|---|---|---|---:|---:|---|
| `claim.explicit_fact` | Light | `#1E3E5C` | `#E8F1F8` | **9.67:1** | **3.70:1** (`#6389A8` / `#FFFFFF`) | **PASS** |
| `claim.inference` | Light | `#3E316E` | `#EEEAF8` | **9.50:1** | **3.84:1** (`#8878BD` / `#FFFFFF`) | **PASS** |
| `claim.recommendation` | Light | `#5F3A16` | `#FBF0E5` | **8.89:1** | **3.43:1** (`#B58042` / `#FFFFFF`) | **PASS** |
| `claim.insufficient_evidence` | Light | `#454C57` | `#F1F3F6` | **7.79:1** | **4.10:1** (`#767E89` / `#FFFFFF`) | **PASS** |
| `signal.objection` | Light | `#6D2B34` | `#F8E9EB` | **8.73:1** | **3.95:1** (`#BA6873` / `#FFFFFF`) | **PASS** |
| `signal.commitment` | Light | `#473929` | `#F4EFE8` | **9.74:1** | **3.49:1** (`#9E8569` / `#FFFFFF`) | **PASS** |
| `claim.explicit_fact` | Dark | `#D8EAF8` | `#253746` | **9.95:1** | **4.63:1** (`#6590B4` / `#20232C`) | **PASS** |
| `claim.inference` | Dark | `#E5DFFC` | `#342E4B` | **9.94:1** | **4.39:1** (`#8C7EC2` / `#20232C`) | **PASS** |
| `claim.recommendation` | Dark | `#F7E3CE` | `#423325` | **9.72:1** | **4.91:1** (`#B6874E` / `#20232C`) | **PASS** |
| `claim.insufficient_evidence` | Dark | `#DCE0E7` | `#2C303A` | **9.97:1** | **3.78:1** (`#767D89` / `#20232C`) | **PASS** |
| `signal.objection` | Dark | `#F6DADF` | `#462B31` | **9.70:1** | **4.03:1** (`#B46D76` / `#20232C`) | **PASS** |
| `signal.commitment` | Dark | `#EFE5D8` | `#3B3227` | **10.09:1** | **4.64:1** (`#9B8972` / `#20232C`) | **PASS** |

---

## 4. Data-State Badge Tokens (`AnalyticsService` / `TDD §9`)

| Token | Theme | Foreground (`HEX`) | Background (`HEX`) | Fg/Bg Ratio | Border vs. Card Ratio | Result |
|---|---|---|---|---:|---:|---|
| `data_state.measured` | Light | `#254C6E` | `#E8F1F8` | **7.86:1** | **3.70:1** (`#6389A8` / `#FFFFFF`) | **PASS** |
| `data_state.incomplete` | Light | `#6E4312` | `#FBF0DF` | **7.53:1** | **3.43:1** (`#B58042` / `#FFFFFF`) | **PASS** |
| `data_state.unavailable` | Light | `#7A2E38` | `#F8E9EB` | **7.84:1** | **3.95:1** (`#BA6873` / `#FFFFFF`) | **PASS** |
| `data_state.stale` | Light | `#4E356B` | `#F4EEF8` | **9.01:1** | **3.74:1** (`#9478B5` / `#FFFFFF`) | **PASS** |
| `data_state.zero` | Light | `#404652` | `#F1F3F6` | **8.53:1** | **4.10:1** (`#767E89` / `#FFFFFF`) | **PASS** |
| `data_state.measured` | Dark | `#CFE5F7` | `#243849` | **9.33:1** | **4.63:1** (`#6590B4` / `#20232C`) | **PASS** |
| `data_state.incomplete` | Dark | `#F6DFBE` | `#44341E` | **9.24:1** | **4.91:1** (`#B6874E` / `#20232C`) | **PASS** |
| `data_state.unavailable` | Dark | `#F5D6DA` | `#462C33` | **9.30:1** | **4.03:1** (`#B46D76` / `#20232C`) | **PASS** |
| `data_state.stale` | Dark | `#E6DAF5` | `#382D47` | **9.61:1** | **4.16:1** (`#9179B0` / `#20232C`) | **PASS** |
| `data_state.zero` | Dark | `#D8DCE5` | `#2C303A` | **9.61:1** | **3.78:1** (`#767D89` / `#20232C`) | **PASS** |

---

## 5. Chart Series Tokens (`chart.series.1`–`5`, Non-Colour Cues Required)

| Series Token | Theme | Series HEX | Surface (`HEX`) | Ratio | WCAG Non-Text `>= 3:1` | Result |
|---|---|---|---:|---:|---|---|
| `chart.series.1` | Light | `#6554A4` | `#FFFFFF` | **6.25:1** | `>= 3.0:1` | **PASS** |
| `chart.series.2` | Light | `#3B6E9C` | `#FFFFFF` | **5.39:1** | `>= 3.0:1` | **PASS** |
| `chart.series.3` | Light | `#B36A2E` | `#FFFFFF` | **4.19:1** | `>= 3.0:1` | **PASS** |
| `chart.series.4` | Light | `#A84A5C` | `#FFFFFF` | **5.53:1** | `>= 3.0:1` | **PASS** |
| `chart.series.5` | Light | `#5E6775` | `#FFFFFF` | **5.72:1** | `>= 3.0:1` | **PASS** |
| `chart.series.1` | Dark | `#C4B8F0` | `#20232C` | **8.56:1** | `>= 3.0:1` | **PASS** |
| `chart.series.2` | Dark | `#89BCE6` | `#20232C` | **7.77:1** | `>= 3.0:1` | **PASS** |
| `chart.series.3` | Dark | `#E8B282` | `#20232C` | **8.31:1** | `>= 3.0:1` | **PASS** |
| `chart.series.4` | Dark | `#E69AA8` | `#20232C` | **7.14:1** | `>= 3.0:1` | **PASS** |
| `chart.series.5` | Dark | `#AEB4C0` | `#20232C` | **7.54:1** | `>= 3.0:1` | **PASS** |

---

## 6. Mandatory Browser-Tested Accessibility Checks (Step 4 Phase 9)
- Verify rendered contrast on hover, active, selected-row, chart tooltip, and disabled surfaces in Chrome DevTools / Axe.
- Verify keyboard tab order, visible `focus.ring` focus outlines, skip-to-content navigation, and screen-reader `aria-label` / `aria-describedby` bindings on badges, charts, and icon buttons.
- Verify `prefers-reduced-motion: reduce` disables GSAP/Motion/Lenis movement cleanly.
- Verify non-colour cues (icons, patterns, direct labels, and `data_state` text) distinguish every chart series, status, claim classification, and `zero` vs. `unavailable` metric.
