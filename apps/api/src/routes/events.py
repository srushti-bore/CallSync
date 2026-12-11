"""Tenant- and scope-filtered Server-Sent Events (SSE) endpoint for P0 realtime status updates."""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.modules.identity_access.domain.models import OrganizationMembership, User
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.domain.models import DeletionRequest
from backend.platform.config import Settings
from backend.platform.context import ActorContext
from backend.platform.persistence import TenantQueryGuard

from apps.api.src.dependencies import get_app_settings, require_perm

router = APIRouter(prefix="/events", tags=["events"])


class SubscriberRevokedError(PermissionError):
    """Raised when an SSE subscriber's account or membership becomes inactive."""


def verify_subscriber_active(session: Session, *, actor: ActorContext) -> bool:
    """Confirm user and active org membership still permit event delivery."""
    user = session.get(User, actor.user_id)
    if user is None or not user.is_active:
        return False
    membership = session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.id == actor.membership_id,
            OrganizationMembership.organization_id == actor.organization_id,
            OrganizationMembership.user_id == actor.user_id,
            OrganizationMembership.status == "active",
        )
    )
    return membership is not None


def authorize_and_filter_sse_event(
    session: Session,
    *,
    actor: ActorContext,
    raw_message: str | bytes,
) -> dict[str, Any] | None:
    """Authorize and sanitize an internal org Pub/Sub message for this subscriber.

    Returns None when the event is outside the subscriber's RBAC scope, preventing
    cross-employee/cross-team leakage regardless of frontend behavior.
    """
    if not verify_subscriber_active(session, actor=actor):
        raise SubscriberRevokedError("Subscriber membership is no longer active.")

    text_msg = raw_message.decode("utf-8") if isinstance(raw_message, bytes) else str(raw_message)
    try:
        envelope = json.loads(text_msg)
    except ValueError:
        return None
    if not isinstance(envelope, dict):
        return None

    event_type = str(envelope.get("event") or "status")
    data = envelope.get("data")
    if not isinstance(data, dict):
        return None

    rec_id_str = data.get("recording_id") or data.get("target_id")
    if not rec_id_str:
        return None
    try:
        target_uuid = uuid.UUID(str(rec_id_str))
    except ValueError:
        return None

    # Enforce strict organization + role scope for non-organization actors
    if actor.scope != "organization":
        rec_visible = RecordingService.is_recording_visible_to_actor(
            session, actor=actor, recording_id=target_uuid, include_deleted=True
        )
        if not rec_visible:
            # Handle deletion events whose target_id may be a deletion_request_id
            del_req = TenantQueryGuard.get_for_org_or_none(
                session, DeletionRequest, actor.organization_id, target_uuid
            )
            if del_req is None or not RecordingService.is_recording_visible_to_actor(
                session,
                actor=actor,
                recording_id=del_req.recording_id,
                include_deleted=True,
            ):
                return None
            rec_id_str = str(del_req.recording_id)

    sanitized: dict[str, Any] = {
        "event": event_type,
        "data": {
            key: val
            for key, val in {
                "job_run_id": data.get("job_run_id"),
                "recording_id": str(rec_id_str),
                "status": data.get("status"),
                "error_code": data.get("error_code"),
            }.items()
            if val is not None
        },
    }
    return sanitized


@router.get("/stream")
async def stream_org_events(
    request: Request,
    once: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("recordings:read")),
    settings: Settings = Depends(get_app_settings),
) -> StreamingResponse:
    """Stream tenant- and scope-filtered SSE events on org:{organization_id}:events."""
    channel = f"org:{actor.organization_id}:events"
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    pubsub_factory = getattr(request.app.state, "sse_pubsub_factory", None)

    async def _event_generator():
        connected = json.dumps(
            {
                "organization_id": str(actor.organization_id),
                "scope": actor.scope,
                "channel": channel,
            }
        )
        yield f"event: connected\ndata: {connected}\n\n"
        if once:
            return

        if pubsub_factory is not None:
            async for raw_msg in pubsub_factory(channel):
                try:
                    with session_factory() as db:
                        filtered = authorize_and_filter_sse_event(
                            db, actor=actor, raw_message=raw_msg
                        )
                except SubscriberRevokedError:
                    break
                if filtered is not None:
                    yield f"event: {filtered['event']}\ndata: {json.dumps(filtered['data'])}\n\n"
            return

        client = aioredis.from_url(settings.redis_url)
        pubsub = client.pubsub()
        await pubsub.subscribe(channel)
        try:
            while True:
                try:
                    message = await asyncio.wait_for(
                        pubsub.get_message(ignore_subscribe_messages=True, timeout=15.0),
                        timeout=16.0,
                    )
                except TimeoutError:
                    with session_factory() as db:
                        if not verify_subscriber_active(db, actor=actor):
                            break
                    yield ": keepalive\n\n"
                    continue

                if message is None:
                    with session_factory() as db:
                        if not verify_subscriber_active(db, actor=actor):
                            break
                    yield ": keepalive\n\n"
                    continue

                if message.get("type") == "message":
                    try:
                        with session_factory() as db:
                            filtered = authorize_and_filter_sse_event(
                                db, actor=actor, raw_message=message.get("data", "")
                            )
                    except SubscriberRevokedError:
                        break
                    if filtered is not None:
                        yield f"event: {filtered['event']}\ndata: {json.dumps(filtered['data'])}\n\n"
        finally:
            await pubsub.unsubscribe(channel)
            await client.aclose()

    return StreamingResponse(_event_generator(), media_type="text/event-stream")
