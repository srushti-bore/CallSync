# Architecture Decision Records (ADRs)

This directory tracks CallSync's architecture and technology decisions aligned with [CallSync_SRS_Consolidated_Final.md](../CallSync_SRS_Consolidated_Final.md) (`v1.3`) and [CallSync_TDD_v0.1.md](../architecture/CallSync_TDD_v0.1.md).

## ADR Index

| ADR | Title | Status | Linked SRS Decision |
|---|---|---|---|
| [ADR-001](ADR-001-android-technology.md) | Employee Android Technology Stack | **Confirmed** | `DEC-001`, `DEC-022` |
| [ADR-002](ADR-002-backend-framework.md) | Backend API Framework & Modular Monolith | **Confirmed** | `DEC-002` |
| [ADR-003](ADR-003-database-and-tenancy.md) | Primary Database, ORM, Migrations & Tenancy | **Confirmed** | `DEC-003` |
| [ADR-004](ADR-004-authentication-and-sessions.md) | Custom FastAPI Authentication & Token Revocation | **Confirmed** | `DEC-004` |
| [ADR-005](ADR-005-object-storage.md) | Private Object & Recording Storage | **Confirmed** | `DEC-005` |
| [ADR-006](ADR-006-gemini-ai-provider-and-models.md) | Provider-Independent AI Adapter & Google Gemini | **Confirmed** (Adapter/Provider) / **Open** (Model validation) | `DEC-006`, `DEC-016` |
| [ADR-007](ADR-007-jobs-and-queue.md) | Background Processing Queue & Worker Stack | **Confirmed** | `DEC-007` |
| [ADR-008](ADR-008-hosting-and-deployment.md) | Hosting & Deployment Topology | **Confirmed** | `DEC-008` |
| [ADR-009](ADR-009-notifications.md) | Email & Notification Providers | **Confirmed** (Brevo Email) / **Open** (Push/In-app) | `DEC-009` |
| [ADR-010](ADR-010-realtime-updates.md) | P0 Realtime Processing Status Mechanism | **Confirmed (P0)** | `DEC-010` |
| [ADR-011](ADR-011-search.md) | P0 Tenant-Scoped CRM & Transcript Search | **Confirmed (P0)** | `DEC-011` |
