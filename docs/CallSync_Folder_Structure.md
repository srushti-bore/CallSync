# CallSync — Repository Folder Structure

**Document ID:** CALLSYNC-ARCH-001  
**Version:** 1.2  
**Date:** 9 December 2026  
**Aligned documents:** CallSync SRS v1.3 (`docs/CallSync_SRS_Consolidated_Final.md`), CallSync PRD v1.1 (`docs/CallSync_PRD.md`), and CallSync TDD v0.1 (`docs/architecture/CallSync_TDD_v0.1.md`)  
**Status:** Applied top-level monorepo skeleton (`apps/`, `packages/`, `backend/`, `contracts/`, `infrastructure/`, `docs/`, `tests/`, `tools/`, `.github/`, and root governance files) aligned with CallSync SRS v1.3 and TDD v0.1. Deeper subtrees in Sections 2–8 remain target implementation layouts.

---

## Confirmed and open CallSync technology baseline (SRS v1.3 / TDD v0.1)

This structure reflects the decisions ratified in CallSync SRS v1.3 and TDD v0.1:

- **Management web:** Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (`Motion`), Recharts, deployed on **Vercel** (**Confirmed**).
- **Employee Android:** **Kotlin + Jetpack Compose** (**Confirmed**); manual user-selected recording import (**Confirmed baseline**).
- **Backend API:** Python + FastAPI, custom FastAPI authentication (`Argon2id` + short-lived JWT + DB-backed revocable refresh tokens; no Supabase Auth), deployed on **Render** (**Confirmed**).
- **Database & migrations:** Supabase PostgreSQL (with PostgreSQL FTS/`pg_trgm` P0 search) + **SQLAlchemy** ORM + **Alembic** migrations centralized in `backend/migrations/` (**Confirmed**).
- **Audio/object storage:** Supabase Storage with **private buckets** (**Confirmed**).
- **Background processing:** **Redis + Celery** running on a dedicated **Render background worker service** (**Confirmed**).
- **Realtime status (P0):** Polling + Server-Sent Events (SSE) (**Confirmed for P0**).
- **AI & Speech-to-Text:** **Google Gemini** (`google-genai` SDK) and **Gemini audio capabilities** via a **provider-independent backend adapter** (`AIProviderPort`) (**Confirmed** SDK/adapter/provider; exact Gemini model benchmark validation **Open**).
- **Email & Billing:** **Brevo** initial transactional email (**Confirmed**); **Razorpay** for planned commercial release only (**Confirmed** for commercial release; non-MVP unless billing is activated).
- Web and Android are separate client applications using the **same FastAPI backend API and shared Supabase PostgreSQL database**.

---

## Document usage

The top-level monorepo skeleton (Section 1, including `.github/workflows/` and root governance files) is **applied in the repository** alongside existing governance/spec files (`AGENTS.md`, `prompt/`, and `docs/*.md`). The detailed subtrees in Sections 2–8 define the **target internal conventions** to populate as each module is implemented. Before creating or moving files, inspect the actual repository and preserve its working implementation and existing files.

---

## 1. Repository strategy

### Recommendation: one monorepo for the initial product

Use one repository to coordinate the web app, Android app, backend, workers, shared API contracts, documentation, and deployment configuration. This is a repository organization recommendation, not a requirement that every component use the same language or release cadence.

Benefits:
- One source of truth for API contracts and architecture decisions.
- Easier coordinated changes across web, Android, and backend.
- Shared CI checks and documentation.
- Clear ownership boundaries without premature repository fragmentation.

Split repositories later only if independent team ownership, access control, release cadence, or tooling constraints justify it.

### Proposed top-level structure

