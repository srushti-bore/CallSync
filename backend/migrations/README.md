# CallSync Database Migrations (Alembic)

All Supabase PostgreSQL schema migrations are centralized here (`CALLSYNC-ARCH-001` §5, `ADR-003`).

- Do not create competing migration directories inside `apps/api/`.
- Never make untracked schema changes directly in production.
- Every migration must preserve tenant ownership (`organization_id`), constraints, and tenant-composite indexes.
