# CALLSYNC — DESIGN PACKAGE REMEDIATION & REVALIDATION

## 1. ROLE

Act as a Senior Design Systems Architect, Product Designer, Frontend Architect, Accessibility Specialist, and Technical Documentation Auditor.

You are working on CallSync, a multi-tenant Universal CRM + AI Call Intelligence SaaS platform.

Your assignment is to remediate the findings from:

`CALLSYNC_DESIGN_PACKAGE_VALIDATION_REPORT.md`

The previous audit verdict was:

`PASS WITH CONDITIONS`

There are:
- 0 Critical findings
- 0 High findings
- 4 Medium findings: V-01, V-02, V-03, V-04
- 2 Low findings: V-05, V-06

Your objective is to resolve all six findings, validate the corrected package, and prepare it for final Product Owner approval.

**This is a documentation and design-package remediation task only. It is NOT authorization to begin Step 4 frontend implementation.**

---

## 2. MANDATORY EXECUTION PROTOCOL

Before starting, acknowledge the task.

Follow the project's existing `AGENTS.md` instructions.

Important restrictions:

- Preserve existing user-authored changes.
- Never overwrite or remove unrelated project files.
- Do not modify `AGENTS.md`.
- Do not commit or push.
- Do not initialize frontend or Android applications.
- Do not change backend implementation.
- Do not silently make product decisions that require Product Owner approval.

If an issue cannot be safely resolved without a product decision, document it as an open decision rather than inventing an answer.

---

## 3. AUTHORITATIVE DESIGN DECISIONS

The following decisions are locked and must remain unchanged.

### Typography
- Geist is the canonical font.
- General Sans and Inter must not be presented as approved typography.

### Visual identity
- Premium, modern, editorial CRM experience.
- Balanced information density.
- Generous spacing and padding.
- Pastel sRGB palette.
- Violet/lavender as the primary brand direction.
- Supporting pale blue, peach, dusty coral and rose.
- No green brand or decorative accent.
- Semantic status colors may be used when functionally necessary, but must remain separate from brand colors.

### Themes
- Light and dark themes are required.
- Light theme is the first implementation priority.

### Design reference
Primary visual reference:

https://dribbble.com/shots/26844445-CRM-Dashboard-Design

Use it for inspiration only. Do not reproduce its branding.

### Motion
The approved direction includes purposeful use of:
- GSAP
- Framer Motion
- Lenis

Motion must not compromise performance, accessibility or usability.

### Platform sequence
1. Web Admin Dashboard first.
2. Native Android Employee App later.

Android must remain a genuinely native mobile experience.

---

## 4. REMEDIATION TASKS

### V-01 — Visual Assets vs. Remediation Note

Severity: Medium

Finding:
The remediation documentation claims green/teal hues were recoloured, but several images still contain green/teal elements and outdated design decisions.

Inspect all assets, particularly:

- `01_web_executive_dashboard.png`
- `02_web_ai_transcript_analysis.png`
- `03_android_employee_app.png`
- `05_design_system_visual_board.png`
- `00_callsync_overall_design_reference.png`

Also inspect all other PNG assets in the package.

Required actions:

1. Identify every visual artifact that conflicts with the approved design tokens.
2. Identify outdated typography references, including General Sans.
3. Identify unsupported UI features, including Catalog & Inventory if not backed by approved requirements and APIs.
4. Identify misleading call-recording or live microphone screens that conflict with the manual recording import decision.
5. Identify inaccurate AI labels, sentiment indicators, scoring and transcript terminology.
6. Correct images where feasible without distorting their content.
7. If an image cannot be corrected reliably, clearly mark it as a historical or non-authoritative reference.
8. Update `images/README.md` with the authoritative status of every image.
9. Correct `COMPATIBILITY_REMEDIATION_NOTES.md` so it accurately describes what was changed and what remains.

Do not claim that an image has been corrected unless you visually inspect the resulting image.

The canonical design tokens and supported API contracts take precedence over visual inspiration images.

### V-02 — Missing Semantic Design Tokens

Severity: Medium

Finding:
`DESIGN_TOKENS.md` v0.2 does not define several required token groups.

Restore or define the following token categories:

**A. AI claim highlight tokens**

