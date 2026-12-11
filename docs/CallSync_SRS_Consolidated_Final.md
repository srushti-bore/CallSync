# CallSync — Software Requirements Specification (SRS)

**Document ID:** MAT-SRS-001  
**Version:** 1.3 — P0 TDD-Aligned Baseline  
**Date:** 9 December 2026  
**Status:** Consolidated requirements baseline aligned with Step 0 TDD decisions (`CallSync_TDD_v0.1.md`) and ADRs (`ADR-001`–`ADR-011`)  
**Product:** CallSync — Universal CRM and AI Call Intelligence Platform

---

## Document Control

| Field | Value |
|---|---|
| Document title | CallSync Software Requirements Specification |
| Document ID | MAT-SRS-001 |
| Version | 1.3 |
| Status | P0 TDD-aligned baseline |
| Product owner | CallSync product team |
| Primary audience | Product, engineering, QA, security, operations, pilot customers |
| Confirmed stack baseline | Web (Next.js + TypeScript, Tailwind CSS, shadcn/ui, Geist, GSAP, Lenis, Framer Motion, Recharts, Vercel), Android (Kotlin + Jetpack Compose, manual recording import), Backend (Python + FastAPI, custom FastAPI auth with Argon2id/JWT/DB refresh tokens, SQLAlchemy, Alembic, Render), Queue (Redis + Celery on Render worker), Data/Storage (Supabase PostgreSQL, PostgreSQL FTS/trigram search, private Supabase Storage buckets), Realtime (Polling/SSE), AI/STT (Google Gemini `google-genai` via provider-independent adapter), Email (Brevo), Commercial Billing (Razorpay, post-MVP) |
| Open technology & policy decisions | Gemini model/benchmark ratification (`DEC-006`/`DEC-016`), push/in-app notification providers (`DEC-009`), observability stack (`DEC-012`), retention/consent/pilot/NFR/migration specifics (`DEC-013`–`DEC-017`, `DEC-019`–`DEC-020`) |

### Revision history

| Version | Date | Description |
|---|---|---|
| 1.0 | 8 December 2026 | Initial CallSync requirements baseline |
| 1.1 | 8 December 2026 | Consolidated improvements covering CRM foundations, Android recording workflows, AI governance, tenant isolation, reliability, testing, and operational readiness |
| 1.2 | 9 December 2026 | Integrated confirmed technology stack, system architecture, database/ORM/migration baseline, custom FastAPI auth, provider-independent Gemini AI/STT boundaries, Brevo email, non-MVP Razorpay commercial billing, deployment/testing alignment, and Technology Decision Register |
| 1.3 | 9 December 2026 | Ratified Step 0 P0 TDD decisions (`Kotlin + Jetpack Compose`, `Redis + Celery` on Render worker, `Argon2id` + short-lived JWT + DB-backed revocable refresh tokens, Polling/SSE, PostgreSQL FTS/trigram, `google-genai` candidate models) and unified P0 scope for bulk CSV employee import (`ORG-010`), CRM duplicate merge (`CRM-015`), custom CRM fields (`CRM-016`), and chunked/resumable uploads (`REC-015`) |

### Requirement conventions

- **MUST**: mandatory for the stated release or capability.
- **SHOULD**: expected unless a documented and approved reason exists.
- **MAY**: optional capability.
- **P0**: required for the initial pilot/release.
- **P1**: important follow-on capability.
- **P2**: later enhancement.
- Each requirement has a stable identifier to support design, implementation, testing, and change traceability.
- Requirements are technology-neutral unless a technology decision is explicitly marked as confirmed.

---

# 1. Introduction

## 1.1 Purpose

This Software Requirements Specification defines the functional and non-functional requirements for CallSync, a multi-tenant, multi-industry Customer Relationship Management (CRM) platform with AI-powered call intelligence.

It establishes a common requirements baseline for product discovery, architecture, implementation, verification, security review, and pilot readiness. It is intended to reduce ambiguity between product expectations and engineering implementation.

## 1.2 Product vision

CallSync aims to provide organizations with a configurable CRM foundation that can support different industries without creating a separate application for every industry. Its primary differentiator is the combination of complete CRM workflows with AI-assisted analysis of customer conversations and calls.

The platform will provide:
- A shared CRM foundation for customers, leads, accounts, opportunities, activities, and tasks.
- Configurable terminology, fields, pipelines, workflows, and organization structures.
- An employee-facing Android experience.
- A web-based management and administration experience.
- Call recording intake and lifecycle management.
- AI-assisted transcription, summaries, extraction, evaluation, and recommendations.
- Reporting and operational visibility for managers and administrators.
- Strong tenant isolation and organization-scoped access control.

## 1.3 Scope

This SRS covers the product capabilities, system boundaries, user roles, functional requirements, quality attributes, security expectations, data requirements, integration boundaries, and release criteria.

It does not constitute a detailed technical design. Detailed implementation decisions are to be documented in a Technical Design Document (TDD) after the open architecture decisions in this SRS are resolved.

## 1.4 Intended audience

- Product owner and product managers
- UX/UI designers
- Frontend and Android engineers
- Backend and platform engineers
- AI/ML engineers
- QA and automation engineers
- Security and privacy reviewers
- DevOps/SRE and support teams
- Pilot organizations and designated stakeholders

## 1.5 Product principles

1. **Universal foundation, configurable experience:** common CRM concepts should be reusable while industry-specific differences are configurable.
2. **Tenant isolation by design:** every tenant-owned record and operation must be scoped to the correct organization.
3. **AI as an assistant:** AI output must be reviewable, correctable, and traceable; it must not silently replace human judgment in consequential workflows.
4. **Evidence over unsupported confidence:** AI-generated claims should link to source call evidence where possible and communicate uncertainty.
5. **Mobile employee experience:** employees should be able to complete core assigned work from Android.
6. **Web management experience:** managers and administrators should have a comprehensive web workspace.
7. **Resilient ingestion:** recording upload and processing must tolerate intermittent connectivity, retries, and partial failures.
8. **Operational transparency:** failures, processing states, costs, and quality must be observable.
9. **Privacy and lawful use:** recording, transcription, retention, and AI processing must be designed around applicable legal and contractual obligations.
10. **Incremental extensibility:** the initial release should avoid premature microservice complexity while preserving clear module boundaries.

---

# 2. Product Overview

## 2.1 Product description

CallSync is a multi-tenant CRM and AI call intelligence platform. Organizations use it to manage customer relationships and work pipelines, capture or import authorized call recordings, derive structured insights from conversations, and use those insights to improve follow-up and operational decisions.

## 2.2 Target customers

The product is intended for organizations in multiple industries where customer interactions, leads, sales pipelines, service conversations, or employee-customer calls are important.

The initial pilot must validate the shared platform against a small number of representative industries. CallSync MUST NOT claim that every industry workflow is supported merely because the data model is configurable.

## 2.3 Product surfaces

| Surface | Primary users | Purpose | Priority |
|---|---|---|---|
| Web application | Owners, admins, managers, supervisors | Organization setup, CRM management, analytics, configuration, review | P0 |
| Android application | Employees and field/sales/service staff | Assigned work, customer records, call-related workflows, recording upload | P0 |
| Super Admin workspace | Restricted CallSync internal operators | Platform-level support and tenant operations | P0, restricted |
| Background processing | System services | Recording processing, AI tasks, notifications, retries | P0 |

## 2.4 System boundary

CallSync is responsible for its application workflows, authorization, CRM data, recording lifecycle, AI orchestration, auditability, and operational monitoring.

External systems may provide identity, telephony, storage, AI inference, messaging, analytics, or other integrations. Their use is subject to explicit architecture and vendor decisions.

---

# 3. Release Scope and Priorities

## 3.1 P0 — Initial pilot baseline

The initial pilot MUST include:

- Tenant and organization creation.
- User authentication and organization membership.
- Role- and permission-based authorization.
- Configurable organization hierarchy sufficient for pilot organizations.
- Web management application.
- Android employee application.
- Core CRM entities and workflows.
- Lead, contact, account/customer, opportunity/deal, activity, and task management.
- Recording import and upload lifecycle.
- Recording processing status and failure visibility.
- AI call transcription and core call intelligence, subject to provider and language validation.
- Human review and correction of AI outputs.
- Basic dashboards and operational reports.
- Audit events for security-sensitive and business-critical actions.
- Tenant isolation tests.
- Data retention and deletion controls.
- Background job retries and idempotency.
- Basic observability, error reporting, and support tooling.

## 3.2 P1 — Follow-on capabilities

- Advanced workflow automation.
- More configurable industry-specific modules.
- Advanced sales and service analytics.
- Coaching scorecards and configurable evaluation rubrics.
- Advanced custom fields and validation rules.
- More integration connectors.
- Enhanced bulk import/export and migration tools.
- Advanced notification preferences.
- Additional language and dialect quality improvements.
- More granular manager coaching and team comparisons.

## 3.3 P2 — Later enhancements

- Advanced predictive insights.
- Sophisticated forecasting.
- Advanced AI-assisted workflow suggestions.
- Expanded marketplace or partner integrations.
- Additional mobile platform support.
- Advanced cross-channel customer interaction intelligence.
- More extensive configurable industry templates.

## 3.4 Explicit exclusions from P0

Unless separately approved, the initial release does not promise:

- Universal automatic SIM call recording on every Android device.
- Automatic recording of every call regardless of device, OS, dialer, carrier, or regional restrictions.
- An iOS employee application.
- Autonomous AI actions that change customer records or send customer communications without configured authorization and human control.
- AI-only employee performance, disciplinary, hiring, or termination decisions.
- A fully bespoke application for every industry.
- A microservices architecture or Kubernetes orchestration as a P0 requirement.
- Commercial payment and billing dependencies (including Razorpay) in the MVP/P0 release unless commercial billing is explicitly activated.
- Unvalidated or unapproved technology choices outside the confirmed baseline and Technology Decision Register (Section 20 and Section 24).

---

# 4. Users, Roles, and Permissions

## 4.1 User categories

| Role | Description |
|---|---|
| Organization Owner | Owns the tenant relationship and has the highest organization-level authority |
| Organization Admin | Manages organization configuration, users, roles, and operational settings |
| Manager | Oversees a team, pipeline, assignments, and team performance |
| Supervisor | Reviews work and call intelligence within an assigned scope |
| Employee | Manages assigned customers, leads, tasks, and permitted call workflows |
| Read-only/Auditor | Views permitted records and reports without modifying business data |
| CallSync Super Admin | Restricted internal platform operator with platform-level capabilities |

Role names may be configurable in the future, but permission semantics MUST remain explicit and testable.

## 4.2 Authorization requirements

