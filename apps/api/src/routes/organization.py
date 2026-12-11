"""Organization, hierarchy, custom RBAC, invitation, and bulk employee CSV import endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from apps.api.src.dependencies import get_db, get_organization_service, require_perm
from apps.api.src.schemas.organization import (
    AcceptInvitationRequest,
    AssignUnitMemberRequest,
    CreateInvitationRequest,
    CreateOrgUnitRequest,
    CreateRoleRequest,
    EmployeeImportJobResponse,
    EmployeeImportPreviewRequest,
    EmployeeImportRowResponse,
    InvitationResponse,
    MembershipResponse,
    OrganizationResponse,
    OrgUnitResponse,
    RoleResponse,
    UpdateMembershipRequest,
    UpdateOrganizationRequest,
    UpdateOrgUnitRequest,
)
from backend.modules.organization.application.service import OrganizationService
from backend.platform.context import ActorContext

router = APIRouter(prefix="/organizations", tags=["organization"])


def _to_job_response(job) -> EmployeeImportJobResponse:
    return EmployeeImportJobResponse(
        id=job.id,
        status=job.status,
        total_rows=job.total_rows,
        valid_rows=job.valid_rows,
        invalid_rows=job.invalid_rows,
        committed_rows=job.committed_rows,
        skipped_rows=job.skipped_rows,
        rows=[
            EmployeeImportRowResponse(
                row_number=r.row_number,
                email=r.email,
                full_name=r.full_name,
                role_name=r.role_name,
                org_unit_name=r.org_unit_name,
                status=r.status,
                error_message=r.error_message,
                invitation_id=r.invitation_id,
            )
            for r in job.rows
        ],
    )


@router.get("/current", response_model=OrganizationResponse)
def get_current_org(
    actor: ActorContext = Depends(require_perm("org:read")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> OrganizationResponse:
    org = org_service.get_current_organization(session, actor=actor)
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        status=org.status,
        industry_type=org.industry_type,
        terminology=org.terminology_json,
    )


@router.patch("/current", response_model=OrganizationResponse)
def update_current_org(
    payload: UpdateOrganizationRequest,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> OrganizationResponse:
    org = org_service.update_current_organization(
        session,
        actor=actor,
        name=payload.name,
        industry_type=payload.industry_type,
        terminology=payload.terminology,
    )
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        status=org.status,
        industry_type=org.industry_type,
        terminology=org.terminology_json,
    )


@router.post("/units", response_model=OrgUnitResponse, status_code=201)
def create_org_unit(
    payload: CreateOrgUnitRequest,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> OrgUnitResponse:
    unit = org_service.create_org_unit(
        session,
        actor=actor,
        name=payload.name,
        unit_type=payload.unit_type,
        parent_id=payload.parent_id,
    )
    return OrgUnitResponse(
        id=unit.id,
        organization_id=unit.organization_id,
        parent_id=unit.parent_id,
        name=unit.name,
        unit_type=unit.unit_type,
        is_active=unit.is_active,
    )


@router.get("/units", response_model=list[OrgUnitResponse])
def list_org_units(
    actor: ActorContext = Depends(require_perm("org:read")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> list[OrgUnitResponse]:
    units = org_service.list_org_units(session, actor=actor)
    return [
        OrgUnitResponse(
            id=u.id,
            organization_id=u.organization_id,
            parent_id=u.parent_id,
            name=u.name,
            unit_type=u.unit_type,
            is_active=u.is_active,
        )
        for u in units
    ]


@router.patch("/units/{unit_id}", response_model=OrgUnitResponse)
def update_org_unit(
    unit_id: uuid.UUID,
    payload: UpdateOrgUnitRequest,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> OrgUnitResponse:
    unit = org_service.update_org_unit_parent(
        session,
        actor=actor,
        unit_id=unit_id,
        new_parent_id=payload.parent_id,
        name=payload.name,
    )
    return OrgUnitResponse(
        id=unit.id,
        organization_id=unit.organization_id,
        parent_id=unit.parent_id,
        name=unit.name,
        unit_type=unit.unit_type,
        is_active=unit.is_active,
    )


@router.post("/units/{unit_id}/members", status_code=204)
def assign_unit_member(
    unit_id: uuid.UUID,
    payload: AssignUnitMemberRequest,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> None:
    org_service.assign_member_to_unit(
        session,
        actor=actor,
        org_unit_id=unit_id,
        membership_id=payload.membership_id,
        is_manager=payload.is_manager,
    )


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    actor: ActorContext = Depends(require_perm("roles:read")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> list[RoleResponse]:
    roles = org_service.list_roles(session, actor=actor)
    return [
        RoleResponse(
            id=r.id,
            name=r.name,
            scope=r.scope,
            is_system=r.is_system,
            permissions=sorted(p.permission for p in r.permissions),
        )
        for r in roles
    ]


@router.post("/roles", response_model=RoleResponse, status_code=201)
def create_custom_role(
    payload: CreateRoleRequest,
    actor: ActorContext = Depends(require_perm("roles:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> RoleResponse:
    role = org_service.create_custom_role(
        session,
        actor=actor,
        name=payload.name,
        scope=payload.scope,
        permissions=payload.permissions,
    )
    return RoleResponse(
        id=role.id,
        name=role.name,
        scope=role.scope,
        is_system=role.is_system,
        permissions=sorted(p.permission for p in role.permissions),
    )


@router.get("/memberships", response_model=list[MembershipResponse])
def list_memberships(
    actor: ActorContext = Depends(require_perm("members:read")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> list[MembershipResponse]:
    memberships = org_service.list_memberships(session, actor=actor)
    return [
        MembershipResponse(
            id=m.id,
            user_id=m.user_id,
            email=m.user.email,
            full_name=m.user.full_name,
            role_id=m.role_id,
            role_name=m.role.name,
            status=m.status,
        )
        for m in memberships
    ]


@router.patch("/memberships/{membership_id}", response_model=MembershipResponse)
def update_membership(
    membership_id: uuid.UUID,
    payload: UpdateMembershipRequest,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> MembershipResponse:
    m = org_service.update_membership(
        session,
        actor=actor,
        membership_id=membership_id,
        role_id=payload.role_id,
        status=payload.status,
    )
    return MembershipResponse(
        id=m.id,
        user_id=m.user_id,
        email=m.user.email,
        full_name=m.user.full_name,
        role_id=m.role_id,
        role_name=m.role.name,
        status=m.status,
    )


@router.post("/invitations", response_model=InvitationResponse, status_code=201)
def create_invitation(
    payload: CreateInvitationRequest,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> InvitationResponse:
    invitation, _ = org_service.create_invitation(
        session,
        actor=actor,
        email=payload.email,
        full_name=payload.full_name,
        role_id=payload.role_id,
        org_unit_id=payload.org_unit_id,
    )
    return InvitationResponse(
        id=invitation.id,
        email=invitation.email,
        full_name=invitation.full_name,
        role_id=invitation.role_id,
        org_unit_id=invitation.org_unit_id,
        status=invitation.status,
        expires_at=invitation.expires_at,
    )


@router.get("/invitations", response_model=list[InvitationResponse])
def list_invitations(
    actor: ActorContext = Depends(require_perm("members:read")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> list[InvitationResponse]:
    return [
        InvitationResponse(
            id=inv.id,
            email=inv.email,
            full_name=inv.full_name,
            role_id=inv.role_id,
            org_unit_id=inv.org_unit_id,
            status=inv.status,
            expires_at=inv.expires_at,
        )
        for inv in org_service.list_invitations(session, actor=actor)
    ]


@router.post("/invitations/{invitation_id}/revoke", response_model=InvitationResponse)
def revoke_invitation(
    invitation_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> InvitationResponse:
    inv = org_service.revoke_invitation(session, actor=actor, invitation_id=invitation_id)
    return InvitationResponse(
        id=inv.id,
        email=inv.email,
        full_name=inv.full_name,
        role_id=inv.role_id,
        org_unit_id=inv.org_unit_id,
        status=inv.status,
        expires_at=inv.expires_at,
    )


@router.post("/invitations/accept", status_code=200)
def accept_invitation(
    payload: AcceptInvitationRequest,
    request: Request,
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> dict[str, str]:
    membership = org_service.accept_invitation(
        session,
        raw_token=payload.token,
        full_name=payload.full_name,
        password=payload.password,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    return {
        "membership_id": str(membership.id),
        "organization_id": str(membership.organization_id),
        "status": membership.status,
    }


@router.post("/employee-imports/preview", response_model=EmployeeImportJobResponse, status_code=201)
def preview_employee_import(
    payload: EmployeeImportPreviewRequest,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> EmployeeImportJobResponse:
    job = org_service.preview_employee_csv(
        session, actor=actor, csv_content=payload.csv_content
    )
    return _to_job_response(job)


@router.post("/employee-imports/{job_id}/commit", response_model=EmployeeImportJobResponse)
def commit_employee_import(
    job_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("members:manage")),
    session: Session = Depends(get_db),
    org_service: OrganizationService = Depends(get_organization_service),
) -> EmployeeImportJobResponse:
    job = org_service.commit_employee_import(session, actor=actor, job_id=job_id)
    return _to_job_response(job)
