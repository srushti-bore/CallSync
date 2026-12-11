# Contributing to CallSync

All contributions must comply with [AGENTS.md](AGENTS.md), [docs/CallSync_PRD.md](docs/CallSync_PRD.md), [docs/CallSync_SRS_Consolidated_Final.md](docs/CallSync_SRS_Consolidated_Final.md), and [docs/CallSync_Folder_Structure.md](docs/CallSync_Folder_Structure.md).

## Branch and Review Workflow

- `main` is the protected, releasable branch.
- Work in short-lived feature branches and merge via pull request.
- Ensure formatting, linting, static type checks, unit/integration tests, and tenant-isolation checks pass before merge.
- Changes affecting security, authentication, RBAC, tenant isolation, AI governance, or Alembic database migrations require explicit review and approval.
- Never commit real `.env` files, secrets, credentials, or production customer data/recordings.

## Engineering Boundaries

- Keep HTTP transport in `apps/api/`, domain/application logic in `backend/modules/`, and shared contracts in `contracts/`.
- Enforce organization membership, RBAC, and tenant isolation on the backend for every protected API request and background job.
- Keep database schema changes strictly inside versioned Alembic migrations in `backend/migrations/`.