Review the transcript analysis design and existing backend contract before choosing names and values.

The tokens must support visually distinguishable claim/highlight categories without implying unsupported AI capabilities.

**B. Data-state badge tokens**

Define tokens for:

- `measured`
- `incomplete`
- `unavailable`
- `stale`
- `zero`

Each state needs:
- Background
- Foreground
- Border where required
- Accessible contrast
- Clear semantic meaning

Do not confuse a zero value with unavailable data.

**C. Chart series**

Define:

- `chart.series.1`
- `chart.series.2`
- `chart.series.3`
- `chart.series.4`
- `chart.series.5`

Ensure the colors work in both themes and remain distinguishable.

Do not use green as a decorative brand color.

Check color distinguishability and provide non-color cues where appropriate.

**D. Text states**

Define:
- `text.disabled`
- `text.placeholder`

Include foreground/background contrast pairings for light and dark themes.

**E. Consistency**

Ensure token names and values are consistent across:
- DESIGN_TOKENS.md
- README.md
- IMPLEMENTATION_PLAN.md
- ANTIGRAVITY_MASTER_PROMPT.md
- WCAG_CONTRAST_REPORT.md

Preserve existing valid tokens unless a documented correction is necessary.

Do not introduce arbitrary token values without a clear design rationale.

### V-03 — Implementation Plan and Architecture Details

Severity: Medium

Update `IMPLEMENTATION_PLAN.md` to include the missing architecture and implementation details.

**A. API contract generation**

Explicitly document:

`packages/api-contracts/`

Define an OpenAPI-driven TypeScript API contract generation workflow.

Use the existing backend OpenAPI specification as the source of truth.

Do not create a second manually maintained API schema.

Do not initialize the package or generate frontend code during this task.

**B. Approved frontend libraries**

Document the planned use and purpose of:

- Recharts
- GSAP
- Lenis

Include the already approved Framer Motion direction.

Do not install dependencies.

Distinguish essential dependencies from optional enhancements.

**C. Authentication**

Document the BFF and authentication handling consistently with `CallSync_TDD_v0.1.md`, particularly §9.

Include:
- HTTP-only cookie handling.
- Secure cookie configuration.
- Token handling boundaries.
- Refresh and logout behavior.
- Protection against exposing sensitive tokens to browser JavaScript.

Do not invent an authentication architecture that conflicts with the TDD.

**D. Analytics data-state handling**

Explicitly document how the UI must render:

- `data_state`
- `limitations`
- `disclosure`

Use the actual AnalyticsService response contract.

The frontend must not present incomplete or unavailable data as measured data.

Do not invent analytics values, trends, comparisons or totals.

### V-04 — Scoped Backend Decisions

Severity: Medium

Document the following backend dependencies and limitations.

**A. Executive Dashboard pipeline-stage funnel**

Finding:
The available `GET /crm/opportunities` endpoint is capped at `limit <= 100`, and a dedicated server-side pipeline rollup endpoint is not available.

Required action:
- Document the limitation.
- Do not calculate organization-wide pipeline totals from an incomplete client-side sample.
- Define the required backend capability as a dependency.
- Mark the dashboard funnel as deferred or limited until an approved backend contract exists.

Do not implement the endpoint.

**B. Header notification bell**

Finding:
SSE status events are available, but there is no persisted notification inbox.

Required action:
- Distinguish live status events from persisted notifications.
- Do not present an SSE connection as a notification inbox.
- Document the missing persistence and retrieval capability.
- Mark inbox functionality as deferred until supported by an approved contract.

Do not implement notifications.

**C. Search**

Finding:
Current search supports CRM data but not transcripts.

Required action:
- Document the current CRM search scope.
- Do not display transcript search as a supported feature.
- Mark transcript search as a future backend dependency.

Do not modify search APIs.

### V-05 and V-06 — Low-Priority Findings

Severity: Low

Required action:

1. Read the original validation report.
2. Locate the exact descriptions and recommendations for V-05 and V-06.
3. Inspect the affected files.
4. Resolve both findings if they can be safely corrected within the design package.
5. If either requires Product Owner approval or a backend decision, document the reason and proposed decision.

Do not guess what these findings mean.

Both must be accounted for in the final remediation report.

