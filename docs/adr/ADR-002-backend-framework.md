# ADR-002: Backend API Framework and Modular Monolith

- **Status:** Confirmed
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-002`

## Context
Both the Next.js management web app and Kotlin Android app require one authoritative backend API enforcing business rules, RBAC, and tenant isolation.

## Decision
Use **Python + FastAPI** structured as a **modular monolith** (`apps/api/` for HTTP transport, `backend/modules/` for domain logic, `backend/platform/` for shared infrastructure). Microservices and Kubernetes are excluded unless justified by future operational evidence.

## Consequences
- Consistent OpenAPI-backed REST contracts (`/api/v1/*`) across web and Android.
- Clear module boundaries enable future extraction only if scale later requires it.
