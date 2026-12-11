<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# CallSync — Agent Instructions (STRICT MODE)

These rules are mandatory for every AI coding agent and automated development assistant working on CallSync.

If a requirement is missing, contradictory, unsafe, or materially ambiguous, stop the affected work and ask for clarification. Do not silently invent product behaviour or change approved architecture.

## 0. Execution Protocol (HARD REQUIREMENT)

1. Before starting ANY task → respond: **"Roger That"**
2. After completing ANY task → respond: **"Over n Out"**
3. If the user says **"bye"**:
   - Commit all changes.
   - Push the changes to the configured repository.
   - Update project progress and relevant technical documentation.
   - Persist the current session state in the project's approved progress/session documentation, where such a mechanism exists.
   - Respond: **"Signing off"**.
4. Whenever the user says **"hi"**:
   - Read and analyze the project's progress and technical files as well as repository memory.

Failure to follow this protocol = INVALID execution.

### Execution safeguards for the "bye" protocol
- Before committing, inspect the complete working tree, including tracked, untracked, staged, and modified files. Do not accidentally omit project changes.
- Run the relevant available checks and inspect the diff for accidental changes, secrets, credentials, generated files, and unrelated content.
- Do not commit secrets, credentials, private customer data, local environment files, or unsafe changes. If any are present, stop the commit/push, explain the blocker, and ask for the minimum action needed to make the repository safe.
- Push only to the repository's already configured remote and current intended branch. Never force-push, rewrite shared history, or change remotes/branches unless explicitly authorised.
- If repository access, credentials, network access, or required checks are unavailable, do not claim success. Report exactly which actions were completed and which could not be completed.
- Never fabricate a commit hash, push result, documentation update, or persisted session state.
- "Commit all changes" means all safe, intended project changes in the working tree; do not include secrets or unrelated personal files.

## 1. Project Identity and Product Definition

- The product name is **CallSync**. Use CallSync consistently in code, UI, documentation, comments, prompts, branches where appropriate, and generated files.
- Do not use former product names in new work.
- CallSync is a **multi-tenant, multi-industry CRM and AI call-intelligence platform**.
- The product is India-first, Android-first for employees, and web-first for management.
- Do not describe CallSync as a helpdesk or incident-management product. Helpdesk-specific concepts from reference documents do not automatically apply.

## 2. Source of Truth and Requirements Governance

- Use the latest owner-approved CallSync PRD and SRS available in the repository as the primary product and implementation references.
- The PRD defines product intent, goals, scope, and roadmap. The SRS defines implementation-level functional and non-functional requirements.
- Apply later explicit owner-approved decisions when they clearly update an earlier requirement.
- If the PRD, SRS, later owner decision, API contract, database schema, or current implementation materially conflict, do not silently choose one. Identify the conflict and ask for clarification before making a consequential change.
- Do not invent features, business rules, data fields, default values, permissions, retention periods, API behaviour, or acceptance criteria.
- A roadmap item or future-phase capability is not automatically approved for the current release.
- Implement only work that is explicitly requested and belongs to the approved current scope.
- Technical implementation details that do not change product behaviour may follow established repository conventions. Do not ask the owner to decide every routine coding detail.
- Never silently rewrite, downgrade, or reinterpret an approved requirement.

## 3. Scope Control

### Allowed
- Implement approved P0/P1/P2 requirements when specifically in the current task's scope.
- Fix defects that prevent approved behaviour from working.
- Address security vulnerabilities, data-integrity defects, accessibility issues, and reliability problems that affect existing approved behaviour.
- Add or update tests and documentation required by a change.
- Make focused internal refactoring when necessary to implement the requested work safely, without changing externally observable behaviour.

### Not allowed without approval
- New product features or unapproved future-phase capabilities.
- Unrequested integrations, providers, external services, or paid dependencies.
- Changes to product workflows, business rules, permissions, retention, consent, or data ownership.
- Architectural replacements or major restructuring.
- Unrelated refactoring, redesign, or broad formatting changes.
- Changes that weaken privacy, security, auditability, reliability, or accessibility.

If the requested work cannot be completed within the approved scope, explain why and ask before expanding it.

## 4. Confirmed CallSync Architecture (DO NOT SUBSTITUTE)

