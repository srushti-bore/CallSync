"""Pydantic schemas for custom FastAPI authentication endpoints."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, EmailStr, Field


class RegisterOrganizationRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=160)
    organization_slug: str | None = Field(default=None, min_length=2, max_length=120)
    industry_type: str | None = Field(default=None, max_length=80)
    owner_full_name: str = Field(min_length=2, max_length=160)
    owner_email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    device_info: str | None = Field(default=None, max_length=160)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    organization_id: uuid.UUID | None = None
    device_info: str | None = Field(default=None, max_length=160)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=256)
    organization_id: uuid.UUID | None = None
    device_info: str | None = Field(default=None, max_length=160)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=256)
    revoke_all_sessions: bool = False


class SwitchOrganizationRequest(BaseModel):
    organization_id: uuid.UUID


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: uuid.UUID
    active_organization_id: uuid.UUID | None = None


class SwitchOrganizationResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    active_organization_id: uuid.UUID
    role: str
    scope: str
    permissions: list[str]


class MembershipSummary(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    organization_slug: str
    role_name: str
    scope: str
    status: str


class MeResponse(BaseModel):
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    active_organization_id: uuid.UUID | None = None
    active_role: str | None = None
    active_scope: str | None = None
    permissions: list[str] = Field(default_factory=list)
    memberships: list[MembershipSummary]


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetAcceptedResponse(BaseModel):
    status: str = "accepted"
    message: str


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class StatusMessageResponse(BaseModel):
    status: str
    message: str
