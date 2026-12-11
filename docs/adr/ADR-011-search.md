# ADR-011: P0 Tenant-Scoped CRM and Transcript Search

- **Status:** Confirmed for P0 (Step 0 Decision)
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-011`

## Context
P0 requires responsive, tenant-isolated search across core CRM entities, custom fields, and call transcripts without introducing and securing a separate search cluster.

## Decision
Use **Supabase PostgreSQL Full-Text Search (`tsvector` + GIN) and `pg_trgm` trigram indexes** as the P0 search engine, executed exclusively through tenant-scoped SQLAlchemy queries (`WHERE organization_id = :org_id`).

## Consequences
- Zero external search sync lag or cross-tenant index leakage risk in P0.
- Dedicated search infrastructure can be evaluated in P1/P2 only if pilot query volume justifies it.