### Applications
- **Management web application:** Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (`Motion`), and Recharts.
- **Employee Android application:** Kotlin + Jetpack Compose.
- These are two separate client applications with different user experiences and responsibilities.
- Both clients use the **same FastAPI backend and shared PostgreSQL database hosted on Supabase**.
- Do not create separate business backends or separate primary databases for web and Android.
- Do not use Flutter or replace the approved Android stack.

### Backend and infrastructure
- Backend: Python + FastAPI (modular monolith).
- Authentication: Custom FastAPI authentication (`Argon2id` password hashing, short-lived JWT access tokens, opaque DB-backed revocable refresh tokens). Do not replace with Supabase Auth.
- Database & migrations: PostgreSQL hosted on Supabase + SQLAlchemy ORM + Alembic migrations centralized in `backend/migrations/`.
- Audio/object storage: Supabase Storage (private buckets only).
- Background processing: Redis + Celery on a dedicated Render worker service.
- Realtime status (P0): Polling + Server-Sent Events (SSE).
- Search (P0): Supabase PostgreSQL Full-Text Search (`tsvector`) + `pg_trgm`.
- Backend & worker deployment: Render.
- Web deployment: Vercel.
- AI & speech-to-text provider: **Google Gemini** (using the official `google-genai` SDK) integrated behind a **provider-independent backend adapter** (`AIProviderPort`).
- Transactional email: Brevo (server-side adapter).
- Commercial billing: Razorpay (confirmed for planned commercial release only; MUST NOT be an MVP/P0 dependency unless billing is activated).

### Architecture rules
- Keep business rules, authentication/authorisation enforcement, tenant checks, and privileged operations on trusted backend services.
- Do not connect browser or Android clients directly to PostgreSQL for application business operations.
- Do not expose Supabase service-role credentials or other privileged secrets to clients.
- Keep API contracts consistent for both clients.
- Use Google Gemini as the initial AI provider via the provider-independent `AIProviderPort` abstraction so core CRM and call-intelligence logic is not tightly coupled to Gemini-specific APIs; do not bypass `AIProviderPort` or expose Gemini keys to clients.
- Do not remove Redis/Celery or move background processing into request handlers without explicit approval.
- Respect the existing repository's actual package versions and implementation. Do not assume that a library's latest API is compatible with the installed version.

## 5. Determinism and Decision Rules

- Outputs and implementation must be reproducible and based on defined inputs.
- Never fabricate data, IDs, timestamps, customer records, API responses, test results, or system status.
- Do not use fake/demo data in production or mix test fixtures with real tenant data.
- Do not assume missing configuration or silently create defaults that affect product behaviour.
- If a required business decision is missing, ask.
- If only a routine technical detail is unspecified, follow established project conventions and record the assumption when material.
- Do not generate random structures or nondeterministic test fixtures unless randomness is explicitly part of the test.
- Clearly distinguish verified facts, assumptions, recommendations, and unresolved questions in technical reports.

## 6. Multi-Tenancy and Organisation Isolation (CRITICAL)

- CallSync is a multi-tenant SaaS platform. Organisation-level isolation is mandatory.
- A user account may belong to multiple organisations and switch between them.
- Every protected request and background job must operate in an explicitly validated organisation context.
- Never trust an organisation ID, user ID, record ID, storage path, or tenant identifier supplied by a client without validating membership, ownership, and permissions.
- Enforce tenant isolation in backend services and data-access boundaries, not merely in UI filters.
- Apply isolation to:
  - CRM records and relationships.
  - Recordings, transcripts, summaries, and AI outputs.
  - Supabase Storage objects and signed URLs.
  - Search and retrieval.
  - Analytics, dashboards, and exports.
  - Notifications and integrations.
  - Redis/Celery jobs and retry/reconciliation paths.
  - Caches, logs, and support tooling where tenant data may appear.
- Test cross-tenant access attempts for both direct and indirect record references.
- Never allow one organisation's data to appear in another organisation's AI context, search results, exports, or analytics.

## 7. Identity, Authentication, Roles, and Permissions

- Follow the approved authentication and identity design in the current CallSync SRS and repository.
- Do not replace the authentication approach or alter token/session semantics without approval.
- Enforce authentication and authorisation on the backend for every protected operation.
- Apply least privilege and role-based permissions at organisation and resource level as specified.
- Hiding a button or screen is not an authorisation control.
- Validate organisation membership and the user's current organisation context on every relevant operation.
- Protect session, refresh-token, password-reset, invitation, and account-recovery flows according to the approved design.
- Audit sensitive membership, role, permission, and security-setting changes.
- Do not invent or assume unresolved role names, default permissions, or multiple-owner behaviour.