| ID | Priority | Requirement |
|---|---|---|
| AUTH-001 | P0 | The system MUST authenticate users before granting access to protected application resources. |
| AUTH-002 | P0 | The system MUST authorize each protected action using the user's effective permissions and organization context. |
| AUTH-003 | P0 | A user MUST only access organizations for which they have an active membership or an explicitly authorized platform-level support grant. |
| AUTH-004 | P0 | Organization roles MUST be scoped to an organization and MUST NOT implicitly grant access to another tenant. |
| AUTH-005 | P0 | The system MUST support role-based permissions for create, read, update, delete, assign, export, configure, and review actions where applicable. |
| AUTH-006 | P0 | The system MUST support record-level or team-level scope restrictions for employee and manager access. |
| AUTH-007 | P0 | The system MUST deny access by default when authorization context is missing, invalid, or ambiguous. |
| AUTH-008 | P0 | Permission changes MUST take effect within a defined session/token invalidation policy. |
| AUTH-009 | P0 | Sensitive administrative actions MUST be auditable. |
| AUTH-010 | P0 | CallSync Super Admin access MUST be separate from ordinary tenant roles and protected by stronger operational controls. |
| AUTH-011 | P0 | Support access to tenant data MUST be purpose-limited, authorized, time-bounded where feasible, and audited. |
| AUTH-012 | P1 | The system SHOULD support custom role definitions using a permission catalogue. |
| AUTH-013 | P0 | User authentication MUST be implemented as custom FastAPI authentication on the backend rather than delegating primary application authentication to Supabase Auth. |
| AUTH-014 | P0 | Passwords MUST be hashed using **Argon2id**; credential verification, JWT signing, and token-storage mechanics MUST follow the ratified TDD (`CallSync_TDD_v0.1.md`, `ADR-004`). |
| AUTH-015 | P0 | Access tokens MUST be short-lived signed JWTs validated against server-side user/membership state, and refresh tokens MUST use opaque DB-backed tokens (stored hashed) with single-use rotation and token-family reuse detection. |
| AUTH-016 | P0 | The system MUST support immediate token revocation on logout, password reset/change, membership deactivation, and privilege reduction via `auth_epoch` invalidation and refresh-token revocation. |

## 4.3 Custom FastAPI authentication boundaries

CallSync uses **custom FastAPI authentication** as its confirmed authentication architecture:
- FastAPI owns credential verification (`Argon2id`), short-lived JWT access-token issuance, DB-backed opaque refresh-token rotation/revocation, and session/membership validation (`ADR-004`).
- Supabase Auth MUST NOT be introduced as a replacement for custom FastAPI authentication.
- Refresh-token reuse triggers immediate revocation of the token family and emits a security audit event.
- All authentication successes, failures, password resets, token revocations, role/permission changes, and organization-context switches MUST emit structured, tenant-attributed audit events without logging plaintext passwords or raw tokens.

## 4.4 Minimum permission domains

The permission model SHOULD distinguish at least:

- Organization settings
- User and membership management
- Role and permission management
- CRM records
- Pipeline and stage configuration
- Task and activity management
- Recording access
- AI output review and correction
- Analytics and reports
- Data import and export
- Integration configuration
- Audit log access
- Billing and subscription administration, if introduced
- Platform support operations

## 4.5 Multi-organization membership

A user MAY belong to more than one organization. The active organization context MUST be explicit and MUST be validated on every request. Switching organizations MUST NOT cause data from the previous organization to remain accessible through cached state or stale authorization.

---

# 5. Organization, Hierarchy, and Onboarding

## 5.1 Organization model

An organization represents a tenant boundary. Organization-owned data MUST be associated with exactly one tenant unless a documented global reference-data exception exists.

## 5.2 Hierarchy

The platform MUST support an organization hierarchy suitable for teams, departments, branches, regions, or reporting lines. The hierarchy MUST be configurable enough to support different pilot organizations without requiring code changes for every structural variation.

## 5.3 Requirements

| ID | Priority | Requirement |
|---|---|---|
| ORG-001 | P0 | An authorized owner or platform workflow MUST be able to create an organization. |
| ORG-002 | P0 | Each organization MUST have a stable unique identifier. |
| ORG-003 | P0 | The system MUST store organization status and lifecycle state. |
| ORG-004 | P0 | An organization admin MUST be able to invite or onboard users. |
| ORG-005 | P0 | User membership MUST include organization, role, status, and relevant scope assignments. |
| ORG-006 | P0 | The system MUST support activation, suspension, and deactivation of memberships. |
| ORG-007 | P0 | The system MUST prevent inactive or suspended memberships from accessing tenant resources. |
| ORG-008 | P0 | The system MUST support a configurable hierarchy of teams or equivalent organizational units. |
| ORG-009 | P0 | Managers MUST only view subordinate or assigned team data within their granted scope. |
| ORG-010 | P0 | The system MUST support bulk employee CSV onboarding with preview, validation, and row-level outcomes (aligned with PRD `ADM-003`). |
| ORG-011 | P1 | The system SHOULD support hierarchy changes without corrupting historical ownership or audit records. |

## 5.4 Onboarding

Onboarding SHOULD collect only information necessary for account setup, organization membership, and required workflows. The system MUST validate invitations, prevent unauthorized membership creation, and provide a clear state for pending, accepted, expired, revoked, and completed invitations.

---

# 6. Tenant Isolation and Data Access

## 6.1 Core rule

Tenant isolation is a mandatory security property, not merely a user-interface filter. Every tenant-owned operation MUST be scoped and verified at the server or trusted data-access layer.

## 6.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| TEN-001 | P0 | Every tenant-owned record MUST contain or be unambiguously associated with an organization identifier. |
| TEN-002 | P0 | Every API request accessing tenant data MUST resolve and validate an authorized organization context. |
| TEN-003 | P0 | The server MUST NOT trust a client-supplied organization identifier without membership and permission validation. |
| TEN-004 | P0 | Database queries MUST enforce tenant scope through a centralized and testable data-access policy. |
| TEN-005 | P0 | Background jobs MUST carry an explicit tenant context and MUST validate it before reading or writing tenant data. |
| TEN-006 | P0 | File and recording storage paths or access policies MUST prevent cross-tenant access. |
| TEN-007 | P0 | Search, analytics, exports, caches, and notifications MUST preserve tenant boundaries. |
| TEN-008 | P0 | Real-time subscriptions or event streams MUST authorize tenant and record scope before delivering data. |
| TEN-009 | P0 | Tenant identifiers MUST be included in audit and operational events where appropriate. |
| TEN-010 | P0 | Automated tests MUST attempt cross-tenant access for all major resource categories. |
| TEN-011 | P0 | A missing tenant context MUST result in denial, not fallback to a default organization. |
| TEN-012 | P1 | The system SHOULD support documented platform-level aggregate operations without exposing tenant records unnecessarily. |

## 6.3 Tenant isolation test cases

At minimum, tests MUST verify that:
- A user from Tenant A cannot read, update, delete, export, or infer records belonging to Tenant B.
- A manipulated record ID does not bypass tenant scope.
- A background job cannot process a recording under the wrong tenant.
- A signed file URL cannot be used to access another tenant's file.
- Search and analytics do not return cross-tenant results.
- Cached responses are not reused across organizations.
- Notifications are not delivered to users outside the authorized tenant and scope.

---

# 7. Web Application

## 7.1 Overview

The web application is the primary management workspace for owners, admins, managers, and supervisors. It MUST provide responsive layouts appropriate for supported desktop and tablet viewports.

## 7.2 Confirmed web frontend stack

The management web application uses the following confirmed technology stack, hosted on **Vercel**:

- **Framework & language:** Next.js + TypeScript (confirmed).
- **Styling & components:** Tailwind CSS and `shadcn/ui` (confirmed).
- **Typography:** Geist (confirmed).
- **Animation:** GSAP, Lenis, and Framer Motion (`Motion`) (confirmed; must respect reduced-motion preferences and avoid degrading dashboard usability or performance).
- **Data visualization:** Recharts (confirmed).
- **Deployment:** Vercel (confirmed).

The specific Next.js rendering boundary per route, client-side state-management pattern, and API client generation remain design decisions in the TDD. Web components MUST communicate only with the FastAPI backend APIs and MUST NOT connect directly to Supabase PostgreSQL or embed privileged service secrets.

## 7.3 Requirements

| ID | Priority | Requirement |
|---|---|---|
| WEB-001 | P0 | The web application MUST provide authenticated access to authorized organization users. |
| WEB-002 | P0 | The application MUST clearly display the active organization context. |
| WEB-003 | P0 | Users MUST only see navigation items and actions permitted by their effective permissions. |
| WEB-004 | P0 | The application MUST provide CRM record list, detail, create, and edit workflows according to permissions. |
| WEB-005 | P0 | Managers MUST be able to view assigned team work and permitted performance summaries. |
| WEB-006 | P0 | Authorized users MUST be able to review recording processing status and AI outputs. |
| WEB-007 | P0 | The application MUST communicate loading, empty, success, validation, and error states. |
| WEB-008 | P0 | Destructive or irreversible actions MUST require confirmation and appropriate authorization. |
| WEB-009 | P0 | Forms MUST validate required fields and communicate actionable validation errors. |
| WEB-010 | P0 | The application MUST avoid exposing secrets or privileged configuration to the browser. |
| WEB-011 | P1 | The application SHOULD support configurable dashboard widgets and saved views. |
| WEB-012 | P1 | The application SHOULD support accessible keyboard navigation and screen-reader semantics. |

---

# 8. Android Employee Application

## 8.1 Overview

The Android application is the employee-facing workspace for daily CRM activity, assignments, customer information, and authorized recording workflows.

## 8.2 Recording platform limitation and technical status

- **Android framework status (Confirmed):** CallSync uses a native Android employee application built with **Kotlin + Jetpack Compose** (`DEC-001`, `ADR-001`).
- **Manual recording import baseline (Confirmed):** CallSync MUST NOT promise universal automatic SIM call recording or background recording discovery. Android recording availability depends on OS version, device manufacturer, dialer, carrier, permissions, regional restrictions, and applicable law. The P0 baseline MUST support an explicit, manual user-selected audio import/upload path (`ACTION_OPEN_DOCUMENT` / Storage Access Framework). Any device-specific recording integration MUST be separately validated and clearly disclosed.

## 8.3 Requirements

