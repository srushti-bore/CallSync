# Antigravity Prompt — Integrate Technology Stack into CallSync SRS

## 1. Objective

Update the existing consolidated CallSync Software Requirements Specification (SRS) to incorporate the confirmed technology stack and align all relevant technical requirements.

This is an update to the existing SRS, not a request to create a new SRS from scratch.

Preserve all existing valid requirements and the universal, multi-industry CRM + AI call-intelligence direction.

## 2. Technology Stack

Use the following technology decisions as the baseline.

| Layer | Technology | Status |
|---|---|---|
| Web frontend | Next.js + TypeScript | Confirmed |
| Styling | Tailwind CSS | Confirmed |
| Component foundation | shadcn/ui | Confirmed |
| Typography | Geist | Confirmed |
| Animation | GSAP, Lenis, Framer Motion (Motion) | Confirmed |
| Charts | Recharts | Confirmed |
| Backend | Python + FastAPI | Confirmed |
| Authentication | Custom FastAPI authentication | Confirmed |
| Database | Supabase PostgreSQL | Confirmed |
| ORM | SQLAlchemy | Confirmed |
| Database migrations | Alembic | Confirmed |
| File/audio storage | Supabase Storage with private buckets | Confirmed |
| AI provider | Google Gemini | Confirmed |
| Speech-to-text | Gemini audio capabilities | Confirmed approach |
| Frontend hosting | Vercel | Confirmed |
| Backend hosting | Render | Confirmed |
| Email | Brevo | Confirmed initial provider |
| Payments | Razorpay | Confirmed for planned commercial release |
| Android recording import | Manual user-selected import | Confirmed baseline |
| Android framework | Native Android approach; Kotlin is a candidate | Open for finalization |
| Background processing | Redis + Celery or evaluated alternative | Open |

### Important technology boundaries

- The exact Gemini model/API must be validated before final implementation.
- AI integration must use a provider-independent abstraction layer so additional AI providers can be introduced without rewriting core call-intelligence functionality.
- Gemini audio capabilities are the selected speech-to-text approach. Supported formats, languages, limits, cost and quality require validation.
- Android recording import must support explicit user selection and import.
- Do not assume universal automatic SIM call-recording access or background recording discovery.
- Kotlin is a candidate, not a finalized Android framework decision.
- Redis + Celery is not a finalized background-processing decision.
- Do not replace custom FastAPI authentication with Supabase Auth.
- Supabase PostgreSQL is the primary database.
- Supabase Storage must use private buckets for recordings and other protected files.
- Razorpay must not become an MVP dependency unless commercial billing is activated.

## 3. Update the SRS Sections

Do not simply add a technology table. Review and align all affected sections.

### 3.1 Technology Stack

Create or update a dedicated technology-stack section containing:

- Layer.
- Selected technology.
- Purpose.
- Decision status.
- Relevant constraints.
- Open validation requirements.

### 3.2 System Architecture

Ensure the architecture accurately represents:

- Next.js web application.
- Employee-facing native Android application.
- FastAPI backend.
- Custom authentication.
- SQLAlchemy data-access layer.
- Supabase PostgreSQL.
- Supabase Storage.
- Gemini integration through a provider-independent adapter.
- Brevo email integration.
- Background processing with the technology decision still open.
- Vercel and Render deployment.

Keep the initial architecture modular and maintainable. Do not introduce microservices or Kubernetes without a justified requirement.

### 3.3 Authentication and Security

Document requirements for:

- Custom FastAPI authentication.
- Secure password hashing.
- Access and refresh-token security.
- Token revocation.
- Role-based and permission-based authorization.
- Tenant isolation.
- Secure secret management.
- Authentication and authorization auditability.

Do not invent a finalized token/session mechanism if it has not been approved.

### 3.4 Database and Persistence

Document:

- Supabase PostgreSQL as the primary database.
- SQLAlchemy as the ORM.
- Alembic for database migrations.
- Database connection management.
- Tenant-scoped data access.
- Migration safety.
- Backup and recovery requirements.
- Data integrity and indexing requirements.

PostgreSQL must remain the source of truth for application data.

### 3.5 AI and Speech Processing

Document:

- Google Gemini as the initial AI provider.
- Gemini audio capabilities for speech-to-text.
- Provider-independent AI integration.
- Model/API selection as an open validation item.
- Audio-processing lifecycle.
- Evidence-linked AI outputs.
- Uncertainty handling.
- Human review and correction.
- Retry and failure handling.
- AI usage and cost monitoring.