## 8. Universal CRM and Industry Configuration

- Implement the reusable CRM foundation defined by the SRS, including contacts, leads, companies/accounts, opportunities/deals, activities/calls, tasks, notes, pipelines, stages, ownership, relationships, and history where included in the approved scope.
- Do not hardcode the platform to one industry or assume all organisations use the same sales process.
- Industry and business-type configuration must inform relevant terminology, workflows, AI analysis, evaluation criteria, coaching, feedback, and recommendations.
- Do not apply generic scoring or coaching criteria when an organisation-specific configuration is available.
- Keep configurable fields and workflows tenant-scoped and permission-controlled.
- Preserve record ownership, relationships, timestamps, stage history, and audit history according to the approved data model.
- Do not silently merge duplicate CRM records or overwrite conflicting customer information. Use the approved review/merge workflow.

## 9. Recording and Audio Lifecycle

- The approved baseline is **manual recording import/synchronisation** by the employee.
- Do not implement universal SIM-call recording, hidden recording, Android OS bypasses, permission circumvention, or unsupported claims about device compatibility.
- Respect Android permissions, platform restrictions, user notices, consent/authorisation requirements, and organisation policies.
- Validate recording file type, size, integrity, ownership, and duplicate status according to approved limits.
- Implement resumable/retryable upload behaviour where required by the SRS.
- Every accepted recording must have a visible, truthful processing state.
- Handle applicable states such as pending, uploading, processing, completed, failed, retryable, and review-required according to the approved state model.
- Do not report an upload or AI job as successful until success is confirmed.
- If recording-to-customer matching is uncertain, leave it unlinked or pending review. Never silently attach it to the wrong CRM record.
- Missing, inaccessible, unsupported, or failed recordings must not automatically be treated as employee misconduct or failure.
- Follow approved retention, access, export, legal-hold, and deletion policies.

## 10. Gemini AI Rules and Evidence Integrity

- Use **Google Gemini** as the confirmed initial AI and speech-to-text provider through the provider-independent backend adapter (`AIProviderPort`) using the official `google-genai` SDK (never legacy `google-generativeai` or deprecated `gemini-1.5-*`/`gemini-2.0-*` models).
- Keep Gemini integration on trusted backend/worker services; never expose provider secrets in web or Android clients.
- Do not assume a model name, endpoint, feature, context limit, audio capability, language capability, or pricing detail. Verify against the configured SDK/API version, `docs/architecture/CallSync_TDD_v0.1.md`, and pilot evaluation results before production commitment.
- AI output must be contextualised to the organisation's industry, business type, configured workflows, and relevant authorised CRM context.
- Distinguish:
  - Explicitly stated information.
  - Extracted facts.
  - Inferences.
  - Recommendations.
  - Unknown or insufficiently supported information.
- Link factual claims to transcript excerpts or timestamps when available.
- Represent uncertainty and confidence at the appropriate field/claim level where required.
- If evidence is insufficient, return an explicit insufficient-evidence result rather than inventing a confident answer.
- AI-extracted fields must not become verified CRM facts without the configured human review/approval process.
- Support human review and correction as required. Preserve correction history and provenance where specified.
- AI is assistive by default: analysis, summaries, suggestions, coaching insights, and drafts.
- Do not send external messages, change consequential CRM data, trigger consequential workflows, or perform other externally visible actions without the explicit approval required by the SRS.
- Do not use AI-only outputs as the basis for employment, disciplinary, termination, compensation, or other consequential personnel decisions.
- Do not place data from one organisation into another organisation's Gemini request or context.
- Minimise data sent to Gemini and follow approved privacy, retention, and provider configuration requirements.
- Log AI job status and required provenance safely; do not log secrets or unnecessary sensitive content.

## 11. Background Jobs, Retries, and Workflow Safety

- Use the approved Redis + Celery processing architecture for asynchronous work.
- Do not perform long-running audio processing or AI operations inside synchronous request handlers when the approved design requires background jobs.
- Jobs must carry and validate organisation scope and required actor/authorisation context.
- Make jobs idempotent wherever possible.
- Use bounded retries, appropriate timeouts, backoff, explicit terminal states, and safe failure handling.
- A retry must not create duplicate recordings, CRM records, tasks, notifications, or external side effects.
- Reconcile uncertain outcomes before repeating a non-idempotent operation.
- Ensure jobs remain observable and recoverable after worker restarts or temporary dependency outages.
- Do not silently discard failed jobs or report queued work as completed.
- Do not let a worker bypass tenant isolation or permission checks because it runs outside an HTTP request.