| ID | Priority | Requirement |
|---|---|---|
| AND-001 | P0 | Employees MUST be able to authenticate and access only their authorized organization context. |
| AND-002 | P0 | Employees MUST be able to view assigned leads, customers, opportunities, and tasks within their scope. |
| AND-003 | P0 | Employees MUST be able to view permitted customer details and interaction history. |
| AND-004 | P0 | Employees MUST be able to create and update permitted CRM activities. |
| AND-005 | P0 | Employees MUST be able to view task due dates, status, and relevant customer context. |
| AND-006 | P0 | The application MUST provide an authorized recording import/upload workflow. |
| AND-007 | P0 | The application MUST display upload progress and recording processing status. |
| AND-008 | P0 | Interrupted uploads MUST be recoverable or safely restartable without creating uncontrolled duplicates. |
| AND-009 | P0 | The application MUST communicate unsupported recording sources or file formats. |
| AND-010 | P0 | The application MUST NOT imply that a call was recorded when no valid recording is available. |
| AND-011 | P0 | The application MUST protect locally stored authentication material and sensitive cached data. |
| AND-012 | P0 | Logout and membership revocation MUST prevent subsequent access to protected application data. |
| AND-013 | P1 | The application SHOULD support limited offline access to explicitly approved cached data. |
| AND-014 | P1 | The application SHOULD synchronize offline changes with conflict detection and clear user feedback. |
| AND-015 | P1 | The application SHOULD support push notifications for authorized assignments and processing events. |
| AND-016 | P0 | The application MUST perform client-side pre-validation of user-selected audio files (format, size, readability) prior to upload while relying on FastAPI server validation as authoritative. |
| AND-017 | P0 | Recording uploads MUST transfer securely over TLS through FastAPI-authorized upload flows into private Supabase Storage buckets, exposing upload progress and actionable retry/recovery states. |

## 8.4 Mobile usability and device compatibility

The application SHOULD minimize repeated data entry, provide clear connectivity feedback, support retry after transient failures, and avoid blocking an employee's workflow while a long-running upload or AI task is processing. Supported audio formats, Android OS versions, and OEM device classes MUST be explicitly validated against target pilot hardware and Gemini audio-input constraints prior to pilot release.

---

# 9. Recording Intake and Processing Lifecycle

## 9.1 Overview

CallSync MUST manage recordings as governed business data with an explicit lifecycle. A recording's upload state, processing state, AI state, review state, and retention state MUST be distinguishable.

## 9.2 Supported intake and storage

P0 MUST support authorized manual user-selected audio import from the Android application or another approved upload interface. Uploaded audio objects MUST be stored in **Supabase Storage using private buckets**, accessible only via backend-authorized, tenant-scoped, time-limited mechanisms issued by FastAPI. Additional telephony or device integrations are P1/P2 unless separately approved.

Supported audio formats, maximum file sizes, and duration limits MUST be validated against both client device realities and Gemini audio processing capabilities before pilot launch.

## 9.3 Recording lifecycle

A recording lifecycle SHOULD include states equivalent to:

1. Selected or created locally
2. Upload pending
3. Uploading
4. Uploaded
5. Validation pending
6. Validated
7. Queued for processing
8. Processing
9. AI processing completed
10. Awaiting review, where review is required
11. Reviewed or corrected
12. Failed, with a recoverable or terminal reason
13. Deletion pending
14. Deleted or retention-expired

The implementation MAY use different internal state names, but it MUST preserve equivalent observable lifecycle semantics.

## 9.4 Requirements

| ID | Priority | Requirement |
|---|---|---|
| REC-001 | P0 | Each recording MUST have a stable unique identifier. |
| REC-002 | P0 | Each recording MUST be associated with an organization and an authorized uploader or source. |
| REC-003 | P0 | The system MUST capture relevant metadata, including file type, size, duration when available, upload time, and source. |
| REC-004 | P0 | The system MUST validate file type, size, and basic integrity before processing. |
| REC-005 | P0 | The system MUST reject unsupported or unsafe files with an actionable reason. |
| REC-006 | P0 | Upload operations MUST support retry after transient network failures. |
| REC-007 | P0 | The system MUST prevent duplicate processing caused by repeated upload or job requests. |
| REC-008 | P0 | The system MUST maintain separate upload and processing states. |
| REC-009 | P0 | The system MUST preserve failure reason and relevant diagnostic metadata. |
| REC-010 | P0 | Authorized users MUST be able to see recording status and permitted processing results. |
| REC-011 | P0 | Recording access MUST be tenant-scoped and permission-checked. |
| REC-012 | P0 | The system MUST enforce configured retention and deletion policies. |
| REC-013 | P0 | Deletion MUST address the recording object and associated derived data according to the approved deletion policy. |
| REC-014 | P0 | The system MUST record audit events for sensitive recording access, review, export, and deletion actions. |
| REC-015 | P0 | The system MUST support resumable/chunked recording upload with per-chunk verification and recovery across transient network drops (aligned with PRD `REC-002`). |
| REC-016 | P1 | The system SHOULD provide recording health metrics such as upload success, processing completion, and failure rate. |
| REC-017 | P1 | The system SHOULD support configurable processing priorities and retention classes. |

## 9.5 Duplicate detection

The system SHOULD use a combination of stable client-generated upload identifiers and server-side metadata or content fingerprints. Duplicate detection MUST avoid incorrectly merging distinct recordings. The exact fingerprinting method is a TDD decision.

## 9.6 Recording consent and lawful use

The organization is responsible for ensuring that its recording practices comply with applicable law, customer commitments, and internal policies. CallSync MUST provide configuration and user-facing mechanisms needed to communicate recording status or consent requirements where applicable. Legal obligations vary by jurisdiction and use case; the product MUST undergo legal review before pilot deployment.

---

# 10. Core Universal CRM

## 10.1 Overview

The CRM MUST provide a common data and workflow foundation across industries. Industry-specific configuration MUST extend or tailor the shared model without fragmenting core identity, ownership, access, audit, and activity concepts.

## 10.2 Core entities

The P0 model MUST support the following concepts:

- **Lead:** a prospective customer or opportunity source requiring qualification.
- **Contact:** a person associated with a customer, organization, or business relationship.
- **Account/Customer:** an individual or organization represented as a customer or business entity.
- **Opportunity/Deal:** a potential commercial or outcome-oriented engagement tracked through a pipeline.
- **Activity:** a recorded interaction or business event, such as a call, meeting, email, note, or visit.
- **Task:** an assigned action with owner, due date, status, and optional relationship to CRM records.
- **Pipeline:** a configurable sequence of stages used to track a process.
- **User/Owner:** the employee or team responsible for a record or activity.

The exact naming shown in the UI MAY be configurable by industry, while the underlying canonical concepts remain stable.

## 10.3 CRM requirements

| ID | Priority | Requirement |
|---|---|---|
| CRM-001 | P0 | Authorized users MUST be able to create, view, update, and archive leads. |
| CRM-002 | P0 | Authorized users MUST be able to create, view, update, and archive contacts. |
| CRM-003 | P0 | Authorized users MUST be able to create, view, update, and archive accounts/customers. |
| CRM-004 | P0 | Authorized users MUST be able to create, view, update, and archive opportunities/deals. |
| CRM-005 | P0 | CRM records MUST support ownership and permitted team assignment. |
| CRM-006 | P0 | CRM records MUST support relevant relationships to other CRM entities. |
| CRM-007 | P0 | The system MUST maintain a chronological activity history for supported CRM records. |
| CRM-008 | P0 | Users MUST be able to create and manage tasks within their permission scope. |
| CRM-009 | P0 | Tasks MUST support owner, status, due date, and relevant record association. |
| CRM-010 | P0 | The system MUST support configurable pipelines and stages for the pilot use cases. |
| CRM-011 | P0 | The system MUST validate stage transitions according to configured rules. |
| CRM-012 | P0 | The system MUST record ownership and important lifecycle changes in the audit/history model. |
| CRM-013 | P0 | The system MUST provide search and filtering for core CRM records. |
| CRM-014 | P0 | The system MUST prevent duplicate creation where a configured duplicate rule identifies a likely match. |
| CRM-015 | P0 | Authorized users MUST be able to review likely duplicate records and execute lineage-preserving merges without silent overwrites (aligned with PRD `CRM-003`). |
| CRM-016 | P0 | The system MUST support configurable custom CRM fields with data types and server-side validation (aligned with PRD `CRM-002`). |
| CRM-017 | P1 | The system SHOULD support saved filters and views. |
| CRM-018 | P1 | The system SHOULD support bulk import and export with validation and permission checks. |
| CRM-019 | P1 | The system SHOULD provide configurable record layouts by industry or role. |
| CRM-020 | P2 | The system MAY support advanced relationship graphs and cross-entity automation. |

## 10.4 Data validation and lifecycle

The system MUST validate required fields and configured constraints at the server boundary. Archiving MUST be preferred over destructive deletion for business records where history or auditability must be retained. Deletion behavior MUST follow documented retention and legal requirements.

## 10.5 Industry configuration

The platform SHOULD support configuration of:
- Display terminology for canonical entities.
- Custom fields and validation rules.
- Pipelines and stage names.
- Required fields by stage.
- Activity types.
- Task types and templates.
- Dashboard metrics.
- Workflow triggers and actions.
- Industry-specific forms and record layouts.

Industry configuration MUST NOT bypass tenant isolation, authorization, validation, or audit requirements.

---

# 11. AI Call Intelligence and Governance

## 11.1 Overview and provider-independent AI architecture

AI call intelligence converts authorized recordings into useful, reviewable information. **Google Gemini** is the confirmed initial AI provider, and **Gemini audio capabilities** are the confirmed initial speech-to-text (STT) and audio-understanding approach. The system MAY provide transcription, summaries, structured extraction, conversation classification, evaluation, and recommendations.

AI output is probabilistic and MUST be presented as an assistive result rather than unquestionable fact.

Architectural boundaries for AI and speech processing:
- **Provider-independent abstraction layer:** All AI and speech-to-text calls MUST be isolated behind a provider-independent backend adapter/port interface so core call-intelligence workflows, CRM domain logic, and review models are not tightly coupled to Gemini-specific APIs and additional AI providers can be introduced later without rewriting core functionality.
- **Open model and capability validation:** Exact Gemini model identifiers, API endpoints, audio format support, language/dialect quality, duration/file limits, latency, and per-minute cost remain **open validation items** (`DEC-006`, `DEC-016`) and MUST NOT be assumed prior to benchmark validation on representative pilot audio.
- **Audio-processing lifecycle:** Transcription and AI extraction MUST run asynchronously after recording upload and validation, preserving distinct states for upload, transcription/AI processing, failure/retry, and human review.
- **Server-side credential isolation:** Provider API keys and invocation logic MUST remain strictly on trusted backend services (FastAPI and background workers), never exposed to web or Android clients.

## 11.2 AI capability requirements