---

## 5. ACCESSIBILITY REVALIDATION

Update `WCAG_CONTRAST_REPORT.md`.

Recalculate contrast ratios mathematically for all relevant token pairs.

Minimum requirements:

- Normal text: 4.5:1.
- Large text: 3:1.
- Interactive controls: sufficient contrast.
- Focus indicators: visible and distinguishable.
- Disabled and placeholder states: documented with appropriate accessibility treatment.
- Chart series: distinguishable and not dependent only on color.
- Status badges: text and visual state must remain understandable.

Include:
- Foreground token.
- Background token.
- Theme.
- Calculated contrast ratio.
- Applicable WCAG requirement.
- Pass/fail result.

Do not reuse old ratios without recalculating changed pairs.

Clearly distinguish mathematically verified contrast from browser-tested accessibility.

Do not claim full accessibility certification.

---

## 6. CROSS-DOCUMENT CONSISTENCY AUDIT

After remediation, cross-check:

- README.md
- DESIGN_TOKENS.md
- IMPLEMENTATION_PLAN.md
- ANTIGRAVITY_MASTER_PROMPT.md
- COMPATIBILITY_REMEDIATION_NOTES.md
- WCAG_CONTRAST_REPORT.md
- SOURCE_PROMPT_NOTES.md
- images/README.md

Check for:
- Contradictory typography decisions.
- Conflicting colors.
- Unsupported features.
- Incorrect API assumptions.
- Incorrect recording workflow descriptions.
- Misleading AI analysis capabilities.
- Inconsistent platform sequencing.
- References to unapproved implementation work.

The final package must have one consistent source of truth.

Historical files may be retained, but must be clearly identified as historical and non-authoritative.

---

## 7. REQUIRED DELIVERABLES

Create or update the following:

1. `DESIGN_TOKENS.md`
2. `IMPLEMENTATION_PLAN.md`
3. `ANTIGRAVITY_MASTER_PROMPT.md`
4. `COMPATIBILITY_REMEDIATION_NOTES.md`
5. `WCAG_CONTRAST_REPORT.md`
6. `images/README.md`
7. `CALLSYNC_DESIGN_PACKAGE_REMEDIATION_REPORT.md`

Also preserve all valid original files and image assets.

Create a corrected package ZIP:

`CallSync_Design_Package_Final_Review.zip`

The ZIP must contain the complete corrected package, not just changed files.

Before delivering:

- Verify all expected files exist.
- Verify the ZIP opens successfully.
- Verify there are no duplicate or obsolete package directories.
- Verify all images open.
- Verify the documentation references the correct file paths.
- Verify no application source code was modified.

---

## 8. FINAL VALIDATION VERDICT

Choose exactly one:

**PASS**
All six findings resolved. Package is ready for final Product Owner review.

**PASS WITH CONDITIONS**
No critical or high findings remain, but clearly documented low/medium issues still need approval or a future decision.

**FAIL**
Important contradictions remain or the package cannot safely guide implementation.

Do not artificially force a PASS.

A PASS means the package is ready for Product Owner review, NOT that frontend implementation is authorized.

---

## 9. STRICT STOP CONDITION

The following work remains prohibited:

- No Next.js initialization.
- No React components.
- No Tailwind setup.
- No frontend implementation.
- No Android implementation.
- No backend implementation.
- No migrations or database changes.
- No API contract changes.
- No dependency installation.
- No commits or pushes.
- No changes to AGENTS.md.

`apps/web/`, `apps/android/`, `packages/`, `infrastructure/`, and `.github/` must remain untouched.

**STEP 4 FRONTEND IMPLEMENTATION REMAINS NOT AUTHORIZED.**

Stop after generating and validating the corrected design package.

Wait for explicit Product Owner approval before any implementation work.

---

## 10. FINAL RESPONSE

Report:

1. Final remediation verdict.
2. Number of findings resolved.
3. Remaining findings and reasons.
4. Files modified.
5. Visual assets corrected or marked historical.
6. WCAG contrast validation results.
7. Backend dependencies documented.
8. ZIP location.
9. ZIP integrity verification.
10. Confirmation that no application source code was modified.
11. Confirmation that Step 4 was not started.

Do not proceed beyond this task.
