"""Pydantic schemas for universal CRM entities, pipelines, custom fields, merge, and search."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class CustomFieldCreateRequest(BaseModel):
    entity_type: str
    field_key: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=120)
    field_type: str
    is_required: bool = False
    options: list[str] = Field(default_factory=list)


class CustomFieldResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    field_key: str
    label: str
    field_type: str
    is_required: bool
    options: list[str]
    is_active: bool


class PipelineStageInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    position: int = Field(ge=1)
    is_won: bool = False
    is_lost: bool = False
    requires_lost_reason: bool = False
    required_fields: list[str] = Field(default_factory=list)


class PipelineCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    is_default: bool = False
    stages: list[PipelineStageInput] = Field(min_length=1)


class PipelineStageResponse(BaseModel):
    id: uuid.UUID
    name: str
    position: int
    is_won: bool
    is_lost: bool
    requires_lost_reason: bool
    required_fields: list[str]


class PipelineResponse(BaseModel):
    id: uuid.UUID
    name: str
    entity_type: str
    is_default: bool
    stages: list[PipelineStageResponse]


class AccountCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=320)
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    allow_duplicate: bool = False


class AccountUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=320)
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] | None = None
    allow_duplicate: bool = False


class AccountResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    industry: str | None
    website: str | None
    phone: str | None
    email: str | None
    owner_membership_id: uuid.UUID | None
    org_unit_id: uuid.UUID | None
    custom_fields: dict[str, Any]
    archived_at: datetime | None = None


class ContactCreateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)
    account_id: uuid.UUID | None = None
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=120)
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    allow_duplicate: bool = False


class ContactUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    account_id: uuid.UUID | None = None
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=120)
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] | None = None
    allow_duplicate: bool = False


class ContactResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    account_id: uuid.UUID | None
    full_name: str
    email: str | None
    phone: str | None
    title: str | None
    owner_membership_id: uuid.UUID | None
    org_unit_id: uuid.UUID | None
    custom_fields: dict[str, Any]
    archived_at: datetime | None = None


class LeadCreateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)
    company_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default=None, max_length=80)
    status: str = Field(default="new", max_length=40)
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    allow_duplicate: bool = False


class LeadUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    company_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default=None, max_length=80)
    status: str | None = Field(default=None, max_length=40)
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] | None = None
    allow_duplicate: bool = False


class LeadResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    full_name: str
    company_name: str | None
    email: str | None
    phone: str | None
    source: str | None
    status: str
    owner_membership_id: uuid.UUID | None
    org_unit_id: uuid.UUID | None
    custom_fields: dict[str, Any]
    archived_at: datetime | None = None


class OpportunityCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    account_id: uuid.UUID | None = None
    primary_contact_id: uuid.UUID | None = None
    pipeline_id: uuid.UUID | None = None
    stage_id: uuid.UUID | None = None
    amount: Decimal | None = None
    currency: str | None = Field(default=None, max_length=12)
    expected_close_date: date | None = None
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class OpportunityUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    account_id: uuid.UUID | None = None
    primary_contact_id: uuid.UUID | None = None
    amount: Decimal | None = None
    currency: str | None = Field(default=None, max_length=12)
    expected_close_date: date | None = None
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    custom_fields: dict[str, Any] | None = None


class OpportunityStageTransitionRequest(BaseModel):
    to_stage_id: uuid.UUID
    lost_reason: str | None = Field(default=None, max_length=240)


class OpportunityResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    account_id: uuid.UUID | None
    primary_contact_id: uuid.UUID | None
    pipeline_id: uuid.UUID
    stage_id: uuid.UUID
    title: str
    amount: Decimal | None
    currency: str | None
    expected_close_date: date | None
    status: str
    lost_reason: str | None
    owner_membership_id: uuid.UUID | None
    org_unit_id: uuid.UUID | None
    custom_fields: dict[str, Any]
    archived_at: datetime | None = None


class ActivityCreateRequest(BaseModel):
    entity_type: str
    entity_id: uuid.UUID
    activity_type: str
    subject: str = Field(min_length=1, max_length=200)
    body: str | None = None
    occurred_at: datetime | None = None


class ActivityResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    activity_type: str
    subject: str
    body: str | None
    occurred_at: datetime


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    due_at: datetime | None = None
    entity_type: str | None = None
    entity_id: uuid.UUID | None = None
    owner_membership_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None


class TaskStatusUpdateRequest(BaseModel):
    status: str


class TaskResponse(BaseModel):
    id: uuid.UUID
    entity_type: str | None
    entity_id: uuid.UUID | None
    title: str
    description: str | None
    status: str
    due_at: datetime | None
    owner_membership_id: uuid.UUID | None
    source: str
    completed_at: datetime | None


class MergeRecordsRequest(BaseModel):
    entity_type: str
    source_id: uuid.UUID
    target_id: uuid.UUID


class MergeLineageResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    source_record_id: uuid.UUID
    target_record_id: uuid.UUID
    snapshot: dict[str, Any]