| ID | Priority | Requirement |
|---|---|---|
| AI-001 | P0 | The system MUST be able to submit eligible recordings for configured AI processing. |
| AI-002 | P0 | The system MUST associate each AI result with the source recording and organization. |
| AI-003 | P0 | The system MUST preserve processing status and failure reason for each AI task. |
| AI-004 | P0 | The system SHOULD provide transcription for supported languages and audio conditions validated for the pilot. |
| AI-005 | P0 | The system MUST provide a concise call summary when processing succeeds. |
| AI-006 | P0 | The system SHOULD extract configured structured fields, such as customer intent, requirements, objections, commitments, and next steps, when supported by evidence. |
| AI-007 | P0 | The system MUST distinguish extracted facts, model inferences, and recommendations in the user experience or data representation. |
| AI-008 | P0 | AI-generated claims SHOULD link to timestamps, transcript segments, or other source evidence when technically available. |
| AI-009 | P0 | The system MUST communicate uncertainty or missing evidence rather than inventing details. |
| AI-010 | P0 | Authorized users MUST be able to review and correct supported AI outputs. |
| AI-011 | P0 | Corrections MUST be stored separately from the original model output, with reviewer and timestamp. |
| AI-012 | P0 | The system MUST record the AI model/provider configuration and prompt or processing version used for each result. |
| AI-013 | P0 | AI processing MUST respect tenant scope and recording permissions. |
| AI-014 | P0 | AI output MUST NOT autonomously execute consequential actions without an explicitly approved workflow and authorization. |
| AI-015 | P0 | AI output MUST NOT be the sole basis for hiring, firing, discipline, compensation, or other consequential employment decisions. |
| AI-016 | P0 | The system MUST provide a failure state when AI processing is unavailable or unsuccessful. |
| AI-017 | P1 | The system SHOULD support configurable evaluation rubrics and scorecards. |
| AI-018 | P1 | The system SHOULD support organization-specific and industry-specific evaluation criteria. |
| AI-019 | P1 | The system SHOULD support feedback capture to evaluate and improve output quality. |
| AI-020 | P1 | The system SHOULD support controlled prompt/model version experiments with measurable evaluation. |
| AI-021 | P0 | AI and speech-to-text orchestration MUST communicate through a provider-independent backend interface rather than coupling core CRM or call-intelligence business logic directly to Gemini-specific request/response schemas. |
| AI-022 | P0 | Transient AI provider failures, timeouts, and rate limits MUST use bounded idempotent retries without fabricating outputs or creating duplicate processing records; permanent failures MUST surface actionable states. |

## 11.3 Evidence and uncertainty

The user interface SHOULD make it possible to determine:
- Which recording and transcript produced the output.
- Which source segment supports a statement.
- Whether a statement is a direct extraction, inference, or recommendation.
- Whether a value is missing, uncertain, or contradicted.
- Whether a human reviewer changed the output.

AI MUST NOT fabricate customer commitments, dates, amounts, names, or next steps when the recording does not support them.

## 11.4 Human review

The system MUST provide a correction and review mechanism for outputs selected for human verification. Review status MUST be distinguishable from processing completion. A human correction MUST NOT silently overwrite the original AI output.

## 11.5 AI quality evaluation

Before pilot release, CallSync MUST define an evaluation dataset representative of pilot languages, accents, recording devices, noise conditions, and conversation types.

Evaluation SHOULD measure:
- Transcription quality.
- Entity and field extraction accuracy.
- Summary factuality.
- Unsupported-claim rate.
- Evidence-link correctness.
- Task and next-step extraction accuracy.
- Latency.
- Cost per processed minute or recording.
- Failure and retry rates.
- Human correction frequency.

Release thresholds MUST be documented before production pilot use. Thresholds are intentionally not fabricated in this SRS; they must be established using representative pilot data and product risk tolerance.

## 11.6 AI cost and usage controls

| ID | Priority | Requirement |
|---|---|---|
| AIC-001 | P0 | The system MUST record AI usage metrics sufficient to estimate cost by tenant and processing type. |
| AIC-002 | P0 | The system MUST support configurable limits or safeguards against uncontrolled repeated processing. |
| AIC-003 | P0 | Retries MUST be bounded and MUST not create duplicate billable processing without an explicit policy. |
| AIC-004 | P0 | The system MUST expose AI processing failures and usage anomalies to authorized operators. |
| AIC-005 | P1 | The system SHOULD support tenant-level usage budgets and alerts. |
| AIC-006 | P1 | The system SHOULD support configurable model and processing settings subject to validation and audit. |

---

# 12. Analytics, Coaching, and Reporting

## 12.1 Overview

CallSync SHOULD provide role-appropriate visibility into CRM activity, pipeline health, employee workload, call processing, and AI-derived operational indicators.

## 12.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| ANA-001 | P0 | The web application MUST provide a basic organization dashboard. |
| ANA-002 | P0 | Managers MUST be able to view permitted team-level CRM and task summaries. |
| ANA-003 | P0 | Users MUST only see metrics derived from records within their authorized scope. |
| ANA-004 | P0 | The system MUST distinguish missing data from zero values. |
| ANA-005 | P0 | Reports MUST identify relevant date ranges and filters. |
| ANA-006 | P0 | AI-derived metrics MUST disclose their source and limitations. |
| ANA-007 | P1 | The system SHOULD provide configurable call and conversation evaluation scorecards. |
| ANA-008 | P1 | The system SHOULD support team comparisons where access policy permits. |
| ANA-009 | P1 | The system SHOULD support export of authorized reports. |
| ANA-010 | P2 | The system MAY support advanced forecasting and predictive analytics after validation. |

## 12.3 Responsible use

AI-derived scores MUST NOT be represented as objective truth. Managers SHOULD be shown the evidence, sample size, context, and limitations behind an AI-generated score. The system MUST NOT encourage employment decisions based solely on automated scores.

---

# 13. Workflows, Background Processing, and Notifications

## 13.1 Background work

Long-running operations such as audio validation, Gemini speech-to-text transcription, AI inference, bulk imports, exports, email/notification delivery, and retention deletion MUST execute asynchronously outside HTTP request handlers.

**Background processing status (Confirmed):** **Redis + Celery** running on a dedicated **Render background worker service** (`DEC-007`, `DEC-008`, `ADR-007`) is the confirmed asynchronous job architecture. Task execution MUST guarantee tenant context propagation, idempotency keys, bounded retries with backoff, restart recovery, and dead-letter visibility.

## 13.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| JOB-001 | P0 | Long-running processing MUST not depend on a single client request remaining open. |
| JOB-002 | P0 | Background jobs MUST have stable identifiers and observable states. |
| JOB-003 | P0 | Jobs MUST carry validated tenant and actor context where applicable. |
| JOB-004 | P0 | Job execution MUST be idempotent for operations where duplicate execution could corrupt data or create duplicate side effects. |
| JOB-005 | P0 | Transient failures MUST use bounded retry policies. |
| JOB-006 | P0 | Permanent failures MUST become visible terminal states with diagnostic context. |
| JOB-007 | P0 | The system MUST prevent uncontrolled retry loops. |
| JOB-008 | P0 | Jobs MUST be recoverable after worker or process restart. |
| JOB-009 | P0 | External side effects SHOULD use an outbox or equivalent reliable delivery pattern where loss or duplication is material. |
| JOB-010 | P0 | The system MUST record relevant job lifecycle events. |
| JOB-011 | P1 | The system SHOULD support dead-letter handling or an equivalent failed-job review mechanism. |
| JOB-012 | P1 | The system SHOULD support configurable job priority and concurrency controls. |

## 13.3 Notifications and email delivery (Brevo)

**Brevo** is the confirmed initial transactional email provider for system emails (such as account invitations, password resets, and operational alerts). Push and in-app notification delivery providers remain **Open** (`DEC-009`).

Requirements:
- Email integration MUST be encapsulated behind a backend notification service/adapter so provider credentials remain server-side.
- Notifications MUST be sent only to authorized recipients within the validated tenant context.
- Notification and email content MUST avoid exposing sensitive audio, full transcripts, or unnecessary customer personal data.
- Delivery attempts, provider message IDs (where available), and failures MUST be observable and auditable.
- Repeated job execution MUST NOT cause uncontrolled duplicate emails or notifications.
- User preferences and organization policy SHOULD be respected.
- Critical security notifications MUST follow a defined delivery policy.

## 13.4 Workflow automation

P0 may include only essential workflow triggers. More advanced configurable workflow builders are P1 unless required by a validated pilot use case. Workflow actions MUST be permission-checked, auditable, and safe to retry.

## 13.5 Commercial billing and payments (Razorpay — planned commercial release)

**Razorpay** is confirmed for the **planned commercial release** (`DEC-018`). **Razorpay MUST NOT become an MVP/P0 runtime dependency** unless commercial billing is explicitly activated by the product owner.

When commercial billing is activated, the payment integration MUST satisfy:

| ID | Priority | Requirement |
|---|---|---|
| PAY-001 | P2 (Commercial) | All Razorpay API keys, webhook secrets, and billing state transitions MUST remain strictly server-side within FastAPI; client applications MUST NOT treat client callbacks as authoritative payment proof. |
| PAY-002 | P2 (Commercial) | Payment completion MUST be confirmed through server-side payment verification (order/payment/signature verification) against Razorpay before updating tenant subscription or entitlement state. |
| PAY-003 | P2 (Commercial) | Inbound Razorpay webhooks MUST validate cryptographic webhook signatures before parsing or acting on any payload. |
| PAY-004 | P2 (Commercial) | Payment and webhook processing MUST be idempotent using stable provider event/payment identifiers so duplicate webhook deliveries or retries do not create duplicate charges, credits, or state corruption. |
| PAY-005 | P2 (Commercial) | All payment, refund, failure, dispute, and subscription lifecycle events MUST be securely logged and audited with tenant attribution and without storing raw payment card data or secrets. |

---

# 14. Data Management and Integrity

## 14.1 Data principles and persistence baseline

**Supabase PostgreSQL** is the confirmed primary database and authoritative source of truth for structured application data. **SQLAlchemy** is the confirmed ORM/data-access layer, and **Alembic** is the confirmed database migration tool. Binary recordings and protected files reside in **Supabase Storage with private buckets**, linked by validated metadata records in PostgreSQL.

The system MUST preserve tenant ownership, referential integrity, audit history, and traceability between source recordings and derived AI data. Direct browser or Android connections to PostgreSQL for application business operations are prohibited.