```text
CallSync/
├── apps/
│   ├── web/                    # Next.js + TypeScript management application
│   ├── android/                # Employee Android app; Kotlin + Jetpack Compose (Confirmed)
│   ├── api/                    # Python + FastAPI backend API (custom FastAPI auth, SQLAlchemy)
│   └── worker/                 # Background worker entry point (Redis + Celery on Render worker)
│
├── packages/
│   ├── api-contracts/          # OpenAPI/schema/contracts shared by clients and API
│   ├── domain-kernel/          # Stable shared primitives only
│   ├── typescript-config/      # Shared TS compiler configuration
│   ├── lint-config/            # Shared lint rules where applicable
│   └── ui/                     # Shared web UI primitives, if justified
│
├── backend/
│   ├── modules/                # Backend domain modules (see detailed tree)
│   ├── platform/               # Cross-cutting backend infrastructure
│   └── migrations/             # Centralized Alembic database migrations (selected location)
│
├── contracts/
│   ├── api/                    # Versioned API contract sources
│   ├── events/                 # Background event/job payload schemas
│   └── ai/                     # AI input/output schemas and prompt versions
│
├── infrastructure/
│   ├── environments/           # Environment definitions; no secrets
│   ├── containers/             # Container build definitions, if used
│   ├── deployment/             # Deployment manifests and release configuration
│   ├── observability/          # Dashboards/alerts/configuration
│   └── scripts/                # Safe operational scripts
│
├── docs/
│   ├── product/
│   ├── architecture/
│   ├── adr/
│   ├── api/
│   ├── data/
│   ├── security/
│   ├── ai/
│   ├── operations/
│   ├── testing/
│   └── release/
│
├── tests/
│   ├── contract/
│   ├── integration/
│   ├── e2e/
│   ├── tenant-isolation/
│   ├── performance/
│   ├── security/
│   └── fixtures/
│
├── tools/
│   ├── codegen/
│   ├── local-dev/
│   └── quality/
│
├── .github/
│   └── workflows/
│
├── .editorconfig
├── .gitignore
├── .gitattributes
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── CODEOWNERS
└── [root build/workspace files selected after tooling decisions]
```

The bracketed root build/workspace files are intentionally not prescribed. Select package/workspace tooling that supports the separate Next.js, Python/FastAPI, Kotlin/Gradle, and worker projects without forcing them into one language-specific build system.

---

## 2. Detailed application structure

### 2.1 Web app — `apps/web/`

Confirmed web stack: Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (`Motion`), and Recharts, deployed on Vercel. Exact per-route rendering strategy and API client generation remain TDD decisions.

```text
apps/web/
├── public/
│   ├── icons/
│   ├── images/
│   └── fonts/
│
├── src/
│   ├── app/                         # Route definitions and route layouts
│   │   ├── (auth)/
│   │   │   ├── sign-in/
│   │   │   ├── forgot-password/
│   │   │   └── invitation/
│   │   ├── (workspace)/
│   │   │   ├── layout.tsx
│   │   │   ├── dashboard/
│   │   │   ├── crm/
│   │   │   │   ├── leads/
│   │   │   │   ├── contacts/
│   │   │   │   ├── accounts/
│   │   │   │   ├── opportunities/
│   │   │   │   └── activities/
│   │   │   ├── tasks/
│   │   │   ├── calls/
│   │   │   │   ├── recordings/
│   │   │   │   └── review/
│   │   │   ├── reports/
│   │   │   └── settings/
│   │   │       ├── organization/
│   │   │       ├── members/
│   │   │       ├── roles/
│   │   │       ├── teams/
│   │   │       ├── pipelines/
│   │   │       └── industry/
│   │   └── (platform)/              # Restricted platform operations routes
│   │
│   ├── features/                    # Domain-oriented UI and client behavior
│   │   ├── auth/
│   │   ├── organizations/
│   │   ├── members/
│   │   ├── roles-permissions/
│   │   ├── teams/
│   │   ├── crm/
│   │   │   ├── leads/
│   │   │   ├── contacts/
│   │   │   ├── accounts/
│   │   │   ├── opportunities/
│   │   │   ├── pipelines/
│   │   │   ├── activities/
│   │   │   └── tasks/
│   │   ├── recordings/
│   │   ├── call-intelligence/
│   │   ├── review-corrections/
│   │   ├── analytics/
│   │   ├── audit/
│   │   └── platform-operations/
│   │
│   ├── components/
│   │   ├── layout/
│   │   ├── navigation/
│   │   ├── forms/
│   │   ├── data-display/
│   │   ├── feedback/
│   │   └── primitives/
│   │
│   ├── lib/
│   │   ├── api/                     # Typed API client; no direct DB access
│   │   ├── auth/
│   │   ├── organization-context/
│   │   ├── permissions/
│   │   ├── validation/
│   │   ├── formatting/
│   │   └── telemetry/
│   │
│   ├── hooks/
│   ├── styles/
│   ├── types/
│   └── middleware.ts                # Only where appropriate; server is authoritative
│
├── tests/
│   ├── unit/
│   ├── component/
│   └── e2e/
│
├── .env.example                     # Names/placeholders only; no real secrets
├── next.config.* 
├── tsconfig.json
└── package.json
```

