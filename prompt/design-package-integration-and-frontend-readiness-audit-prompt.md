# CallSync — Design Package Integration & Frontend Readiness Audit

Act as a Senior Frontend Architect, UI/UX Design Systems Engineer and Technical Auditor.

## Objective

I have extracted the new CallSync Design Reference Package into the existing CallSync project directory.

Your task is to inspect the extracted package and compare it against the existing CallSync codebase and documentation.

This is an ANALYSIS-ONLY task.

## Step 1 — Locate and inspect the design package

Find the extracted folder containing:

- DESIGN_TOKENS.md
- IMPLEMENTATION_PLAN.md
- ANTIGRAVITY_MASTER_PROMPT.md
- README.md
- images/

Inspect every image and document.

Do not assume the package is complete merely because these filenames exist.

## Step 2 — Inspect the existing CallSync project

Read:
- AGENTS.md
- PRD and SRS
- TDD and ADRs
- Project progress documentation
- Existing frontend documentation
- Existing backend API contracts

Inspect:
- apps/web/
- apps/android/
- packages/
- infrastructure/
- Existing shared components and design tokens
- Current dependency configuration

Do not modify any existing files.

## Step 3 — Design compatibility analysis

Evaluate:

1. Whether the proposed design tokens fit the existing architecture.
2. Whether General Sans is available and correctly configured.
3. Whether light and dark themes can be implemented cleanly.
4. Whether the proposed pastel palette meets accessibility requirements.
5. Whether the dashboard layouts support actual CallSync workflows.
6. Whether AI Transcript Analysis can use existing backend API contracts.
7. Whether the Android concepts respect native Kotlin and Jetpack Compose architecture.
8. Whether the implementation plan conflicts with existing product requirements.

Pay special attention to:
- CRM dashboard
- Accounts, Contacts and Leads
- Opportunities and pipeline
- Calls and recordings
- AI Transcript Analysis
- Sentiment and key moment highlights
- AI coaching and recommendations
- Analytics and team management

## Step 4 — Produce an audit report

Create:

docs/CALLSYNC_DESIGN_PACKAGE_COMPATIBILITY_REPORT.md

Include:

1. Package file verification
2. Image quality and completeness review
3. Existing frontend architecture status
4. Design-token compatibility
5. API compatibility matrix
6. Web implementation readiness
7. Android implementation readiness
8. Missing dependencies or assets
9. Conflicts and risks
10. Recommended corrections
11. Proposed implementation sequence

Classify findings as:
- BLOCKER
- HIGH
- MEDIUM
- LOW

## Strict constraints

- ANALYSIS ONLY.
- Do not initialize Next.js.
- Do not create or modify frontend components.
- Do not modify apps/web or apps/android.
- Do not modify backend code, APIs, database or migrations.
- Do not install dependencies.
- Do not overwrite AGENTS.md or existing design tokens.
- Preserve all existing user changes.
- Do not start Step 4.
- Do not claim API support without inspecting the actual backend contracts.

## Final response

Present the audit findings, package completeness, conflicts, readiness assessment and recommended next actions.

Wait for explicit Product Owner approval before implementation.

IMPORTANT PACKAGE LOCATION:

The CallSync Design Reference Package has already been extracted inside:

`docs/CallSync_Design_Reference_Package/`

Use this exact directory as the source of truth for all design-package files.

Read:
- `docs/CallSync_Design_Reference_Package/DESIGN_TOKENS.md`
- `docs/CallSync_Design_Reference_Package/IMPLEMENTATION_PLAN.md`
- `docs/CallSync_Design_Reference_Package/ANTIGRAVITY_MASTER_PROMPT.md`
- `docs/CallSync_Design_Reference_Package/README.md`
- All images inside `docs/CallSync_Design_Reference_Package/images/`

Do not search for another extracted copy or create duplicate folders.