## 14.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| DAT-001 | P0 | Primary records MUST use stable identifiers. |
| DAT-002 | P0 | Tenant-owned records MUST be associated with a tenant identifier. |
| DAT-003 | P0 | Relationships MUST enforce valid references and tenant consistency. |
| DAT-004 | P0 | The system MUST validate data at trusted server boundaries. |
| DAT-005 | P0 | Important lifecycle changes MUST preserve actor and timestamp information. |
| DAT-006 | P0 | The system MUST define a consistent time-zone and timestamp storage policy. |
| DAT-007 | P0 | The system MUST define archival, retention, and deletion behavior for each sensitive data class. |
| DAT-008 | P0 | The system MUST prevent unauthorized bulk extraction. |
| DAT-009 | P0 | Data imports MUST provide validation results and row-level error information where feasible. |
| DAT-010 | P0 | Data exports MUST be permission-checked and auditable. |
| DAT-011 | P1 | The system SHOULD support configurable data retention by organization or data category, subject to legal review. |
| DAT-012 | P1 | The system SHOULD support controlled data migration and import reconciliation. |
| DAT-013 | P0 | All persistent application schema changes MUST be authored, versioned, and deployed exclusively through reviewed Alembic migrations; untracked direct production schema edits are prohibited. |
| DAT-014 | P0 | SQLAlchemy data access MUST enforce explicit tenant-scoping guards and parameterized query execution across all tenant-owned models and repositories. |
| DAT-015 | P0 | Database connection management MUST configure bounded connection pooling, statement/connect timeouts, and encrypted transport (TLS) appropriate to FastAPI and worker concurrency on Supabase PostgreSQL. |
| DAT-016 | P0 | Database schemas MUST define appropriate primary keys, foreign-key constraints, tenant-composite indexes, and query-pattern indexes to maintain referential integrity and predictable query performance. |
| DAT-017 | P0 | Alembic migrations MUST be validated in non-production environments prior to release and preserve backward-safe rollout and documented rollback/recovery procedures without silent historical data loss. |
| DAT-018 | P0 | Critical PostgreSQL data and Supabase Storage recording objects MUST follow a coordinated backup and point-in-time/snapshot recovery schedule verified by periodic restore tests. |

## 14.3 Data categories

The detailed data classification and retention schedule MUST be finalized before production use. At minimum, the design MUST consider:
- Account and membership data.
- CRM customer and prospect data.
- Call recordings.
- Transcripts.
- AI summaries and extracted fields.
- Human corrections and review metadata.
- Authentication and security events.
- Audit records.
- Operational logs and diagnostic data.
- Integration credentials and secrets.

---

# 15. API and Integration Requirements

## 15.1 API principles

**Python + FastAPI** is the confirmed backend API framework serving both the Next.js web application and the Android employee application through a single consistent API contract. The backend API design MUST be consistent, versionable, authenticated, authorized, tenant-scoped, and documented. Exact API versioning conventions and schema-generation tooling (such as OpenAPI client generation) remain TDD/repository decisions.

## 15.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| API-001 | P0 | Protected APIs MUST require valid authentication. |
| API-002 | P0 | APIs MUST enforce authorization on the server. |
| API-003 | P0 | APIs MUST validate tenant context and resource ownership. |
| API-004 | P0 | APIs MUST validate request payloads and return structured validation errors. |
| API-005 | P0 | APIs MUST avoid exposing internal stack traces or secrets to clients. |
| API-006 | P0 | APIs MUST use consistent error semantics and correlation identifiers. |
| API-007 | P0 | APIs supporting list operations MUST define pagination and filtering behavior. |
| API-008 | P0 | APIs that may be retried by clients MUST define idempotency behavior where appropriate. |
| API-009 | P0 | Upload APIs MUST validate file metadata and authorization before accepting content. |
| API-010 | P0 | Integration credentials MUST be stored and accessed securely. |
| API-011 | P1 | APIs SHOULD support explicit versioning and deprecation policy. |
| API-012 | P1 | The system SHOULD provide integration health and failure visibility. |

## 15.3 Integration boundaries

Confirmed and planned external integration boundaries:
- **AI inference and speech-to-text:** Google Gemini and Gemini audio capabilities via a provider-independent backend adapter (model/API validation open).
- **Object/file storage:** Supabase Storage with private buckets accessed via FastAPI-controlled authorization.
- **Database:** Supabase PostgreSQL accessed server-side via SQLAlchemy and Alembic.
- **Transactional email:** Brevo as the confirmed initial email provider.
- **Commercial payments (post-MVP):** Razorpay for planned commercial release only (not an MVP/P0 dependency unless billing is activated).
- **Authentication:** Custom FastAPI authentication (Supabase Auth is explicitly excluded).
- **Open integration categories:** Push/in-app notification providers, optional pilot telephony connectors, and future CRM/business integrations (subject to Section 24 decisions and separate approval).

---

# 16. Security and Privacy

## 16.1 Security objectives

CallSync MUST protect confidentiality, integrity, and availability of tenant and platform data. Security controls MUST apply to web, Android, APIs, storage, background jobs, integrations, and operational tooling.

## 16.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| SEC-001 | P0 | All production traffic MUST use encrypted transport. |
| SEC-002 | P0 | Passwords, tokens, and secrets MUST NOT be stored in plaintext. |
| SEC-003 | P0 | Authentication credentials and refresh mechanisms MUST follow a documented secure lifecycle. |
| SEC-004 | P0 | Authorization MUST be enforced server-side for every protected operation. |
| SEC-005 | P0 | Secrets (including FastAPI signing keys, Supabase service-role credentials, database credentials, Gemini API keys, Brevo API keys, and Razorpay secrets) MUST NOT be committed to source control or exposed in web or Android client bundles. |
| SEC-006 | P0 | Sensitive data MUST be protected at rest using infrastructure controls in Supabase PostgreSQL and private Supabase Storage buckets. |
| SEC-007 | P0 | File access to recordings and protected files MUST enforce server-side authorization checks and use scoped, time-limited private-bucket access mechanisms rather than public URLs. |
| SEC-008 | P0 | The system MUST validate and constrain uploaded files. |
| SEC-009 | P0 | The system MUST protect against common web and API security risks. |
| SEC-010 | P0 | Administrative and security-sensitive actions MUST be audited. |
| SEC-011 | P0 | The system MUST provide a process for credential rotation and revocation. |
| SEC-012 | P0 | The system MUST support account and membership deactivation. |
| SEC-013 | P0 | The system MUST define incident response and security escalation procedures before production use. |
| SEC-014 | P0 | The system MUST define backup and recovery controls for critical data. |
| SEC-015 | P0 | The system MUST provide data deletion and retention mechanisms consistent with approved policy. |
| SEC-016 | P1 | The system SHOULD support stronger authentication controls for privileged users. |
| SEC-017 | P1 | The system SHOULD support periodic access reviews for privileged and support roles. |

## 16.3 Privacy requirements

- Data collection MUST be limited to legitimate product and operational purposes.
- Recording and transcript access MUST be restricted to authorized users.
- The organization MUST be able to understand applicable recording and consent obligations.
- Retention periods MUST be defined and enforced.
- Deletion workflows MUST consider recordings, transcripts, derived AI outputs, indexes, caches, and backups according to the approved policy.
- Sensitive content SHOULD be minimized in logs, notifications, and analytics.
- Data processing by external providers MUST be reviewed for contractual, privacy, and security implications.
- The product MUST provide clear disclosures about AI-generated content and its limitations.

## 16.4 Audit requirements

Audit records SHOULD include:
- Actor and organization.
- Action and target resource.
- Timestamp.
- Result or outcome.
- Relevant request/correlation identifier.
- Context necessary for security investigation.

Audit records MUST be protected against unauthorized modification and access. The exact immutability and retention implementation is a TDD/operations decision.

---

# 17. Non-Functional Requirements

## 17.1 Performance

| ID | Priority | Requirement |
|---|---|---|
| NFR-PERF-001 | P0 | Common interactive CRM actions SHOULD complete within an agreed response-time budget under the pilot's expected load. |
| NFR-PERF-002 | P0 | Long-running AI and media operations MUST be asynchronous and expose status. |
| NFR-PERF-003 | P0 | List and search endpoints MUST use bounded result sizes and pagination. |
| NFR-PERF-004 | P1 | Performance budgets MUST be measured using representative pilot data and traffic. |

Numerical latency targets MUST be agreed during technical design and pilot planning rather than invented without workload evidence.

## 17.2 Availability and reliability

| ID | Priority | Requirement |
|---|---|---|
| NFR-REL-001 | P0 | The system MUST fail gracefully when an external provider is unavailable. |
| NFR-REL-002 | P0 | Failed uploads and jobs MUST have a defined retry or recovery path. |
| NFR-REL-003 | P0 | A worker restart MUST NOT corrupt recording or CRM lifecycle state. |
| NFR-REL-004 | P0 | Critical data MUST be backed up according to an approved schedule and recovery objective. |
| NFR-REL-005 | P1 | Availability, recovery time, and recovery point objectives SHOULD be defined before production scale-up. |

## 17.3 Scalability

The architecture SHOULD support horizontal growth of stateless application workloads and independent scaling of media/AI processing where justified. Initial deployment MAY use a modular monolith with clearly separated modules and asynchronous workers. This is a recommendation for TDD evaluation, not a binding architecture decision.

## 17.4 Maintainability

- Modules MUST have clear responsibilities and interfaces.
- Business rules MUST not be duplicated across clients.
- Configuration MUST be separated from source code.
- Database changes MUST be versioned and deployable.
- Critical workflows MUST have automated tests.
- API and domain behavior MUST be documented.

## 17.5 Usability and accessibility

- Core employee workflows SHOULD minimize unnecessary steps.
- Error messages MUST explain what failed and what the user can do next.
- Status labels MUST be understandable and consistent.
- Important actions MUST not rely only on color.
- Web experiences SHOULD support keyboard navigation and accessible semantics.
- Mobile experiences SHOULD account for small screens and intermittent connectivity.

## 17.6 Compatibility

Supported Android versions, device classes, browsers, and minimum hardware requirements MUST be documented before pilot release. Compatibility MUST be tested against the actual pilot device CallSync.

---

# 18. Error Handling and Recovery

## 18.1 General behavior

The system MUST distinguish validation errors, authorization failures, missing resources, rate limits, transient infrastructure failures, provider failures, and permanent processing failures.

## 18.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| ERR-001 | P0 | User-facing errors MUST be actionable and MUST NOT reveal secrets or internal stack traces. |
| ERR-002 | P0 | Each failed asynchronous operation MUST expose a meaningful state and safe retry behavior. |
| ERR-003 | P0 | The system MUST use bounded retry policies with backoff for transient failures. |
| ERR-004 | P0 | Non-retryable failures MUST not be retried indefinitely. |
| ERR-005 | P0 | Repeated requests MUST not create duplicate business side effects. |
| ERR-006 | P0 | The system MUST preserve enough diagnostic context for authorized troubleshooting. |
| ERR-007 | P0 | The system MUST correlate client-visible errors with server-side logs where feasible. |
| ERR-008 | P1 | Authorized operators SHOULD be able to reprocess eligible failed jobs safely. |

## 18.3 Recovery

Recovery procedures MUST define how to handle:
- Interrupted uploads.
- Stuck processing jobs.
- AI provider outages.
- Notification delivery failures.
- Worker restarts.
- Partial imports.
- Failed data migrations.
- Storage access failures.
- Accidental deletion or corruption.