**Web rules**
- Route files compose features; they should not contain all domain logic.
- `features/` owns UI workflows for each domain.
- `lib/api/` is the only normal path to backend APIs.
- UI permission checks improve UX only; backend authorization remains authoritative.
- Clear organization-scoped caches on organization switch/logout/revocation.
- Do not store provider secrets in browser-visible environment variables.

### 2.2 Android app — `apps/android/`

Confirmed technology: **Kotlin + Jetpack Compose** (`ADR-001`). Use Gradle conventions and organize the app by feature and responsibility; exact module boundaries should follow the actual Android build.

```text
apps/android/
├── app/                             # Application entry point and navigation
├── core/
│   ├── authentication/
│   ├── organization-context/
│   ├── networking/
│   ├── secure-storage/
│   ├── permissions/
│   ├── database-or-cache/
│   ├── file-access/
│   ├── upload/
│   ├── sync/
│   ├── notifications/
│   └── telemetry/
│
├── features/
│   ├── sign-in/
│   ├── home/
│   ├── assigned-work/
│   ├── leads/
│   ├── customers/
│   ├── opportunities/
│   ├── tasks/
│   ├── activities/
│   ├── recording-import/
│   ├── recording-upload/
│   ├── processing-status/
│   └── profile/
│
├── domain/
│   ├── models/
│   ├── repositories/
│   └── use-cases/
│
├── data/
│   ├── remote/
│   ├── local/
│   ├── mappers/
│   └── repositories/
│
├── platform/
│   ├── audio-file-picker/
│   ├── background-upload/
│   └── device-compatibility/
│
├── resources/
└── tests/
    ├── unit/
    ├── integration/
    └── device/
```

**Android rules**
- Manual audio import is the P0 baseline.
- Device-specific automatic call recording must not be assumed.
- Use platform-approved secure storage for authentication material.
- Upload retries must be idempotent and visible.
- Local caching/offline writes must be explicitly scoped and designed; do not add broad offline sync without conflict rules.
- Test on the actual pilot device/OS CallSync.

### 2.3 Backend API — `apps/api/`

Confirmed backend: Python + FastAPI with custom FastAPI authentication and SQLAlchemy ORM. The tree below separates HTTP transport from domain modules and cross-cutting platform services.

```text
apps/api/
├── src/
│   ├── entrypoint/                  # Application bootstrap and HTTP adapter
│   ├── config/                      # Validated runtime configuration
│   ├── middleware/
│   │   ├── authentication/
│   │   ├── organization-context/
│   │   ├── authorization/
│   │   ├── correlation/
│   │   ├── rate-limiting/
│   │   └── error-handling/
│   ├── routes-or-controllers/       # Transport layer only
│   ├── request-validation/
│   ├── response-mapping/
│   └── main.*
│
├── tests/
└── README.md
```

Keep HTTP concerns in this app. Domain behavior belongs in backend modules, not controllers.

### 2.4 Background worker — `apps/worker/`

```text
apps/worker/
├── src/
│   ├── entrypoint/
│   ├── consumers/
│   │   ├── recording-validation/
│   │   ├── transcription/
│   │   ├── ai-analysis/
│   │   ├── notification-delivery/
│   │   ├── import-export/
│   │   └── retention-deletion/
│   ├── scheduling/
│   ├── retry-policy/
│   ├── dead-letter-or-failure-review/
│   ├── health/
│   └── main.*
├── tests/
└── README.md
```

Confirmed background-processing stack: **Redis + Celery** on a dedicated Render worker service (`ADR-007`). Consumers MUST be idempotent, tenant-aware, observable, and safe after restart.

---

## 3. Backend domain module structure

### 3.1 Recommended module layout

```text
backend/modules/
├── identity-access/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── organization/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── crm/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── industry-configuration/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── recording/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── ai-orchestration/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── review/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── analytics/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── workflow-jobs/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── notifications/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── audit/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
└── platform-operations/
    ├── domain/
    ├── application/
    ├── ports/
    ├── adapters/
    └── tests/
```

### 3.2 What belongs in each layer

| Layer | Responsibility | Example contents |
|---|---|---|
| `domain/` | Business concepts and invariants | Entities, value objects, state transitions, domain policies |
| `application/` | Use cases and orchestration | Create lead, invite member, complete upload, review AI result |
| `ports/` | Interfaces required from outside | Repository, storage, AI, clock, queue, notification interfaces |
| `adapters/` | Concrete infrastructure implementations | Database repositories, Gemini client, queue publisher, object storage |
| `tests/` | Module-level verification | Unit and module integration tests |

