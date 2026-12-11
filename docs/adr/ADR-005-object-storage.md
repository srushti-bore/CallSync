# ADR-005: Private Object and Recording Storage

- **Status:** Confirmed
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-005`

## Context
Call recordings are sensitive tenant assets requiring private storage, resumable chunked upload support, and retention/deletion enforcement.

## Decision
Use **Supabase Storage with private buckets only**, keyed by tenant-scoped paths (`orgs/{organization_id}/recordings/{recording_id}/...`) and accessed solely via short-lived, FastAPI-authorized upload/download mechanisms after RBAC verification.

## Consequences
- Public bucket URLs are prohibited; client-supplied storage keys are never trusted.
- Deletion workflows must remove both PostgreSQL metadata and Supabase Storage objects before marking deletion complete.