Recovery operations MUST preserve tenant context and auditability.

---

# 19. Observability, Audit, and Operations

## 19.1 Observability requirements

| ID | Priority | Requirement |
|---|---|---|
| OPS-001 | P0 | The system MUST produce structured application logs. |
| OPS-002 | P0 | Logs MUST include correlation identifiers for relevant requests and jobs. |
| OPS-003 | P0 | Logs MUST avoid unnecessary sensitive customer content and secrets. |
| OPS-004 | P0 | The system MUST monitor application errors and critical background job failures. |
| OPS-005 | P0 | The system MUST expose recording upload and processing health. |
| OPS-006 | P0 | The system MUST track AI usage and processing failures. |
| OPS-007 | P0 | The system MUST provide an operational method to identify stuck or repeatedly failing jobs. |
| OPS-008 | P0 | Security-relevant events MUST be auditable. |
| OPS-009 | P1 | The system SHOULD provide tenant-aware operational dashboards without exposing cross-tenant customer data. |
| OPS-010 | P1 | The system SHOULD support alert thresholds for critical failure rates and usage anomalies. |

## 19.2 Operational readiness

Before pilot launch, the team MUST document:
- Deployment and rollback procedure.
- Environment and secret management.
- Database migration procedure.
- Backup and restore procedure.
- Incident response contacts and escalation.
- Provider outage handling.
- Data deletion and retention operations.
- Tenant suspension and reactivation.
- Support access controls.
- AI usage and cost monitoring.
- Recording processing recovery.

---

# 20. Technology Stack, System Architecture, and Deployment

## 20.1 Confirmed and open technology stack

| Layer | Selected Technology | Purpose | Decision Status | Relevant Constraints | Open Validation Requirements |
|---|---|---|---|---|---|
| Web frontend | Next.js + TypeScript | Management, admin, and supervisor web application | **Confirmed** | Client communicates only via FastAPI APIs; no direct DB access or browser secrets | Route-level rendering strategy and API client generation in TDD |
| Styling | Tailwind CSS | Utility-first styling system for web UI | **Confirmed** | Consistent responsive layout and design tokens | Design-system token specification in TDD |
| Component foundation | shadcn/ui | Accessible UI component primitives for web | **Confirmed** | Preserve keyboard navigation, contrast, and semantic controls | Component accessibility audit before pilot |
| Typography | Geist | Primary typography for web application | **Confirmed** | Maintain readability and fallback font handling | Asset loading and performance budget check |
| Animation | GSAP, Lenis, Framer Motion (Motion) | Public landing experience and subtle dashboard motion | **Confirmed** | Respect reduced-motion preferences; keep dashboard motion performance-conscious | Motion performance budget on supported browsers |
| Charts | Recharts | Scoped CRM and operational analytics visualizations | **Confirmed** | Must visually distinguish zero, unavailable, incomplete, stale, and estimated data | Chart accessibility and large-dataset rendering check |
| Backend API | Python + FastAPI | Shared REST API, business logic, RBAC, and tenant enforcement for web and Android | **Confirmed** | Modular monolith architecture initially; no microservices/Kubernetes without justification | API versioning, schema conventions, and package versions in TDD |
| Authentication | Custom FastAPI authentication | Credential verification, access/refresh tokens, and revocation | **Confirmed** | Do NOT replace with Supabase Auth; server-side membership validation on every request | Password hashing parameters, token format, and revocation store design (`DEC-004`) |
| Primary database | Supabase PostgreSQL | Authoritative relational store for CRM, users, orgs, recordings metadata, AI outputs, audit | **Confirmed** | Single source of truth; strict tenant isolation; no direct browser/Android DB access | Connection pooling, RLS/query-guard policy, and backup/RPO/RTO targets (`DEC-003`) |
| ORM | SQLAlchemy | Typed relational data access and query construction | **Confirmed** | Centralized tenant-scoping guards; parameterized queries only | Async vs sync session pattern and query-guard enforcement in TDD |
| Database migrations | Alembic | Versioned, reviewable relational schema migrations | **Confirmed** | No untracked production schema edits; backward-safe rollouts | Migration ownership location and rollback validation rules in TDD |
| File/audio storage | Supabase Storage (private buckets) | Storage for call recordings and protected files | **Confirmed** | Private buckets only; scoped, time-limited FastAPI-authorized access | Upload size/chunking limits, lifecycle deletion jobs, and signed URL TTL (`DEC-005`) |
| AI provider | Google Gemini | Call intelligence: summaries, structured extraction, insights | **Confirmed** | Must integrate via a provider-independent backend adapter; no Gemini keys in clients | Exact Gemini model/API selection, latency, cost, and quality thresholds (`DEC-006`, `DEC-016`) |
| Speech-to-text | Gemini audio capabilities | Transcription and audio understanding of eligible recordings | **Confirmed approach** | Asynchronous execution; claims linked to evidence; explicit uncertainty/insufficient evidence | Supported audio formats, languages/accents, duration limits, and WER/factuality evaluation |
| Frontend hosting | Vercel | Hosting and edge delivery for Next.js web app | **Confirmed** | Environment-scoped configs; no server secrets in public build env | Staging/production environment promotion and preview controls (`DEC-008`) |
| Backend hosting | Render | Hosting for FastAPI backend services | **Confirmed** | Environment-isolated secrets; health checks and correlation logging | Scaling/instance sizing and worker topology coordination (`DEC-008`) |
| Email | Brevo | Transactional system emails (invites, password resets, alerts) | **Confirmed initial provider** | Server-side API integration; minimize sensitive customer/audio data in emails | Template management, bounce/failure webhook handling, and rate limits (`DEC-009`) |
| Payments | Razorpay | Planned commercial subscription and billing integration | **Confirmed for planned commercial release** | **NOT an MVP/P0 dependency** unless commercial billing is activated | Pricing model, webhook verification flow, and activation milestone (`DEC-018`) |
| Android recording import | Manual user-selected import | P0 baseline for acquiring authorized call audio from employee devices | **Confirmed baseline** | Explicit user selection and consent disclosure; no universal SIM recording or OS bypass | Supported file formats, max file size/duration, and duplicate fingerprinting |
| Android framework | Native Android (`Kotlin + Jetpack Compose`) | Employee-facing Android CRM, WorkManager uploads, and recording import app | **Confirmed** | Must share FastAPI backend and Supabase PostgreSQL; must not use Flutter (`ADR-001`) | Pilot Android OS/OEM compatibility matrix testing (`DEC-022`) |
| Background processing | `Redis + Celery` on Render worker service | Asynchronous transcription, AI analysis, CSV imports, emails, retention | **Confirmed** | Must be idempotent, tenant-scoped, recoverable, and isolated from HTTP API workers (`ADR-007`) | Queue concurrency/backoff tuning in staging load tests |
| Realtime status (P0) | Polling + Server-Sent Events (SSE) | Live upload/transcription status updates for web and Android | **Confirmed (P0)** | Tenant-scoped Redis Pub/Sub SSE channels (`org:{organization_id}:events`); REST polling fallback (`ADR-010`) | Evaluate WebSocket need only if post-P0 UX demands it |
| Search (P0) | Supabase PostgreSQL FTS (`tsvector`) + `pg_trgm` | Tenant-scoped search across CRM entities and transcripts | **Confirmed (P0)** | All search queries MUST filter by `organization_id` at SQLAlchemy/DB layer (`ADR-011`) | Benchmark query latency at pilot data scale |

## 20.2 System architecture

CallSync MUST use a **modular monolith backend with asynchronous background workers** serving two separate client applications over a shared API and shared PostgreSQL database. Microservices and Kubernetes MUST NOT be introduced unless justified by proven operational or scaling evidence in a future ADR.

```text
+-----------------------------------+      +------------------------------------+
|  Web App (Next.js + TypeScript)   |      |  Employee App (Native Android)     |
|  Tailwind, shadcn/ui, Geist,      |      |  Kotlin + Jetpack Compose          |
|  GSAP/Lenis/Motion, Recharts      |      |  WorkManager + Manual Audio Import |
|  Hosted on Vercel                 |      |                                    |
+-----------------+-----------------+      +------------------+-----------------+
                  |  HTTPS / TLS (REST APIs + SSE)            |
                  +---------------------+---------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|  FastAPI Backend (Python + FastAPI, Hosted on Render)                         |
|  - Custom FastAPI Auth (Argon2id + short-lived JWT + DB refresh tokens)       |
|  - RBAC & Tenant Context Middleware                                           |
|  - Modular Domain Services (CRM, Org, Recording, AI Orchestration, Audit...)  |
|  - SQLAlchemy ORM + Centralized Alembic Migrations (backend/migrations/)      |
+------+------------------------+------------------------+----------------------+
       |                        |                        |
       v                        v                        v
+--------------+     +--------------------+     +-------------------------------+
|  Supabase    |     |  Supabase Storage  |     |  Redis + Celery Workers       |
|  PostgreSQL  |     |  (Private Buckets) |     |  (Render Worker Service)      |
|  Source of   |     |  Recordings &      |     |  Idempotent, tenant-scoped    |
|  Truth + FTS |     |  Protected Files   |     |  queues & bounded retries     |
+--------------+     +--------------------+     +---------------+---------------+
                                                                |
                     +------------------------------------------+
                     |                                          |
                     v                                          v
   +-----------------------------------+      +---------------------------------+
   |  Provider-Independent AI Adapter  |      |  External Integrations          |
   |  (AIProviderPort -> google-genai) |      |  - Brevo (Initial Email)        |
   |  -> Google Gemini & Gemini Audio  |      |  - Razorpay (Commercial only,   |
   |     (Model validation Open)       |      |    non-MVP unless activated)    |
   +-----------------------------------+      +---------------------------------+
```

Key architectural invariants:
- **Single source of truth:** Supabase PostgreSQL accessed exclusively from trusted backend services (FastAPI and background workers) via SQLAlchemy; clients never connect directly to PostgreSQL.
- **Provider-independent AI boundary:** Core call-intelligence orchestration interacts with a provider-independent adapter port; Google Gemini (and Gemini audio STT) is plugged in as the initial implementation so future providers can be added without rewriting core CRM or AI-review logic.
- **Private media boundary:** Recordings are uploaded via FastAPI-authorized flows into private Supabase Storage buckets; media access always passes backend tenant and role authorization checks.
- **Modular boundaries:** Core logical modules include `Identity & Access`, `Organization & Membership`, `CRM`, `Tasks & Activities`, `Recording Ingestion & Storage`, `AI Orchestration & Review`, `Analytics & Reporting`, `Notifications & Workflow`, `Audit & Operations`, and `Platform Administration`.