If the selected language/framework uses different naming conventions, preserve the separation of responsibilities rather than forcing these exact folder names.

### 3.3 Cross-cutting backend platform

```text
backend/platform/
├── context/
│   ├── request-context/
│   ├── tenant-context/
│   └── actor-context/
├── authorization/
│   ├── permission-catalog/
│   ├── policy-engine/
│   └── scope-evaluation/
├── persistence/
│   ├── migration-runner/
│   ├── transaction/
│   └── tenant-query-guard/
├── messaging/
│   ├── outbox/
│   ├── event-envelope/
│   └── idempotency/
├── storage/
├── ai-providers/
├── notification-providers/
├── observability/
├── security/
├── errors/
├── clock/
└── shared-kernel/
```

Keep cross-cutting code small. Business-specific logic belongs in its owning module.

---

## 4. Contracts and schemas

```text
contracts/
├── api/
│   ├── v1/
│   │   ├── identity/
│   │   ├── organizations/
│   │   ├── members/
│   │   ├── crm/
│   │   ├── activities-tasks/
│   │   ├── recordings/
│   │   ├── ai-results/
│   │   ├── analytics/
│   │   └── audit/
│   └── README.md
│
├── events/
│   ├── recording-uploaded/
│   ├── recording-validated/
│   ├── transcription-requested/
│   ├── transcription-completed/
│   ├── ai-analysis-requested/
│   ├── ai-analysis-completed/
│   ├── ai-analysis-failed/
│   ├── notification-requested/
│   └── retention-deletion-requested/
│
└── ai/
    ├── transcript/
    ├── call-summary/
    ├── extraction/
    ├── evidence/
    ├── review/
    ├── prompt-versions/
    └── evaluation/
```

Rules:
- Version external contracts.
- Validate all inbound event/job payloads.
- Include tenant and correlation context where appropriate.
- Do not include secrets or unnecessary personal data in event payloads.
- Make schema evolution backward-compatible where independently deployed consumers exist.
- AI output schemas must distinguish fact, inference, recommendation, evidence, and uncertainty.

---

## 5. Database and migrations

Confirmed database, ORM, and migration stack: **Supabase PostgreSQL**, **SQLAlchemy**, and **Alembic**. Alembic migrations are centralized in **`backend/migrations/`** (single migration ownership location; do not maintain a competing migration directory inside `apps/api/`).

**Preferred logical organization if migrations are centralized:**

```text
backend/migrations/
├── README.md
├── versions/
├── seed/
│   ├── system-permissions/
│   └── development-only/
├── fixtures/
└── verification/
```

If the chosen framework strongly standardizes migrations inside `apps/api`, keep them there instead and remove the centralized folder. Do not maintain both.

Documentation for the data model:

```text
docs/data/
├── conceptual-data-model.md
├── logical-data-model.md
├── data-dictionary.md
├── tenant-ownership-CallSync.md
├── data-classification.md
├── retention-deletion-CallSync.md
├── migration-policy.md
└── index-and-query-guidelines.md
```

Do not commit real customer data or production database dumps as fixtures.

---

## 6. Documentation structure