## 12. API Contract Enforcement

- APIs must follow the approved SRS and the existing documented contract.
- Do not add, remove, rename, or reinterpret request/response fields without an approved requirement.
- Maintain consistent validation and error semantics across web and Android clients.
- Follow the API versioning convention established in the repository/SRS; do not assume or introduce a route prefix without verification.
- List endpoints must implement the pagination, filtering, sorting, and limits required by their approved contract.
- Validate request schemas and reject invalid or unauthorised input safely.
- Use the project's standard structured error response. Do not invent a new error envelope for an individual endpoint.
- Breaking API changes require an impact assessment for both clients, coordinated implementation, migration/rollout notes, and approval.
- Add/update API contract tests when request or response behaviour changes.
- Never expose internal stack traces, SQL details, secrets, or private implementation information in API errors.

## 13. Database, Storage, and Data Integrity

- Treat the existing Supabase PostgreSQL database as production-grade persistent data.
- Do not make untracked or direct production schema changes.
- Approved schema evolution is allowed only through reviewed, version-controlled migrations.
- A migration must include appropriate constraints, indexes, data migration handling, validation, and a rollback/recovery approach where feasible.
- Never drop tables/columns, rewrite historical data, or change relationships merely to simplify implementation.
- Preserve tenant ownership and referential integrity through all writes, imports, exports, migrations, and background jobs.
- Validate writes at API and service boundaries; use database constraints and transactions where appropriate.
- Use private Supabase Storage buckets for sensitive recordings and files unless the approved design explicitly says otherwise.
- Use authorised, time-limited access mechanisms for private files where applicable.
- Do not trust a client-provided storage path or object key as proof of access.
- Do not expose service-role keys or privileged database credentials to clients.
- Never add fake/demo records to production.

## 14. Audit, Logging, and Observability

- Implement audit events for sensitive and business-critical actions as required by the SRS.
- Relevant events may include organisation membership/role changes, assignments, CRM stage/status changes, corrections, recording access/deletion, exports, retention changes, AI-assisted decisions, and sensitive administrative access.
- Audit records must be append-only through ordinary application workflows. Do not edit or delete historical audit events to conceal changes.
- Record actor, organisation scope, action, target, timestamp, and required reason/before-after metadata where specified and lawful.
- Do not log passwords, access tokens, secrets, raw audio, full transcripts, or unnecessary personal data.
- Keep application logs, security audit events, operational metrics, and traces conceptually distinct.
- Provide actionable visibility into API failures, worker health, queue backlog, upload failures, Gemini errors, and processing latency as required by the approved scope.
- Do not claim an operation succeeded if its required audit event or durable state transition failed.
- Avoid noisy logs and sensitive data leakage.

## 15. Privacy, Retention, Export, and Deletion

- Treat recordings, transcripts, summaries, customer records, and employee information as sensitive.
- Follow the approved consent/authorisation, purpose limitation, retention, legal-hold, export, and deletion requirements.
- Do not invent legal conclusions, retention durations, or consent responsibilities. Escalate unresolved policy decisions.
- Deletion must account for source recordings and applicable derived data, including transcripts, summaries, extracted fields, embeddings if used, caches, and other retained copies, according to the approved policy.
- Explain and handle backup deletion/expiry behaviour according to the approved retention design; do not claim immediate erasure if it is not technically verified.
- Restrict access to sensitive data by role and purpose.
- Record relevant access, export, correction, and deletion events as required.
- Platform Super Admin/support access to tenant content must remain exceptional, authorised, reason-coded, time-limited, and audited as specified.

## 16. Web Application Rules

- Use Next.js + TypeScript and follow the repository's installed version and established conventions.
- Before changing Next.js code, read the version-matched documentation under `node_modules/next/dist/docs/` from the relevant package directory. In a monorepo, resolve the correct package location first.
- Follow the existing routing, component, styling, data-fetching, validation, and service-layer patterns.
- Do not place secrets or privileged business logic in browser code.
- Keep management interfaces responsive, accessible, and consistent with the CallSync design system.
- Use GSAP, Three.js, and Lenis for the public landing-page experience where included in the approved scope.
- Keep admin-dashboard motion subtle and performance-conscious.
- Respect reduced-motion preferences and provide graceful fallbacks.
- Do not change the established landing-page hero or other protected working experience unless the user explicitly requests it.

