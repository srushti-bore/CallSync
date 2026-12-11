"""Celery job dispatcher and tenant-scoped Redis Pub/Sub SSE event publisher."""

from __future__ import annotations

import json
import uuid
from typing import Any

import redis

from backend.modules.workflow_jobs.ports.dispatcher import EventPublisherPort, JobDispatcherPort
from backend.platform.observability import get_logger

logger = get_logger(__name__)


class CeleryJobDispatcher(JobDispatcherPort):
    """Dispatches tasks onto Redis-backed Celery queues."""

    def dispatch_recording_pipeline(
        self, *, job_run_id: uuid.UUID, organization_id: uuid.UUID
    ) -> str:
        from apps.worker.src.tasks import process_recording_pipeline_task

        async_res = process_recording_pipeline_task.apply_async(
            args=[str(job_run_id), str(organization_id)],
            queue="ai_processing",
        )
        return str(async_res.id)

    def dispatch_recording_deletion(
        self,
        *,
        job_run_id: uuid.UUID,
        organization_id: uuid.UUID,
        deletion_request_id: uuid.UUID,
    ) -> str:
        from apps.worker.src.tasks import execute_recording_deletion_task

        async_res = execute_recording_deletion_task.apply_async(
            args=[str(job_run_id), str(organization_id), str(deletion_request_id)],
            queue="retention_deletion",
        )
        return str(async_res.id)


class RedisPubSubEventPublisher(EventPublisherPort):
    """Publishes tenant-scoped status events on org:{organization_id}:events."""

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url

    def publish_org_event(
        self, *, organization_id: uuid.UUID, event_type: str, payload: dict[str, Any]
    ) -> None:
        channel = f"org:{organization_id}:events"
        message = json.dumps({"event": event_type, "data": payload}, default=str)
        try:
            client = redis.Redis.from_url(
                self._redis_url, socket_connect_timeout=1.5, socket_timeout=1.5
            )
            client.publish(channel, message)
            client.close()
        except Exception:
            # Event delivery is best-effort for SSE; DB polling remains authoritative.
            logger.warning("Failed to publish SSE status event to Redis; DB state remains authoritative.")


class InMemoryEventBus(EventPublisherPort):
    """Deterministic in-memory tenant-scoped event bus for tests."""

    def __init__(self) -> None:
        self.events_by_org: dict[uuid.UUID, list[dict[str, Any]]] = {}

    def publish_org_event(
        self, *, organization_id: uuid.UUID, event_type: str, payload: dict[str, Any]
    ) -> None:
        self.events_by_org.setdefault(organization_id, []).append(
            {"event": event_type, "data": payload}
        )
