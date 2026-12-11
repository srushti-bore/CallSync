# CALLSYNC — STEP 4: P0 INDEPENDENT VERIFICATION & LOCAL ENVIRONMENT READINESS

## ROLE

Act as a Senior Full-Stack Engineer, Application Security Auditor, DevOps Engineer, and QA Architect.

Your task is to independently verify the latest Step 4 P0 re-remediation and assess whether the CallSync development environment is ready for LOCAL end-to-end integration testing.

This is an audit and readiness task, NOT a feature-development task.

## 1. PROJECT CONTEXT

Product: CallSync — Universal CRM + AI Call Intelligence SaaS.

Architecture:
- Web: Next.js 15 App Router, React, TypeScript, Tailwind CSS v4.
- Backend: Python + FastAPI.
- Database: Dedicated Supabase Dev PostgreSQL project.
- ORM/migrations: SQLAlchemy + Alembic.
- Background jobs: Local Redis + Celery.
- AI: Google Gemini only.
- File storage: Private Supabase Storage.
- Web/backend communication: Next.js BFF.
- Production hosting will be handled separately.

### Mandatory environment strategy

LOCAL FIRST → VERIFY → APPROVE → PRODUCTION.

For local development:
- Next.js runs locally.
- FastAPI runs locally.
- Redis runs locally.
- Celery runs locally.
- Supabase Dev PostgreSQL is the development database.
- Supabase Dev Storage is used for development recordings.
- Development credentials must be separate from production credentials.

Production must use a completely separate Supabase project/database.

Never connect local development to the production database.

## 2. STRICT SAFETY RULES

1. Preserve ALL existing modified, staged, and untracked files.
2. Do not reset, clean, stash, checkout over, or discard user changes.
3. Do not commit or push anything.
4. Do not modify backend, API contracts, database schema, Android, AGENTS.md, or design tokens during this audit.
5. Do not install dependencies without explicit approval.
6. Do not print secrets, tokens, passwords, API keys, or connection strings.
7. Never use production credentials or production databases.
8. Do not create cloud resources.
9. Do not claim a service is running unless its runtime health has been verified.
10. Do not mark Phase 9 authorized.
11. Do not declare Step 4 complete.
12. Do not implement speculative fixes during the audit.

If a defect is discovered, document it with evidence and recommend a separate remediation task.

## 3. STAGE 0 — BASELINE & REPOSITORY PRESERVATION

Before doing anything:

- Verify current branch and HEAD commit.
- Record `git status --short`.
- Record staged, modified, and untracked files.
- Verify the latest P0 remediation reports exist.
- Verify the latest P0 test matrix exists.
- Confirm the expected baseline commit is preserved.
- Identify any additional changes made after the remediation report.

Expected baseline reference:
`bf8ed6a2e7013dfd4747120394add18d27d61be7`

Do not assume this is still HEAD. Report the actual state.

## 4. STAGE 1 — INDEPENDENT P0 CODE VERIFICATION

Independently inspect the actual source code. Do not rely only on the previous remediation report.

Verify:

### Authentication and refresh
- F-01: Logout revokes backend token family before local cache invalidation.
- F-02: Refresh cache organization scoping and token mutation epoch.
- Concurrent refresh behavior.
- Organization-switch and refresh race behavior.
- Stale Set-Cookie suppression.
- Multi-instance/serverless refresh limitations.
- F-06: Transient refresh outage preserves valid cookies.
- Password change invalidates the correct refresh token.
- CSRF protection rejects missing Origin and Referer where required.
- Workspace nonce CSP does not use unsafe-inline in script-src.

### Organization isolation
- F-03: Rapid A → B → A switching.
- Rapid A → B → C switching.
- Desktop organization switcher.
- Mobile organization switcher.
- Search cancellation.
- Post-mutation reload cancellation.
- Recording playback URL cancellation.
- Stale organization state is not rendered after switching.

Inspect all 16 workspace view families listed in the remediation test matrix.

### Recording upload reliability
- F-04: Incremental SHA-256 implementation.
- 1 MiB Blob slicing.
- No full-file arrayBuffer allocation.
- Retry uses the same upload attempt ID.
- New intentional upload creates a new attempt ID.
- Completed, deleted, expired and stale sessions are handled correctly.
- Confirmed chunks are skipped during retry.
- Cross-organization upload attempt isolation.
- Verify behavior when sessionStorage is cleared.

Do not invent backend endpoints for upload recovery.

### Design and accessibility
- F-05: No text-[10px] or text-[11px] overrides remain.
- Minimum metadata text size follows the approved design baseline.
- Chart patterns provide non-color visual distinction.
- Legend controls have correct accessible state.
- Verify DESIGN_TOKENS.md v0.3 is not modified.

### API contracts
- M-04: Request types remain structurally compatible with generated OpenAPI types.
- Invalid literal values are rejected at compile time.
- Runtime validation covers numeric bounds and string lengths.

## 5. STAGE 2 — LOCAL ENVIRONMENT READINESS AUDIT

Inspect the local development environment without exposing secrets.

