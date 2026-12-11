"""Pydantic schemas for tenant-scoped audit event responses."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditEventResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    target_type: str
    target_id: str | None
    outcome: str
    correlation_id: str | None
    metadata: dict[str, Any]
    created_at: datetime