```text
docs/
├── product/
│   ├── CallSync_SRS_Consolidated_Final.md  # Currently at docs/ root; keep paths consistent
│   ├── scope-and-release-priorities.md
│   └── pilot-industry-workflows.md
│
├── architecture/
│   ├── CallSync_TDD_v0.1.md
│   ├── system-context.md
│   ├── logical-architecture.md
│   ├── module-boundaries.md
│   ├── deployment-view.md
│   └── architecture-review-checklist.md
│
├── adr/
│   ├── README.md
│   ├── ADR-001-android-technology.md  # Kotlin + Jetpack Compose (Confirmed)
│   ├── ADR-002-backend-framework.md  # Python + FastAPI (Confirmed)
│   ├── ADR-003-database-and-tenancy.md  # Supabase PostgreSQL + SQLAlchemy + Alembic (Confirmed)
│   ├── ADR-004-authentication-and-sessions.md  # Custom FastAPI auth (Confirmed)
│   ├── ADR-005-object-storage.md  # Supabase Storage private buckets (Confirmed)
│   ├── ADR-006-gemini-ai-provider-and-models.md  # Google Gemini via AIProviderPort (Model Open)
│   ├── ADR-007-jobs-and-queue.md  # Redis + Celery (Confirmed)
│   ├── ADR-008-hosting-and-deployment.md  # Vercel + Render + Supabase (Confirmed)
│   ├── ADR-009-notifications.md  # Brevo Email (Confirmed); Push/In-app (Open)
│   ├── ADR-010-realtime-updates.md  # Polling + SSE for P0 (Confirmed)
│   ├── ADR-011-search.md  # PostgreSQL FTS + pg_trgm for P0 (Confirmed)
│   ├── ADR-012-observability.md
│   ├── ADR-013-retention-policy.md
│   ├── ADR-014-recording-consent-policy.md
│   ├── ADR-015-pilot-industries.md
│   ├── ADR-016-ai-quality-thresholds.md
│   ├── ADR-017-nfr-targets.md
│   ├── ADR-018-billing-and-metering.md
│   ├── ADR-019-industry-configuration.md
│   └── ADR-020-data-import-and-migration.md
│
├── api/
│   ├── api-guidelines.md
│   ├── authentication.md
│   ├── authorization.md
│   ├── error-contract.md
│   ├── pagination-filtering.md
│   └── idempotency.md
│
├── security/
│   ├── threat-model.md
│   ├── tenant-isolation.md
│   ├── secure-file-upload.md
│   ├── secrets-management.md
│   ├── privacy-and-recording.md
│   ├── incident-response.md
│   └── security-review-checklist.md
│
├── ai/
│   ├── ai-output-contract.md
│   ├── evidence-and-provenance.md
│   ├── human-review-policy.md
│   ├── evaluation-plan.md
│   ├── gemini-integration-and-model-selection.md
│   └── cost-controls.md
│
├── operations/
│   ├── environments.md
│   ├── deployment.md
│   ├── rollback.md
│   ├── backup-restore.md
│   ├── job-recovery.md
│   ├── provider-outages.md
│   └── runbooks/
│
├── testing/
│   ├── test-strategy.md
│   ├── requirements-traceability-CallSync.md
│   ├── tenant-isolation-test-plan.md
│   ├── ai-evaluation-test-plan.md
│   └── device-compatibility-CallSync.md
│
└── release/
    ├── pilot-readiness-checklist.md
    ├── release-checklist.md
    └── known-limitations.md
```

---

## 7. Testing structure

```text
tests/
├── contract/
│   ├── api/
│   ├── events/
│   └── ai-schemas/
│
├── integration/
│   ├── identity/
│   ├── organization/
│   ├── crm/
│   ├── recording/
│   ├── ai/
│   ├── jobs/
│   └── notifications/
│
├── e2e/
│   ├── owner-admin/
│   ├── manager-supervisor/
│   ├── employee/
│   └── recording-to-ai/
│
├── tenant-isolation/
│   ├── api/
│   ├── database/
│   ├── storage/
│   ├── jobs/
│   ├── search-analytics/
│   ├── cache/
│   └── notifications/
│
├── security/
├── performance/
├── recovery/
└── fixtures/
    ├── synthetic-crm/
    ├── synthetic-audio-metadata/
    └── ai-evaluation/
```

Use synthetic or explicitly approved anonymized fixtures. Never commit real customer recordings, transcripts, credentials, or production exports.

---

## 8. Infrastructure and environment structure

```text
infrastructure/
├── environments/
│   ├── development/
│   ├── staging/
│   └── production/
│
├── containers/
│   ├── web/
│   ├── api/
│   └── worker/
│
├── deployment/
│   ├── web/
│   ├── api/
│   ├── worker/
│   ├── database/
│   ├── storage/
│   └── networking/
│
├── observability/
│   ├── dashboards/
│   ├── alerts/
│   ├── log-policies/
│   └── service-instrumentation/
│
└── scripts/
    ├── health-checks/
    ├── backup-restore/
    ├── migration/
    └── tenant-operations/
```

These folders describe logical ownership only. Confirmed hosting direction: Vercel for the web application and Render for backend services/workers; Supabase provides PostgreSQL and Storage. The exact IaC/deployment format remains an implementation decision. Never commit real secrets, service-account keys, private certificates, or production environment files.

---

## 9. CI/CD and repository governance

### 9.1 CI checks