## 20.3 Deployment and infrastructure

- **Frontend hosting:** Next.js web application deployed on **Vercel** with environment-separated builds (development, staging, production) and zero privileged backend secrets in browser-exposed environment variables.
- **Backend hosting:** Python + FastAPI API deployed on **Render** with TLS termination, health endpoints, structured logging, and correlation IDs.
- **Database and storage:** Managed **Supabase PostgreSQL** and **Supabase Storage (private buckets)** with network/credential access restricted to backend services.
- **Background workers:** Asynchronous worker execution uses **Redis + Celery** on a dedicated **Render background worker service** (`DEC-007`, `DEC-008`) with domain-separated queues so long-running audio/AI jobs do not block HTTP request capacity.
- **Configuration & secrets:** All secrets (FastAPI signing keys, PostgreSQL/Supabase service-role credentials, Gemini API keys, Brevo API keys, and future Razorpay keys) MUST be managed via environment-specific secret stores outside source control and rotated per security policy.
- **Observability & recovery:** Deployment topology MUST support centralized structured logging, worker backlog/failure monitoring, alerting on provider/storage errors, and tested PostgreSQL + Storage backup/restore procedures.

## 20.4 Architecture constraints

- Tenant context MUST propagate through every layer (HTTP middleware, FastAPI dependencies, SQLAlchemy queries, Supabase Storage keys, Brevo/Razorpay/Gemini adapters, and background jobs).
- Business authorization and custom FastAPI authentication MUST be enforced outside the client.
- AI and media processing MUST be asynchronous.
- External provider failures (Gemini, Brevo, Razorpay when active, or storage outages) MUST NOT corrupt core CRM data.
- Sensitive credentials MUST remain server-side.
- Domain modules MUST have explicit ownership of their data and behavior.

---

# 21. Testing and Verification

## 21.1 Test strategy

The project MUST use a layered test strategy aligned with the confirmed technology stack:
- **FastAPI backend:** Unit and API integration tests covering business rules, request/response schemas, custom authentication, RBAC, and error handling.
- **Next.js frontend:** TypeScript checks, component/UI tests (including `shadcn/ui`, `Recharts`, and reduced-motion/accessibility behavior), permission-gating checks, and end-to-end tests.
- **Database migrations:** Automated Alembic upgrade/downgrade verification, schema constraint checks, and query-isolation tests against Supabase PostgreSQL / PostgreSQL test instances.
- **Authentication and authorization:** Password hashing, token issuance/refresh/revocation, inactive membership denial, and role/scope enforcement tests.
- **Tenant isolation:** Negative cross-tenant tests across FastAPI endpoints, SQLAlchemy queries, Supabase Storage private-bucket URLs, background jobs, search, analytics, and notifications.
- **Gemini AI and speech-to-text:** Provider-independent adapter contract tests, Gemini audio transcription quality/format/language evaluation on representative datasets, unsupported-claim/insufficient-evidence checks, and provider failure/timeout/rate-limit handling.
- **Android & recording lifecycle:** Manual user-selected recording import, client/server audio validation, upload interruption/retry/duplicate prevention, and compatibility testing across target Android OS versions and devices.
- **Email & payments:** Brevo email adapter/delivery-failure/non-leakage tests; Razorpay payment verification, webhook signature validation, and idempotency tests when commercial billing is activated.
- **Deployment and recovery:** Vercel/Render environment configuration checks, worker restart recovery, backup restoration drills, and security/regression gates.

## 21.2 Minimum test requirements

| ID | Priority | Requirement |
|---|---|---|
| TST-001 | P0 | Every P0 functional requirement MUST have a verification method. |
| TST-002 | P0 | Critical business rules MUST have automated unit or integration tests in FastAPI and client layers. |
| TST-003 | P0 | Tenant isolation MUST be tested across FastAPI APIs, SQLAlchemy data access, private Supabase Storage buckets, background jobs, search, and analytics. |
| TST-004 | P0 | Role, permission, and custom FastAPI authentication boundaries (including token revocation) MUST be tested for each major resource category. |
| TST-005 | P0 | Manual recording import, audio validation, upload retry/failure recovery, and duplicate handling MUST be tested. |
| TST-006 | P0 | Background job retry, idempotency, and worker-restart recovery MUST be tested. |
| TST-007 | P0 | Gemini audio transcription and AI output MUST be evaluated for factuality, evidence linking, insufficient-evidence behavior, and provider failure handling via the provider-independent adapter. |
| TST-008 | P0 | AI review and correction MUST preserve original output and reviewer history. |
| TST-009 | P0 | Data retention and deletion workflows (PostgreSQL records and private Supabase Storage objects) MUST be tested. |
| TST-010 | P0 | Critical security controls and Alembic database migrations MUST be tested before pilot deployment. |
| TST-011 | P1 | Supported Android device/OS and web browser combinations SHOULD be covered by a documented compatibility matrix. |
| TST-012 | P1 | Load and performance tests SHOULD represent expected pilot usage. |
| TST-013 | P0 | Next.js frontend build, TypeScript validation, and critical management user journeys MUST have automated verification. |
| TST-014 | P0 | Brevo email integration MUST be tested for authorization scoping, idempotency, failure visibility, and sensitive-data minimization. |
| TST-015 | P2 (Commercial) | When commercial billing is activated, Razorpay payment verification, webhook signature validation, and idempotent event handling MUST pass automated tests prior to live billing enablement. |
| TST-016 | P0 | Deployment configuration, environment secret isolation, and backup/restore recovery procedures MUST be verified prior to pilot release. |

## 21.3 Acceptance criteria

A feature is not complete solely because its happy path works. Acceptance MUST include:
- Authorization and negative-path behavior.
- Validation and error states.
- Tenant isolation.
- Audit behavior where applicable.
- Retry and duplicate behavior for asynchronous operations.
- Relevant accessibility and usability checks.
- Observability sufficient to troubleshoot production failures.

---

# 22. Pilot Readiness and Release Gates

The initial pilot MUST NOT be considered ready until all P0 gates below are satisfied.

## 22.1 Product gates

- [ ] Pilot industry/use cases are explicitly defined.
- [ ] Pilot organizations and user roles are identified.
- [ ] Core CRM workflows are validated with representative users.
- [ ] Android device and OS compatibility is documented.
- [ ] Recording intake limitations are clearly communicated.
- [ ] AI outputs are reviewed against representative pilot data.
- [ ] Human correction workflow is usable.
- [ ] Known limitations are documented for pilot users.

## 22.2 Security and privacy gates

- [ ] Tenant isolation tests pass.
- [ ] Role and permission tests pass.
- [ ] Secrets are not exposed in source control or client bundles.
- [ ] Transport and storage protections are configured.
- [ ] Recording access is permission-checked.
- [ ] Retention and deletion policies are approved.
- [ ] Recording consent and privacy responsibilities are reviewed.
- [ ] Support access is restricted and audited.
- [ ] Incident response and escalation are documented.

## 22.3 Reliability and operations gates

- [ ] Upload retry and recovery are tested.
- [ ] Job idempotency and bounded retries are tested.
- [ ] Provider outage behavior is tested.
- [ ] Failed jobs are visible and recoverable where appropriate.
- [ ] Backups and restore procedure are tested.
- [ ] Logs, metrics, and alerts cover critical workflows.
- [ ] Deployment and rollback procedures are documented.
- [ ] AI usage and cost controls are active.

## 22.4 Quality gates

- [ ] P0 requirements have acceptance tests.
- [ ] Critical defects are resolved or formally accepted.
- [ ] AI quality thresholds are defined and met on representative data.
- [ ] Performance targets are defined and validated at pilot scale.
- [ ] Android and web regression tests pass.
- [ ] Data migration and import behavior are verified.

---

# 23. Risks and Controls

| Risk | Impact | Control |
|---|---|---|
| Android call recording restrictions | Inconsistent or unavailable automatic recording | Make manual import the P0 baseline; validate device-specific integrations; disclose limitations |
| Cross-tenant data exposure | Severe privacy and security incident | Centralized tenant scoping, negative tests, storage/job/search isolation |
| AI hallucination or incorrect extraction | Incorrect CRM actions or decisions | Evidence links, uncertainty, human review, correction history, quality evaluation |
| AI cost escalation | Unpredictable operating cost | Usage metering, limits, bounded retries, duplicate prevention, alerts |
| Provider outage | Delayed transcription or processing | Asynchronous jobs, retry policy, visible failure states, provider abstraction where appropriate |
| Over-generalized CRM model | Poor fit for pilot industries | Validate representative workflows; shared core plus configurable industry layer |
| Premature microservices | Operational complexity and slower delivery | Evaluate modular monolith first; extract services only with evidence |
| Recording privacy non-compliance | Legal and reputational risk | Legal review, consent responsibilities, retention/deletion controls, access audit |
| Weak AI evaluation | Poor customer trust and unreliable recommendations | Representative evaluation set, measurable thresholds, human feedback |
| Unclear organization hierarchy | Incorrect access and reporting | Explicit hierarchy model, scoped permissions, test cases |
| Background job duplication | Duplicate AI charges or notifications | Idempotency keys, outbox/equivalent patterns, bounded retries |
| Inadequate observability | Slow incident diagnosis | Structured logs, correlation IDs, metrics, alerts, operational dashboards |

---

# 24. Technology and Architecture Decision Register

The register below tracks every confirmed and open technology or architectural decision. **Open decisions MUST NOT be treated as finalized commitments until validated and explicitly approved.**

