# ADR-004: Custom FastAPI Authentication and Token Revocation

- **Status:** Confirmed (Step 0 Decision)
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-004`

## Context
CallSync supports multi-organization membership, custom RBAC scopes, and immediate revocation upon logout, deactivation, or role reduction, and explicitly prohibits Supabase Auth.

## Decision
Implement **custom FastAPI authentication** using:
- **Argon2id** for password hashing.
- **Short-lived JWT access tokens** validated server-side with `auth_epoch` checks.
- **Opaque DB-backed refresh tokens** (SHA-256 hashed in PostgreSQL) with single-use rotation, token-family reuse detection, and immediate revocation on logout, password reset, membership deactivation, or privilege reduction.

## Consequences
- Full control over multi-tenant membership validation and rapid revocation without external auth vendor lock-in.
- Requires dedicated security tests for token rotation, reuse detection, and privilege-reduction invalidation.