Core business logic must not be tightly coupled to Gemini-specific APIs.

### 3.6 Android Application

Document:

- Employee-facing Android application.
- Manual user-selected recording import.
- Audio validation.
- Secure recording upload.
- Upload progress.
- Retry and failure recovery.
- Supported audio formats.
- Device and OS compatibility testing.

Do not claim automatic recording discovery as a universally available capability.

### 3.7 Deployment and Infrastructure

Reflect:

- Vercel for frontend hosting.
- Render for backend hosting.
- Supabase PostgreSQL.
- Supabase Storage.
- Background workers as a separately evaluated deployment concern.
- Environment-specific configuration.
- Secure secret management.
- Logging, monitoring and recovery requirements.

### 3.8 Email and Payments

Document:

- Brevo as the initial email provider.
- Razorpay for planned commercial billing.
- Payment verification.
- Webhook validation.
- Idempotent payment processing.
- Secure handling of payment-related events.

Payment integration must not be treated as an MVP dependency unless billing is activated.

### 3.9 Testing Requirements

Ensure the testing strategy covers:

- FastAPI backend.
- Next.js frontend.
- Database migrations.
- Authentication and authorization.
- Tenant isolation.
- Gemini integration.
- Audio transcription.
- Manual recording import.
- Recording upload failures and retries.
- AI provider failures.
- Email integration.
- Payment integration when activated.
- Deployment and recovery.

## 4. Technology Decision Register

Add a dedicated technology decision register.

For every technology decision, include:

- Decision ID.
- Technology or architectural concern.
- Current decision.
- Status: Confirmed or Open.
- Reason or boundary.
- Remaining validation or approval required.

Never silently convert an open decision into a confirmed decision.

## 5. Preserve CallSync Product Requirements

CallSync is a universal, multi-industry CRM and AI call-intelligence platform.

Preserve the following product direction:

- Universal shared CRM core.
- Configurable industry-specific fields and terminology.
- Configurable pipelines and workflows.
- Multi-tenant architecture.
- Separate web application for business owners, admins and managers.
- Separate Android application for employees.
- Shared backend and database.
- Strict tenant isolation across APIs, storage, background jobs, search, analytics, caches and integrations.
- AI-assisted call intelligence.
- Evidence-linked and reviewable AI insights.
- Human oversight for consequential decisions.

Do not narrow the product into a sales-only CRM.

## 6. Strict Editing Rules

1. Update the existing consolidated SRS directly.
2. Do not rewrite the entire document unnecessarily.
3. Do not remove existing valid functional or non-functional requirements.
4. Keep the product name as CallSync.
5. Do not introduce technologies simply because they are popular.
6. Do not mark open decisions as confirmed.
7. Do not replace confirmed technologies without explicit approval.
8. Do not invent performance benchmarks, AI accuracy claims or infrastructure capacity.
9. Do not introduce microservices, Kubernetes or additional databases without justification.
10. Preserve requirement IDs wherever possible.
11. Maintain traceability between product requirements, system requirements and architecture.
12. Avoid unnecessary duplication across sections.
13. Keep requirements specific, testable and implementation-oriented.
14. Do not start application development as part of this task.

## 7. Final Consistency Validation

Before completing the update, verify:

- The technology stack matches the architecture.
- Authentication requirements match custom FastAPI authentication.
- Database requirements match Supabase PostgreSQL, SQLAlchemy and Alembic.
- AI requirements match Gemini and provider-independent integration.
- Speech-to-text requirements match Gemini audio capabilities.
- Android requirements preserve manual recording import.
- Deployment requirements match Vercel, Render and Supabase.
- Open decisions remain explicitly open.
- No conflicting technology choices remain unexplained.
- Existing product requirements have not been accidentally removed.
- Tenant isolation is consistently addressed.
- Requirement IDs and traceability references remain valid.

## 8. Deliverables

Update the existing consolidated CallSync SRS and provide:

1. Updated SRS Markdown file.
2. Summary of modified sections.
3. Technology decision summary: Confirmed versus Open.
4. List of unresolved technical decisions.
5. Consistency validation report.

The updated SRS must become the authoritative technical requirements baseline for the subsequent TDD, architecture documentation and repository structure.

**This task is strictly an SRS update. Do not implement the application or generate unrelated project files.**
