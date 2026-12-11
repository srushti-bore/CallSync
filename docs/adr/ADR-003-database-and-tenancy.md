# ADR-003: Primary Database, ORM, Migrations, and Tenancy

- **Status:** Confirmed
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-003`

## Context
CallSync needs strict multi-tenant relational integrity across CRM records, recordings, AI claims/corrections, and audit logs.

## Decision
Use **Supabase PostgreSQL** as the single primary database, **SQLAlchemy** as the ORM/data-access layer, and **Alembic** centralized in `backend/migrations/` as the sole schema migration mechanism. Enforce tenant isolation via mandatory `organization_id` columns, composite tenant foreign keys, and centralized SQLAlchemy query guards. Clients never connect directly to PostgreSQL.

## Consequences
- Zero competing migration directories; all schema evolution is version-controlled and reversible.
- Cross-tenant references are blocked at both application repository and PostgreSQL constraint boundaries.
