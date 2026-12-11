"""Dispatcher and tenant-scoped realtime event bus ports."""

from __future__ import annotations

import uuid
from typing import Any, Protocol


class JobDispatcherPort(Protocol):
    """Dispatches asynchronous background jobs without embedding secrets or PII."""

    def dispatch_recording_pipeline(
        self, *, job_run_id: uuid.UUID, organization_id: uuid.UUID
    ) -> str:
        """Queue recording validation and Gemini AI processing; return task ID."""
        ...

    def dispatch_recording_deletion(
        self,
        *,
        job_run_id: uuid.UUID,
        organization_id: uuid.UUID,
        deletion_request_id: uuid.UUID,
    ) -> str:
        """Queue recording and derived-data deletion; return task ID."""
        ...


class EventPublisherPort(Protocol):
    """Publishes tenant-scoped status events for SSE subscribers."""

    def publish_org_event(
        self, *, organization_id: uuid.UUID, event_type: str, payload: dict[str, Any]
    ) -> None:
        """Publish an event onto org:{organization_id}:events."""
        ...