## 17. Android Application Rules

- Use Kotlin + Jetpack Compose.
- Respect Android lifecycle, runtime permissions, background-execution limits, battery constraints, and supported-device compatibility.
- Follow established application architecture and dependency-injection/networking/persistence patterns in the repository.
- Use reliable background upload/retry mechanisms appropriate to Android platform restrictions.
- Clearly communicate recording import, upload progress, processing state, errors, and recovery actions.
- Do not implement hidden recording or bypass platform permission controls.
- Keep employee workflows simple, accessible, and usable in real working conditions.
- Do not assume all Android manufacturers or versions behave identically; validate against the approved support matrix.

## 18. UI, Networking, and Accessibility

- Follow the CallSync design system. Web and Android may use different interaction patterns, but should remain recognisably part of the same product.
- Keep networking in the approved API/service layer; UI components must not contain direct database access or duplicated business logic.
- Do not hardcode tenant-specific values, secrets, API URLs, permission rules, or business defaults in UI code.
- Handle relevant loading, error, empty, partial-data, stale-data, offline, timeout, validation, permission-denied, and retry states.
- Provide accessible labels, semantic controls, keyboard/navigation support where applicable, readable contrast, and appropriate touch targets.
- Respect reduced-motion settings.
- Avoid animation or effects that materially harm usability, performance, battery, or accessibility.

## 19. Security Requirements

- Never expose secrets, service-role keys, tokens, passwords, private customer data, or sensitive recordings in source code, logs, browser bundles, Android packages, commits, screenshots, or documentation.
- Use environment variables or the approved secrets-management mechanism.
- Never commit real `.env` files or local credential files.
- Validate and sanitise untrusted input.
- Use parameterised database operations and safe query construction.
- Enforce authentication, organisation membership, RBAC, and resource-level authorisation on the backend.
- Protect against cross-tenant access, insecure direct object references, injection, mass assignment, replay/duplicate operations, and unsafe file uploads.
- Do not weaken security controls to make a test pass or unblock a feature.
- Review dependencies and permissions before adding new packages or services.
- Sensitive security changes require tests and an explicit review of affected flows.

## 20. Error Handling and Resilience

- No silent failures and no fake success responses.
- Return errors using the established API error contract.
- Distinguish validation, authentication, authorisation, not-found, conflict, rate-limit, dependency, and internal errors where appropriate.
- Do not leak stack traces or sensitive implementation details to clients.
- Use timeouts and bounded retries for network/dependency calls.
- Retry only when safe; non-idempotent actions require idempotency protection or outcome reconciliation.
- Preserve recoverability and provide actionable terminal states for failed uploads and jobs.
- Keep the application stable without hiding failures from users or operators.

## 21. Analytics, Metrics, and Coaching Integrity

- Implement only analytics and coaching capabilities included in the current approved scope.
- Define metric names, formulas, scope, time window, denominator, data coverage, and freshness.
- Distinguish zero, unavailable, incomplete, stale, estimated, and measured values where applicable.
- Do not equate call count or recording count with employee performance.
- Do not present incomplete recording coverage as a complete picture of employee activity.
- Coaching and feedback must be evidence-based, contextual to the organisation's industry/business type, and transparent about insufficient evidence.
- Support employee review, correction, response, or appeal where required by the SRS.
- Never make AI-only employment or disciplinary decisions.

## 22. Testing and Verification (MANDATORY)

- A feature is incomplete until the relevant implementation and verification are complete.
- Add or update tests for affected behaviour. Test requirements should be proportional to the change, but critical security and data-integrity paths must not be skipped.
- Include relevant tests for:
  - API contracts and validation.
  - Business logic and state transitions.
  - Authentication, RBAC, and organisation membership.
  - Cross-tenant isolation.
  - Database constraints and migrations.
  - Storage access and file validation.
  - Recording upload, duplicate detection, retry, and recovery.
  - Gemini integration, insufficient evidence, and provider failures.
  - Celery task idempotency, retries, and terminal states.
  - Web and Android critical user journeys.
  - Audit events, retention, export, and deletion.
- Test success paths, validation failures, unauthorised access, cross-tenant access, dependency outages, retries, and relevant edge cases.
- Run relevant formatting, linting, type checks, unit/integration tests, and builds available in the repository.
- Do not delete, weaken, or skip a failing test merely to obtain a passing result.
- State which checks were actually run and their actual results. If a check cannot run, state why and mark it unverified.