| Decision ID | Technology / Architectural Concern | Current Decision | Status | Reason / Boundary | Remaining Validation or Approval Required |
|---|---|---|---|---|---|
| DEC-001 | Android application framework | Native Android (`Kotlin + Jetpack Compose`) | **Confirmed** | Shares FastAPI backend, WorkManager uploads, and SAF manual import; Flutter excluded (`ADR-001`) | Validate pilot Android OS versions and OEM device fleet compatibility matrix |
| DEC-002 | Backend framework and runtime | Python + FastAPI | **Confirmed** | Single trusted API boundary for web and Android; modular monolith first (`ADR-002`) | Finalize OpenAPI client codegen strategy for web and Android |
| DEC-003 | Primary database, ORM, and migrations | Supabase PostgreSQL + SQLAlchemy + Alembic (`backend/migrations/`) | **Confirmed** | Relational source of truth with strict tenant scoping and centralized Alembic migrations (`ADR-003`) | Validate connection pooling limits and restore drill RTO/RPO in staging |
| DEC-004 | Authentication and session lifecycle | Custom FastAPI auth (`Argon2id` + short-lived JWT + DB-backed revocable refresh tokens) | **Confirmed** | Full backend control of multi-tenant auth and immediate revocation; Supabase Auth excluded (`ADR-004`) | Ratify exact TTLs and Argon2id memory/time tuning on Render instance size |
| DEC-005 | File and audio object storage | Supabase Storage with private buckets | **Confirmed** | Keeps sensitive call audio private behind FastAPI authorization and scoped access (`ADR-005`) | Finalize chunk size, max file limits, and signed URL TTL |
| DEC-006 | AI provider, STT approach, and adapter boundary | Google Gemini (`google-genai` SDK) + Gemini audio via `AIProviderPort` | **Confirmed** (SDK/Adapter/Provider) / **Open** (Model benchmark) | Candidate models (`gemini-3.5-transcribe`, `gemini-3.7-flash`, `gemini-3.5-flash-lite`); legacy SDK/models excluded (`ADR-006`) | Validate exact model IDs, audio formats, languages, cost, and quality thresholds (`DEC-016`) |
| DEC-007 | Background processing and worker runtime | Redis + Celery | **Confirmed** | Idempotent, tenant-scoped async tasks with bounded retries and restart recovery (`ADR-007`) | Tune queue concurrency, retry backoff, and dead-letter monitoring |
| DEC-008 | Hosting and deployment topology | Vercel (web) + Render (FastAPI API & Celery worker) + Supabase (DB/Storage) | **Confirmed** | Clear managed hosting without premature Kubernetes/microservices complexity (`ADR-008`) | Finalize staging/production promotion and DR runbooks |
| DEC-009 | Email and notification providers | Brevo (initial transactional email); push/in-app providers unassigned | **Confirmed** (Email) / **Open** (Push/In-app) | Server-side Brevo integration for transactional emails; no sensitive audio/transcript leakage (`ADR-009`) | Validate Brevo templates/webhooks; select push/in-app notification providers |
| DEC-010 | Real-time update mechanism | Polling + Server-Sent Events (SSE) for P0 | **Confirmed (P0)** | Tenant-scoped Redis Pub/Sub SSE streams + REST polling fallback (`ADR-010`) | Re-evaluate WebSockets only if post-P0 interactive features require them |
| DEC-011 | Search strategy | Supabase PostgreSQL FTS (`tsvector`) + `pg_trgm` for P0 | **Confirmed (P0)** | Tenant-scoped SQLAlchemy queries with zero external index sync risk (`ADR-011`) | Benchmark search query latency at expected pilot dataset size |
| DEC-012 | Observability stack | Structured logging, metrics, tracing, alerting | **Open** | Needed for correlation IDs, Gemini cost/failure tracking, and queue health | Select logging/metrics/APM tools compatible with Vercel, Render, and workers |
| DEC-013 | Data retention schedule | Configurable retention and deletion lifecycle | **Open** | Legal, privacy, and storage-cost control across audio, transcripts, AI outputs, and backups | Legal/privacy review and owner approval of default retention & backup expiry windows |
| DEC-014 | Recording consent and disclosure model | Organization-configured notices and explicit authorization | **Open** | Lawful manual import and customer trust across Indian/target jurisdictions | Legal/product policy review prior to pilot launch |
| DEC-015 | Pilot industries and workflows | Discovery validation across candidate segments | **Open** | Prevents over-generalized universal CRM claims before field evidence | Complete discovery interviews and select primary + comparison pilot segments |
| DEC-016 | AI quality thresholds | Representative evaluation rubric and release gates | **Open** | Prevents hallucinated facts or unreliable transcripts in pilot | Build pilot audio evaluation dataset and ratify WER/factuality/evidence thresholds |
| DEC-017 | Performance and availability targets | Measurable pilot SLO/SLA targets | **Open** | Proposed targets in PRD §8 are recommendations, not ratified commitments | Ratify p95 latency, availability, and RTO/RPO targets against pilot workload in TDD |
| DEC-018 | Commercial billing and payments | Razorpay for planned commercial release | **Confirmed** (for planned commercial release) | Deferred from MVP/P0; MUST NOT be an MVP dependency unless billing is activated | Define commercial pricing/metering model and webhook activation checklist prior to launch |
| DEC-019 | Custom fields and industry configuration depth | Shared core CRM + configurable labels/fields/pipelines | **Open** | Balances multi-industry adaptability against small-team onboarding simplicity | Define P0 vs P1 field-schema constraints and migration behavior in TDD |
| DEC-020 | Data migration and import scope | CSV/structured onboarding import with row validation | **Open** | Needed for pilot customer onboarding without silent data corruption | Specify supported import schemas, duplicate detection rules, and rollback behavior |
| DEC-021 | Web frontend framework and UI stack | Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (Motion), Recharts | **Confirmed** | Standardized accessible, responsive management dashboard and landing stack | Verify installed Next.js version docs, bundle performance, and reduced-motion compliance |
| DEC-022 | Android recording acquisition baseline | Manual user-selected recording import | **Confirmed** | Reliable P0 path without promising universal SIM recording or OS bypasses | Finalize supported audio formats, max file sizes, and OEM compatibility test matrix |

---

# 25. Change Control and Traceability

## 25.1 Change control

Changes to this SRS MUST be reviewed for impact on:
- Product scope and release priority.
- User roles and authorization.
- Tenant isolation.
- Data model and migration.
- API contracts.
- Mobile and web behavior.
- AI quality and cost.
- Security and privacy.
- Testing and acceptance criteria.
- Operational readiness.

Material changes MUST be recorded in the revision history and linked to the relevant requirement identifiers.

## 25.2 Traceability

Each requirement identifier MUST be traceable to:
1. A product objective or source requirement.
2. A design element or technical decision.
3. An implementation task or module.
4. One or more verification tests.
5. Release status.

The implementation team SHOULD maintain a requirements traceability CallSync (RTM) in the project repository or delivery system.

## 25.3 Requirement status

Suggested implementation statuses:
- Proposed
- Approved
- Designed
- In Development
- Implemented
- Verified
- Deferred
- Rejected

A requirement MUST NOT be marked Verified solely because code has been merged. Verification evidence is required.

---

# 26. Source Synthesis and Consolidation Notes

This version consolidates the CallSync product baseline with useful engineering practices identified during review of the related SRS documents.

| Source | Contributions incorporated into this baseline |
|---|---|
| CallSync SRS | Authoritative product direction, universal CRM foundation, tenant model, product scope, and CallSync-specific requirements |
| CallSync Technical SRS | Android employee workflows, recording lifecycle, authentication and organization management, security requirements, and acceptance-test discipline |
| SalesLoop SRS | AI evaluation, quality measurement, cost governance, failure recovery, idempotency, and engineering guardrails |
| DialNest Technical SRS | Modular architecture considerations, tenant context propagation, durable background processing, recording lifecycle, recovery, and real-time update considerations |

## 26.1 Consolidation rules

- CallSync remains the authoritative product baseline.
- Useful requirements from related documents are adapted to CallSync rather than copied without context.
- Conflicting technology choices are not silently adopted.
- The confirmed technology baseline in Section 20.1 (Next.js + TypeScript web stack, Kotlin + Jetpack Compose Android, Python + FastAPI, custom FastAPI auth with Argon2id/JWT/DB refresh tokens, SQLAlchemy + centralized Alembic in `backend/migrations/`, Supabase PostgreSQL + FTS/trigram search, private Supabase Storage buckets, Redis + Celery on Render worker, Polling/SSE, Google Gemini `google-genai` via `AIProviderPort`, Brevo initial email, Razorpay for planned commercial release, and Vercel/Render hosting) supersedes earlier open placeholders for those items.
- Remaining open items in Section 24—Gemini model/benchmark thresholds (`DEC-006`/`DEC-016`), push/in-app notification providers (`DEC-009`), observability tooling (`DEC-012`), retention/consent/pilot/NFR/migration specifics (`DEC-013`–`DEC-017`, `DEC-019`–`DEC-020`)—remain open until validated and approved.
- Android automatic call recording is not treated as universally available.
- AI output is treated as assistive and reviewable, and core logic remains decoupled from Gemini-specific APIs via `AIProviderPort`.
- Tenant isolation applies across the complete system, not only the API or UI.
- A modular monolith with separate asynchronous Celery workers is the baseline architecture (without microservices or Kubernetes unless justified).

## 26.2 Baseline recommendation

Treat this SRS (`v1.3`) together with [CallSync_TDD_v0.1.md](architecture/CallSync_TDD_v0.1.md) and `docs/adr/` as the authoritative baseline for P0 implementation. Remaining pre-pilot items (`DEC-006`/`DEC-016` Gemini audio validation, `DEC-009` push/in-app, `DEC-012`–`DEC-017`, `DEC-019`–`DEC-020`) MUST be resolved before pilot entry gates (Section 22).

Do not allow implementation choices from related SRS documents to become CallSync decisions without explicit product and architecture approval.

---

# Appendix A — Minimum P0 Domain Coverage

| Domain | P0 outcome |
|---|---|
| Identity | Secure authentication and membership lifecycle |
| Organization | Tenant setup, roles, teams, and hierarchy |
| Authorization | Server-side role and scope enforcement |
| CRM | Leads, contacts, accounts/customers, opportunities, activities, tasks |
| Android | Employee workflows and authorized recording import |
| Recording | Upload, validation, lifecycle, retry, duplicate protection |
| AI | Transcription/summary/extraction for validated pilot cases, review, correction |
| Analytics | Basic dashboards and scoped summaries |
| Background jobs | Durable status, bounded retries, idempotency, recovery |
| Security | Tenant isolation, protected secrets, audit, retention/deletion |
| Operations | Logs, metrics, failure visibility, backup and recovery |
| Testing | Functional, authorization, tenant isolation, AI quality, reliability |

# Appendix B — Minimum End-to-End Acceptance Scenarios

1. An organization owner creates an organization and invites an administrator.
2. The administrator creates teams and onboards employees with scoped roles.
3. An employee signs in to Android and sees only assigned CRM records and tasks.
4. The employee creates or updates a permitted CRM activity.
5. The employee imports an authorized audio recording.
6. The upload survives a transient network interruption without creating uncontrolled duplicates.
7. The server validates the file and records the upload and processing states.
8. A background worker processes the recording and records success or a meaningful failure.
9. AI output is linked to the source recording and exposes uncertainty or missing evidence.
10. An authorized reviewer corrects an AI field without overwriting the original model output.
11. A manager views permitted team-level CRM and call intelligence summaries.
12. A user from another tenant attempts to access the recording and is denied.
13. A revoked employee attempts to access the organization and is denied.
14. A failed AI job is visible and can be retried according to policy without uncontrolled duplicate processing.
15. An authorized deletion request applies the approved retention/deletion policy to the recording and associated derived data.
16. Operational staff can trace a failed request or job using correlation identifiers without exposing sensitive customer content.

---

**End of CallSync SRS v1.3 — P0 TDD-Aligned Baseline**
