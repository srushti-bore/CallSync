# ADR-010: P0 Realtime Processing Status Mechanism

- **Status:** Confirmed for P0 (Step 0 Decision)
- **Date:** 9 December 2026
- **Linked SRS Decision:** `DEC-010`

## Context
Employees and managers need timely visibility into upload, transcription, AI processing, and CSV import progress without complex bidirectional WebSocket infrastructure in P0.

## Decision
Use **Polling + Server-Sent Events (SSE)** for P0:
- Standard REST status polling endpoints (`GET /api/v1/recordings/{id}/status`) usable by both Android (`WorkManager`/UI) and web fallback.
- Tenant-scoped SSE streams (`GET /api/v1/events/stream`) backed by Redis Pub/Sub (`org:{organization_id}:events`) for live web dashboard updates.

## Consequences
- Avoids WebSocket connection-state complexity across Render/Vercel while delivering live dashboard updates and resilient mobile status checks.