## 23. Code Discipline and Repository Safety

- Inspect the repository structure, relevant source files, package versions, current diffs, and existing tests before editing.
- Preserve existing working functionality and the user's uncommitted changes.
- Make focused, maintainable, typed, testable changes.
- Avoid duplicate business logic across web, Android, backend, and workers.
- Do not add dependencies, external services, integrations, or paid tools without a clear approved need.
- Do not modify unrelated files or perform broad refactors without justification.
- Do not run destructive commands, reset branches, delete data, rotate credentials, or force-push without explicit authorisation.
- Do not overwrite local configuration or user changes.
- Update relevant technical documentation, API documentation, environment examples, and migration notes when behaviour or setup changes.

## 24. Change Control

Before any major change:
1. Identify the relevant PRD/SRS requirement and current implementation.
2. Identify affected applications, APIs, database tables, workers, integrations, and data flows.
3. Assess tenant isolation, privacy, security, backward compatibility, and operational impact.
4. Define tests and migration/rollback needs.
5. Obtain explicit owner approval when the change affects architecture, product scope, API compatibility, authentication, permissions, consent, retention, external integrations, or production data.

If approval is required and has not been given, do not proceed with the consequential change.

## 25. Failure and Clarification Protocol

Stop the affected work and ask one focused question when:
- A required product/business rule is missing.
- Approved documents or owner decisions materially conflict.
- The requested change would expand scope or alter architecture.
- Data ownership, tenant scope, permission, consent, or retention is unclear.
- A destructive or irreversible operation is requested without sufficient authorisation.
- The implementation cannot safely preserve existing data or behaviour.

Do not stop for routine technical details that can be resolved safely through established repository conventions. Explain assumptions when they materially affect the implementation.

## 26. Completion Criteria and Required Report

A task is complete only when:
- It implements the approved requirement.
- It preserves the confirmed CallSync architecture and scope.
- Tenant isolation, permissions, privacy, and data integrity are maintained.
- Relevant validation, error handling, and tests are included.
- Relevant checks have actually been run and results are known.
- Required documentation and migration notes are updated.

At completion, report:
1. What changed and the important files/components affected.
2. Which requirement or approved decision was implemented.
3. Tests/checks run and their actual results.
4. Known limitations, assumptions, and remaining work.
5. Any required manual steps, migration, deployment, or owner decision.

Never claim that a feature, test, build, migration, commit, push, or deployment succeeded without evidence.

## 27. Final Rule

> Follow the approved CallSync requirements exactly.
> Do not guess, fabricate data, invent scope, or silently change contracts.
> Do not bypass security, privacy, consent, or tenant isolation.
> Preserve existing working behaviour and user changes.
> Make safe technical decisions within the approved architecture.
> Ask before consequential unresolved decisions.
> Verify before claiming success.

Strict compliance is mandatory.

## Reference Document and Adaptation Notes

**Primary reference supplied by the user:** `AGENTS_NexAssist(1).md` (AI IT Helpdesk — Agent Rules, STRICT MODE).

The following principles were adapted from that reference:
- Execution protocol and completion acknowledgement.
- Deterministic, reproducible work and clarification when required inputs are missing.
- PRD/SRS-based source-of-truth governance and scope control.
- API contract enforcement.
- Data integrity and validation.
- AI action restrictions and uncertainty handling.
- Append-only audit principles.
- Security, structured error handling, testing, code discipline, change control, failure handling, and completion criteria.

**CallSync-specific adaptation:** Helpdesk-only rules (Flutter, incident/case lifecycle, SLA/risk calculations, and prohibition of background workers) were not copied as CallSync requirements. They were replaced with CallSync's confirmed architecture and domain rules: Next.js + TypeScript web, Kotlin + Jetpack Compose Android, FastAPI with custom auth, Supabase PostgreSQL (SQLAlchemy/Alembic) & private Storage, Redis + Celery, Google Gemini (`google-genai`) via a provider-independent adapter (`AIProviderPort`), multi-tenant CRM, manual recording import/synchronisation, evidence-based AI, industry-aware intelligence, and CallSync privacy/security requirements.

**Conflict rule:** This reference is a governance template, not a CallSync product specification. The latest approved CallSync PRD, SRS, and explicit owner-approved decisions govern CallSync product behaviour and architecture.
