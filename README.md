# CallSync

**CallSync** is a multi-tenant, multi-industry CRM and AI call-intelligence platform (India-first, Android-first for employees, web-first for management).

## Authoritative Documentation

- Agent & engineering governance: [AGENTS.md](AGENTS.md)
- Product Requirements Document (PRD): [docs/CallSync_PRD.md](docs/CallSync_PRD.md)
- Software Requirements Specification (SRS v1.3): [docs/CallSync_SRS_Consolidated_Final.md](docs/CallSync_SRS_Consolidated_Final.md)
- Technical Design Document (TDD v0.1): [docs/architecture/CallSync_TDD_v0.1.md](docs/architecture/CallSync_TDD_v0.1.md)
- Architecture Decision Records: [docs/adr/README.md](docs/adr/README.md)
- Repository folder structure (v1.2): [docs/CallSync_Folder_Structure.md](docs/CallSync_Folder_Structure.md)

## Technology Baseline (SRS v1.3 / TDD v0.1)

- **Management Web (`apps/web/`):** Next.js + TypeScript, Tailwind CSS, `shadcn/ui`, Geist, GSAP, Lenis, Framer Motion (`Motion`), Recharts (hosted on Vercel)
- **Employee Android (`apps/android/`):** Kotlin + Jetpack Compose; manual user-selected recording import baseline
- **Backend API (`apps/api/`):** Python + FastAPI, custom FastAPI authentication (`Argon2id` + short-lived JWT + DB-backed revocable refresh tokens), SQLAlchemy ORM (hosted on Render)
- **Database, Search & Storage (`backend/migrations/`):** Supabase PostgreSQL (FTS/`pg_trgm` P0 search) with Alembic migrations; Supabase Storage with private buckets
- **AI & Speech-to-Text:** Google Gemini (`google-genai` SDK) and Gemini audio capabilities behind `AIProviderPort` (pilot model benchmark validation open)
- **Background Processing (`apps/worker/`) & Realtime:** Redis + Celery on Render worker service; Polling + SSE for P0 status updates
- **Email & Billing:** Brevo (initial transactional email); Razorpay (planned commercial release only, non-MVP)

## API Contract & Implementation Progress

- **OpenAPI v1 Contract:** [contracts/api/v1/openapi.json](contracts/api/v1/openapi.json) (`78` paths, `87` schemas; regenerate via `.\.venv\Scripts\python.exe -m tools.codegen.export_openapi`)
- **Latest Progress & Session State:** [docs/reports/CallSync_PROJECT_PROGRESS.md](docs/reports/CallSync_PROJECT_PROGRESS.md)
- **Step 1B Implementation Report:** [docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md](docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md)

## Repository Layout

See [docs/CallSync_Folder_Structure.md](docs/CallSync_Folder_Structure.md) for module boundaries, governance rules, and the detailed target layout.