### A. Web application
- Verify Node.js and npm versions.
- Inspect root package scripts.
- Verify apps/web dependencies are installed.
- Verify apps/web environment configuration exists.
- Check required variable NAMES only, never values.
- Verify the Next.js app can start locally if safe.

### B. FastAPI backend
- Verify Python version and virtual environment.
- Inspect dependency availability.
- Verify backend environment configuration.
- Verify DATABASE_URL is sourced correctly.
- Verify SSL enforcement for Supabase Dev PostgreSQL.
- Verify backend health endpoint configuration.
- Verify database connection code.
- Verify Alembic configuration and migration head without applying migrations.

### C. Supabase Dev PostgreSQL
- Confirm the configured project is the dedicated DEVELOPMENT project.
- Verify connection configuration without printing credentials.
- Verify SSL requirements.
- Check current migration revision if a safe connection is available.
- Never run destructive SQL.
- Never reset the database.
- Never apply migrations without approval.

If credentials or connectivity are unavailable, report BLOCKED.

### D. Redis
- Verify Redis installation and local configuration.
- Check whether localhost:6379 is listening.
- Verify connectivity using a safe ping.
- Do not connect to production Redis.

### E. Celery
- Verify Celery configuration.
- Verify broker and result-backend configuration.
- Confirm whether a worker can start safely.
- Do not enqueue destructive or real customer jobs.

### F. Supabase Storage
- Verify the development storage configuration.
- Verify private bucket configuration if safe.
- Verify expected upload permissions and signed URL flow.
- Do not expose or download private recordings.

### G. Gemini and Brevo
- Check required environment variable names.
- Never reveal their values.
- Report whether credentials are configured.
- Do not send real emails.
- Do not make unnecessary paid API calls.

## 6. STAGE 3 — LOCAL STARTUP READINESS

Create a dependency-aware startup plan:

1. Redis
2. FastAPI
3. Celery worker
4. Next.js web application
5. Supabase Dev PostgreSQL and Storage connectivity verification

For each service, report:
- Expected local address/port.
- Required environment configuration.
- Startup command.
- Health-check command.
- Dependency prerequisites.
- Current readiness status.

Do not claim successful startup if not actually executed.

Do not change ports or configurations to hide existing conflicts.

## 7. STAGE 4 — VERIFICATION COMMANDS

Where dependencies are already installed, run the existing checks:

- `npm.cmd run typecheck:web`
- `npm.cmd --workspace=@callsync/api-contracts run typecheck`
- `npm.cmd run lint:web`
- `npm.cmd run test:web`
- `npm.cmd run build:web`

For backend, inspect the existing documented test commands and run only safe offline tests if dependencies are available.

Do not install packages or provision services.

Record exact exit codes and test counts.

## 8. REQUIRED REPORTS

Create:

### A. `docs/reports/CALLSYNC_STEP4_P0_INDEPENDENT_VERIFICATION_REPORT.md`

Include:
1. Executive verdict.
2. Baseline commit and repository status.
3. Independent verification of every finding F-01 to F-06 and M-04.
4. Evidence with exact file paths and relevant line references.
5. Test coverage and gaps.
6. Remaining architectural limitations.
7. Any newly discovered defects.
8. Final verdict: PASS / PASS WITH CONDITIONS / FAIL / BLOCKED.

### B. `docs/reports/CALLSYNC_LOCAL_ENVIRONMENT_READINESS_REPORT.md`

Include:
1. Environment inventory.
2. Web readiness.
3. Backend readiness.
4. Supabase Dev PostgreSQL readiness.
5. Redis readiness.
6. Celery readiness.
7. Supabase Storage readiness.
8. Gemini/Brevo configuration readiness.
9. Port conflicts.
10. Exact missing configuration names (never values).
11. Local startup sequence.
12. Safe commands to start and verify each service.
13. Blockers and remediation recommendations.
14. Final readiness verdict.

### C. `docs/reports/CALLSYNC_LOCAL_STARTUP_RUNBOOK.md`

Create a practical step-by-step runbook that I can follow to start CallSync locally.

Include:
- Prerequisites.
- Environment configuration checklist.
- Startup commands in correct order.
- Health checks.
- Shutdown commands.
- Troubleshooting common local issues.
- Clear separation between development and production credentials.

## 9. FINAL VERDICT RULES

P0 independent verification:
- PASS only if all P0 findings are independently verified.
- PASS WITH CONDITIONS if code checks pass but documented architectural/runtime conditions remain.
- FAIL if any P0 defect remains.
- BLOCKED if the source cannot be inspected or verified.

Local Environment:
- READY only if all required local services and development integrations are verified.
- READY WITH CONDITIONS if some non-critical integrations are unavailable.
- BLOCKED if core local services or database connectivity are unavailable.

Do not confuse successful static checks with successful live integration.

## 10. FINAL RESPONSE

Summarize:
- What was inspected.
- What passed.
- What failed.
- What is blocked.
- Whether local development can begin.
- The exact next task.

Do not start Phase 9.
Do not declare Step 4 complete.
Do not deploy to production.
Do not commit or push.

**The objective is to establish a trustworthy, reproducible LOCAL development environment before any production work begins.**
