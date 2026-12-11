"""Pydantic schemas for Platform Operations & tenant-approved support access grants."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class SupportGrantRequestCreate(BaseModel):
    organization_id: uuid.UUID
    reason_code: str = Field(
        pattern="^(incident_investigation|onboarding_assistance|data_remediation|compliance_audit)$"
    )
    reason_detail: str = Field(min_length=5, max_length=1000)
    duration_minutes: int = Field(default=60, ge=15, le=1440)


class SupportGrantApproveRequest(BaseModel):
    duration_minutes: int | None = Field(default=None, ge=15, le=1440)


class SupportGrantResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    requested_by_user_id: uuid.UUID
    approved_by_user_id: uuid.UUID | None
    revoked_by_user_id: uuid.UUID | None
    reason_code: str
    reason_detail: str
    status: str
    requested_duration_minutes: int
    expires_at: datetime | None
    approved_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
