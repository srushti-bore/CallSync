"""Pydantic schemas for organization setup, hierarchy, custom roles, invitations, and CSV imports."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    industry_type: str | None
    terminology: dict[str, str]


class UpdateOrganizationRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    industry_type: str | None = Field(default=None, max_length=80)
    terminology: dict[str, str] | None = None


class CreateOrgUnitRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    unit_type: str = Field(default="team", min_length=2, max_length=40)
    parent_id: uuid.UUID | None = None


class UpdateOrgUnitRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    parent_id: uuid.UUID | None = None


class AssignUnitMemberRequest(BaseModel):
    membership_id: uuid.UUID
    is_manager: bool = False


class OrgUnitResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    unit_type: str
    is_active: bool


class CreateRoleRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    scope: str = Field(min_length=3, max_length=32)
    permissions: list[str] = Field(min_length=1)


class RoleResponse(BaseModel):
    id: uuid.UUID
    name: str
    scope: str
    is_system: bool
    permissions: list[str]


class MembershipResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role_id: uuid.UUID
    role_name: str
    status: str


class UpdateMembershipRequest(BaseModel):
    role_id: uuid.UUID | None = None
    status: str | None = None


class CreateInvitationRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    role_id: uuid.UUID
    org_unit_id: uuid.UUID | None = None


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class InvitationResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role_id: uuid.UUID
    org_unit_id: uuid.UUID | None
    status: str
    expires_at: datetime


class EmployeeImportPreviewRequest(BaseModel):
    csv_content: str = Field(min_length=1)


class EmployeeImportRowResponse(BaseModel):
    row_number: int
    email: str
    full_name: str
    role_name: str
    org_unit_name: str | None
    status: str
    error_message: str | None
    invitation_id: uuid.UUID | None


class EmployeeImportJobResponse(BaseModel):
    id: uuid.UUID
    status: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    committed_rows: int
    skipped_rows: int
    rows: list[EmployeeImportRowResponse]
