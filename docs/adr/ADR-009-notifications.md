# ADR-009: Email and Notification Providers

- **Status:** Confirmed (Brevo Email) / **Open** (Push & In-App Providers)
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-009`

## Context
P0 requires reliable transactional emails (invitations, password resets, operational alerts) while push and in-app notification channels remain to be selected.

## Decision
Use **Brevo** behind a server-side notification adapter for transactional email in P0. Minimize sensitive data in email bodies (never include raw audio or full transcripts) and enforce idempotency keys on email jobs. Push/in-app providers remain Open (`DEC-009`).

## Consequences
- Clean separation of email transport from domain workflows with failure logging and bounded retries.