The exact workflow depends on the selected toolchain, but the pipeline should cover:
1. Formatting and linting.
2. Static type checks.
3. Unit tests.
4. Module/integration tests.
5. API/event schema validation.
6. Tenant-isolation test suite.
7. Dependency and secret scanning.
8. Build web/API/worker/Android artifacts as applicable.
9. Migration validation.
10. Staging smoke tests before production promotion.

### 9.2 Branch and review conventions

Suggested:
- `main`: protected, releasable branch.
- Short-lived feature branches.
- Pull requests required for merge.
- CI must pass before merge.
- Security-sensitive, tenant-isolation, auth, and data-migration changes require designated reviewer approval.
- Use CODEOWNERS to assign module owners when team structure is known.
- No direct production hotfix without a recorded review and follow-up PR.

### 9.3 Root governance files

| File | Purpose |
|---|---|
| `README.md` | Product overview, architecture links, local setup entry point |
| `CONTRIBUTING.md` | Branching, coding, testing, PR expectations |
| `SECURITY.md` | Vulnerability reporting and security policy |
| `CODEOWNERS` | Review ownership |
| `.editorconfig` | Consistent editor behavior |
| `.gitignore` | Exclude generated files, secrets, local artifacts |
| `.env.example` | Variable names and safe placeholders only |

---

## 10. Naming and code organization rules

1. Organize by business capability/feature, not only by technical file type.
2. Keep transport controllers thin; use application use cases.
3. Keep business rules in domain/application modules, not UI components.
4. Each module owns its persistence interface and invariants.
5. Avoid direct cross-module table access.
6. Keep shared kernel minimal and stable.
7. Use explicit names: `recording-processing-run`, `tenant-context`, `ai-output-review`.
8. Avoid generic dumping folders such as `misc`, `common2`, `helpers-all`, or giant `utils`.
9. Separate original AI output from human corrections.
10. Separate media objects from recording metadata.
11. Keep environment configuration outside source code and validate it at startup.
12. Use migration files for schema changes; never rely on manual production schema edits.
13. Add tests next to modules or in the central test tree according to one consistent convention.
14. Do not add microservice folders or deployment units until an ADR justifies them.
15. Do not introduce a separate shared frontend/backend model package if it creates unsafe coupling; API contracts are the boundary.

---

## 11. P0 implementation subset

Do not create every future folder as an empty placeholder on day one. Start with the following active modules:

- Identity & Access
- Organization
- CRM
- Recording
- AI Orchestration
- Review
- Workflow & Jobs
- Audit
- Notifications (only essential channels)
- Analytics (basic tenant-scoped reports)
- Platform Operations (minimum restricted support controls)

P1/P2 capabilities can be added when approved requirements and use cases exist.

---

## 12. Folder structure decision checklist

- [x] Confirm monorepo approach and apply top-level skeleton (`apps/`, `packages/`, `backend/`, `contracts/`, `infrastructure/`, `docs/`, `tests/`, `tools/`, `.github/`, and root governance files).
- [x] Web frontend stack confirmed: Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (`Motion`), Recharts, Vercel.
- [x] Backend language/framework/auth confirmed: Python + FastAPI + custom FastAPI auth (`Argon2id` + short-lived JWT + DB revocable refresh tokens) + SQLAlchemy; adapt `apps/api` and `backend/modules` to repository conventions.
- [x] Android technology confirmed: Kotlin + Jetpack Compose (`ADR-001`); adapt `apps/android` to Gradle conventions.
- [x] Database and migration location confirmed: Supabase PostgreSQL (FTS/`pg_trgm` P0 search) + Alembic centralized in `backend/migrations/`.
- [ ] Select API contract format and generation strategy.
- [x] Queue/job mechanism confirmed: Redis + Celery on Render worker service (`ADR-007`).
- [x] Object storage confirmed: Supabase Storage with private buckets; implement the approved manual user-selected recording import baseline.
- [x] AI/STT & Email/Commercial Billing baseline confirmed: Google Gemini (`google-genai`) + Gemini audio via `AIProviderPort` (model validation Open), Brevo email, Razorpay commercial billing (non-MVP).
- [ ] Select CI/workspace tooling.
- [ ] Define module owners and populate `CODEOWNERS`.
- [x] Record confirmed and resolved technology decisions in `docs/adr/` (`ADR-001`–`ADR-011`) and `docs/architecture/CallSync_TDD_v0.1.md`.

**End of CallSync Repository Folder Structure v1.2**
