"""Universal CRM endpoints: pipelines, custom fields, entities, tasks, activities, merge, timeline, search."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.src.dependencies import get_crm_service, get_db, require_perm
from apps.api.src.schemas.crm import (
    AccountCreateRequest,
    AccountResponse,
    AccountUpdateRequest,
    ActivityCreateRequest,
    ActivityResponse,
    ContactCreateRequest,
    ContactResponse,
    ContactUpdateRequest,
    CustomFieldCreateRequest,
    CustomFieldResponse,
    LeadCreateRequest,
    LeadResponse,
    LeadUpdateRequest,
    MergeLineageResponse,
    MergeRecordsRequest,
    OpportunityCreateRequest,
    OpportunityResponse,
    OpportunityStageTransitionRequest,
    OpportunityUpdateRequest,
    PipelineCreateRequest,
    PipelineResponse,
    PipelineStageResponse,
    TaskCreateRequest,
    TaskResponse,
    TaskStatusUpdateRequest,
)
from backend.modules.crm.application.service import CRMService
from backend.platform.context import ActorContext

router = APIRouter(prefix="/crm", tags=["crm"])


def _to_account_response(acc: Any) -> AccountResponse:
    return AccountResponse(
        id=acc.id,
        organization_id=acc.organization_id,
        name=acc.name,
        industry=acc.industry,
        website=acc.website,
        phone=acc.phone,
        email=acc.email,
        owner_membership_id=acc.owner_membership_id,
        org_unit_id=acc.org_unit_id,
        archived_at=acc.archived_at,
        custom_fields=acc.custom_fields_json,
    )


def _to_contact_response(c: Any) -> ContactResponse:
    return ContactResponse(
        id=c.id,
        organization_id=c.organization_id,
        account_id=c.account_id,
        full_name=c.full_name,
        email=c.email,
        phone=c.phone,
        title=c.title,
        owner_membership_id=c.owner_membership_id,
        org_unit_id=c.org_unit_id,
        archived_at=c.archived_at,
        custom_fields=c.custom_fields_json,
    )


def _to_lead_response(lead: Any) -> LeadResponse:
    return LeadResponse(
        id=lead.id,
        organization_id=lead.organization_id,
        full_name=lead.full_name,
        company_name=lead.company_name,
        email=lead.email,
        phone=lead.phone,
        source=lead.source,
        status=lead.status,
        owner_membership_id=lead.owner_membership_id,
        org_unit_id=lead.org_unit_id,
        archived_at=lead.archived_at,
        custom_fields=lead.custom_fields_json,
    )


def _to_opportunity_response(opp: Any) -> OpportunityResponse:
    return OpportunityResponse(
        id=opp.id,
        organization_id=opp.organization_id,
        account_id=opp.account_id,
        primary_contact_id=opp.primary_contact_id,
        pipeline_id=opp.pipeline_id,
        stage_id=opp.stage_id,
        title=opp.title,
        amount=opp.amount,
        currency=opp.currency,
        expected_close_date=opp.expected_close_date,
        status=opp.status,
        lost_reason=opp.lost_reason,
        owner_membership_id=opp.owner_membership_id,
        org_unit_id=opp.org_unit_id,
        archived_at=opp.archived_at,
        custom_fields=opp.custom_fields_json,
    )


def _to_activity_response(act: Any) -> ActivityResponse:
    return ActivityResponse(
        id=act.id,
        entity_type=act.entity_type,
        entity_id=act.entity_id,
        activity_type=act.activity_type,
        subject=act.subject,
        body=act.body,
        occurred_at=act.occurred_at,
    )


@router.get("/pipelines", response_model=list[PipelineResponse])
def list_pipelines(
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[PipelineResponse]:
    pipelines = crm.list_pipelines(session, actor=actor)
    return [
        PipelineResponse(
            id=p.id,
            name=p.name,
            entity_type=p.entity_type,
            is_default=p.is_default,
            stages=[
                PipelineStageResponse(
                    id=s.id,
                    name=s.name,
                    position=s.position,
                    is_won=s.is_won,
                    is_lost=s.is_lost,
                    requires_lost_reason=s.requires_lost_reason,
                    required_fields=s.required_fields_json,
                )
                for s in p.stages
            ],
        )
        for p in pipelines
    ]


@router.post("/pipelines", response_model=PipelineResponse, status_code=201)
def create_pipeline(
    payload: PipelineCreateRequest,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> PipelineResponse:
    p = crm.create_pipeline(
        session,
        actor=actor,
        name=payload.name,
        is_default=payload.is_default,
        stages=[s.model_dump() for s in payload.stages],
    )
    return PipelineResponse(
        id=p.id,
        name=p.name,
        entity_type=p.entity_type,
        is_default=p.is_default,
        stages=[
            PipelineStageResponse(
                id=s.id,
                name=s.name,
                position=s.position,
                is_won=s.is_won,
                is_lost=s.is_lost,
                requires_lost_reason=s.requires_lost_reason,
                required_fields=s.required_fields_json,
            )
            for s in p.stages
        ],
    )


@router.post("/custom-fields", response_model=CustomFieldResponse, status_code=201)
def create_custom_field(
    payload: CustomFieldCreateRequest,
    actor: ActorContext = Depends(require_perm("org:update")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> CustomFieldResponse:
    cf = crm.create_custom_field(
        session,
        actor=actor,
        entity_type=payload.entity_type,
        field_key=payload.field_key,
        label=payload.label,
        field_type=payload.field_type,
        is_required=payload.is_required,
        options=payload.options,
    )
    return CustomFieldResponse(
        id=cf.id,
        entity_type=cf.entity_type,
        field_key=cf.field_key,
        label=cf.label,
        field_type=cf.field_type,
        is_required=cf.is_required,
        options=cf.options_json,
        is_active=cf.is_active,
    )


@router.get("/custom-fields", response_model=list[CustomFieldResponse])
def list_custom_fields(
    entity_type: str | None = Query(default=None),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[CustomFieldResponse]:
    return [
        CustomFieldResponse(
            id=cf.id,
            entity_type=cf.entity_type,
            field_key=cf.field_key,
            label=cf.label,
            field_type=cf.field_type,
            is_required=cf.is_required,
            options=cf.options_json,
            is_active=cf.is_active,
        )
        for cf in crm.list_custom_fields(session, actor=actor, entity_type=entity_type)
    ]


@router.post("/accounts", response_model=AccountResponse, status_code=201)
def create_account(
    payload: AccountCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> AccountResponse:
    acc = crm.create_account(
        session,
        actor=actor,
        name=payload.name,
        industry=payload.industry,
        website=payload.website,
        phone=payload.phone,
        email=payload.email,
        owner_membership_id=payload.owner_membership_id,
        org_unit_id=payload.org_unit_id,
        custom_fields=payload.custom_fields,
        allow_duplicate=payload.allow_duplicate,
    )
    return _to_account_response(acc)


@router.get("/accounts", response_model=list[AccountResponse])
def list_accounts(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[AccountResponse]:
    return [
        _to_account_response(a)
        for a in crm.list_accounts(
            session,
            actor=actor,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )
    ]


@router.get("/accounts/{account_id}", response_model=AccountResponse)
def get_account(
    account_id: uuid.UUID,
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> AccountResponse:
    acc = crm.get_record(
        session,
        actor=actor,
        entity_type="account",
        entity_id=account_id,
        include_archived=include_archived,
    )
    return _to_account_response(acc)


@router.patch("/accounts/{account_id}", response_model=AccountResponse)
def update_account(
    account_id: uuid.UUID,
    payload: AccountUpdateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> AccountResponse:
    acc = crm.update_account(
        session,
        actor=actor,
        account_id=account_id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return _to_account_response(acc)


@router.post("/accounts/{account_id}/archive", response_model=AccountResponse)
def archive_account(
    account_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:delete")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> AccountResponse:
    acc = crm.archive_record(
        session, actor=actor, entity_type="account", entity_id=account_id
    )
    return _to_account_response(acc)


@router.post("/accounts/{account_id}/unarchive", response_model=AccountResponse)
def unarchive_account(
    account_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> AccountResponse:
    acc = crm.unarchive_record(
        session, actor=actor, entity_type="account", entity_id=account_id
    )
    return _to_account_response(acc)


@router.post("/contacts", response_model=ContactResponse, status_code=201)
def create_contact(
    payload: ContactCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> ContactResponse:
    c = crm.create_contact(
        session,
        actor=actor,
        full_name=payload.full_name,
        account_id=payload.account_id,
        email=payload.email,
        phone=payload.phone,
        title=payload.title,
        owner_membership_id=payload.owner_membership_id,
        org_unit_id=payload.org_unit_id,
        custom_fields=payload.custom_fields,
        allow_duplicate=payload.allow_duplicate,
    )
    return _to_contact_response(c)


@router.get("/contacts", response_model=list[ContactResponse])
def list_contacts(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[ContactResponse]:
    return [
        _to_contact_response(c)
        for c in crm.list_contacts(
            session,
            actor=actor,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )
    ]


@router.get("/contacts/{contact_id}", response_model=ContactResponse)
def get_contact(
    contact_id: uuid.UUID,
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> ContactResponse:
    c = crm.get_record(
        session,
        actor=actor,
        entity_type="contact",
        entity_id=contact_id,
        include_archived=include_archived,
    )
    return _to_contact_response(c)


@router.patch("/contacts/{contact_id}", response_model=ContactResponse)
def update_contact(
    contact_id: uuid.UUID,
    payload: ContactUpdateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> ContactResponse:
    c = crm.update_contact(
        session,
        actor=actor,
        contact_id=contact_id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return _to_contact_response(c)


@router.post("/contacts/{contact_id}/archive", response_model=ContactResponse)
def archive_contact(
    contact_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:delete")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> ContactResponse:
    c = crm.archive_record(
        session, actor=actor, entity_type="contact", entity_id=contact_id
    )
    return _to_contact_response(c)


@router.post("/contacts/{contact_id}/unarchive", response_model=ContactResponse)
def unarchive_contact(
    contact_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> ContactResponse:
    c = crm.unarchive_record(
        session, actor=actor, entity_type="contact", entity_id=contact_id
    )
    return _to_contact_response(c)


@router.post("/leads", response_model=LeadResponse, status_code=201)
def create_lead(
    payload: LeadCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> LeadResponse:
    lead = crm.create_lead(
        session,
        actor=actor,
        full_name=payload.full_name,
        company_name=payload.company_name,
        email=payload.email,
        phone=payload.phone,
        source=payload.source,
        status=payload.status,
        owner_membership_id=payload.owner_membership_id,
        org_unit_id=payload.org_unit_id,
        custom_fields=payload.custom_fields,
        allow_duplicate=payload.allow_duplicate,
    )
    return _to_lead_response(lead)


@router.get("/leads", response_model=list[LeadResponse])
def list_leads(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[LeadResponse]:
    return [
        _to_lead_response(l)
        for l in crm.list_leads(
            session,
            actor=actor,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )
    ]


@router.get("/leads/{lead_id}", response_model=LeadResponse)
def get_lead(
    lead_id: uuid.UUID,
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> LeadResponse:
    lead = crm.get_record(
        session,
        actor=actor,
        entity_type="lead",
        entity_id=lead_id,
        include_archived=include_archived,
    )
    return _to_lead_response(lead)


@router.patch("/leads/{lead_id}", response_model=LeadResponse)
def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> LeadResponse:
    lead = crm.update_lead(
        session,
        actor=actor,
        lead_id=lead_id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return _to_lead_response(lead)


@router.post("/leads/{lead_id}/archive", response_model=LeadResponse)
def archive_lead(
    lead_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:delete")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> LeadResponse:
    lead = crm.archive_record(
        session, actor=actor, entity_type="lead", entity_id=lead_id
    )
    return _to_lead_response(lead)


@router.post("/leads/{lead_id}/unarchive", response_model=LeadResponse)
def unarchive_lead(
    lead_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> LeadResponse:
    lead = crm.unarchive_record(
        session, actor=actor, entity_type="lead", entity_id=lead_id
    )
    return _to_lead_response(lead)


@router.post("/opportunities", response_model=OpportunityResponse, status_code=201)
def create_opportunity(
    payload: OpportunityCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> OpportunityResponse:
    opp = crm.create_opportunity(
        session,
        actor=actor,
        title=payload.title,
        account_id=payload.account_id,
        primary_contact_id=payload.primary_contact_id,
        pipeline_id=payload.pipeline_id,
        stage_id=payload.stage_id,
        amount=payload.amount,
        currency=payload.currency,
        expected_close_date=payload.expected_close_date,
        owner_membership_id=payload.owner_membership_id,
        org_unit_id=payload.org_unit_id,
        custom_fields=payload.custom_fields,
    )
    return _to_opportunity_response(opp)


@router.get("/opportunities", response_model=list[OpportunityResponse])
def list_opportunities(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[OpportunityResponse]:
    return [
        _to_opportunity_response(o)
        for o in crm.list_opportunities(
            session,
            actor=actor,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )
    ]


@router.get("/opportunities/{opportunity_id}", response_model=OpportunityResponse)
def get_opportunity(
    opportunity_id: uuid.UUID,
    include_archived: bool = Query(default=False),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> OpportunityResponse:
    opp = crm.get_record(
        session,
        actor=actor,
        entity_type="opportunity",
        entity_id=opportunity_id,
        include_archived=include_archived,
    )
    return _to_opportunity_response(opp)


@router.patch("/opportunities/{opportunity_id}", response_model=OpportunityResponse)
def update_opportunity(
    opportunity_id: uuid.UUID,
    payload: OpportunityUpdateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> OpportunityResponse:
    opp = crm.update_opportunity(
        session,
        actor=actor,
        opportunity_id=opportunity_id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return _to_opportunity_response(opp)


@router.post("/opportunities/{opportunity_id}/archive", response_model=OpportunityResponse)
def archive_opportunity(
    opportunity_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:delete")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> OpportunityResponse:
    opp = crm.archive_record(
        session, actor=actor, entity_type="opportunity", entity_id=opportunity_id
    )
    return _to_opportunity_response(opp)


@router.post("/opportunities/{opportunity_id}/unarchive", response_model=OpportunityResponse)
def unarchive_opportunity(
    opportunity_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> OpportunityResponse:
    opp = crm.unarchive_record(
        session, actor=actor, entity_type="opportunity", entity_id=opportunity_id
    )
    return _to_opportunity_response(opp)


@router.post("/opportunities/{opportunity_id}/stage", response_model=OpportunityResponse)
def transition_opportunity_stage(
    opportunity_id: uuid.UUID,
    payload: OpportunityStageTransitionRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> OpportunityResponse:
    opp = crm.transition_opportunity_stage(
        session,
        actor=actor,
        opportunity_id=opportunity_id,
        to_stage_id=payload.to_stage_id,
        lost_reason=payload.lost_reason,
    )
    return _to_opportunity_response(opp)


@router.get("/activities", response_model=list[ActivityResponse])
def list_activities(
    entity_type: str | None = Query(default=None),
    entity_id: uuid.UUID | None = Query(default=None),
    activity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[ActivityResponse]:
    return [
        _to_activity_response(a)
        for a in crm.list_activities(
            session,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            activity_type=activity_type,
            limit=limit,
            offset=offset,
        )
    ]


@router.post("/activities", response_model=ActivityResponse, status_code=201)
def create_activity(
    payload: ActivityCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> ActivityResponse:
    act = crm.create_activity(
        session,
        actor=actor,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        activity_type=payload.activity_type,
        subject=payload.subject,
        body=payload.body,
        occurred_at=payload.occurred_at,
    )
    return _to_activity_response(act)


@router.post("/tasks", response_model=TaskResponse, status_code=201)
def create_task(
    payload: TaskCreateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> TaskResponse:
    t = crm.create_task(
        session,
        actor=actor,
        title=payload.title,
        description=payload.description,
        due_at=payload.due_at,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        owner_membership_id=payload.owner_membership_id,
        org_unit_id=payload.org_unit_id,
    )
    return TaskResponse(
        id=t.id,
        entity_type=t.entity_type,
        entity_id=t.entity_id,
        title=t.title,
        description=t.description,
        status=t.status,
        due_at=t.due_at,
        owner_membership_id=t.owner_membership_id,
        source=t.source,
        completed_at=t.completed_at,
    )


@router.get("/tasks", response_model=list[TaskResponse])
def list_tasks(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[TaskResponse]:
    return [
        TaskResponse(
            id=t.id,
            entity_type=t.entity_type,
            entity_id=t.entity_id,
            title=t.title,
            description=t.description,
            status=t.status,
            due_at=t.due_at,
            owner_membership_id=t.owner_membership_id,
            source=t.source,
            completed_at=t.completed_at,
        )
        for t in crm.list_tasks(session, actor=actor, limit=limit, offset=offset)
    ]


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task_status(
    task_id: uuid.UUID,
    payload: TaskStatusUpdateRequest,
    actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> TaskResponse:
    t = crm.update_task_status(
        session, actor=actor, task_id=task_id, status=payload.status
    )
    return TaskResponse(
        id=t.id,
        entity_type=t.entity_type,
        entity_id=t.entity_id,
        title=t.title,
        description=t.description,
        status=t.status,
        due_at=t.due_at,
        owner_membership_id=t.owner_membership_id,
        source=t.source,
        completed_at=t.completed_at,
    )


@router.post("/merge", response_model=MergeLineageResponse)
def merge_records(
    payload: MergeRecordsRequest,
    actor: ActorContext = Depends(require_perm("crm:merge")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> MergeLineageResponse:
    lineage = crm.merge_records(
        session,
        actor=actor,
        entity_type=payload.entity_type,
        source_id=payload.source_id,
        target_id=payload.target_id,
    )
    return MergeLineageResponse(
        id=lineage.id,
        entity_type=lineage.entity_type,
        source_record_id=lineage.source_record_id,
        target_record_id=lineage.target_record_id,
        snapshot=lineage.snapshot_json,
    )


@router.get("/timeline/{entity_type}/{entity_id}")
def get_timeline(
    entity_type: str,
    entity_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> list[dict[str, Any]]:
    return crm.get_timeline(
        session, actor=actor, entity_type=entity_type, entity_id=entity_id
    )


@router.get("/search")
def search_crm(
    q: str = Query(min_length=1, max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
    actor: ActorContext = Depends(require_perm("crm:read")),
    session: Session = Depends(get_db),
    crm: CRMService = Depends(get_crm_service),
) -> dict[str, list[dict[str, Any]]]:
    return crm.search(session, actor=actor, query=q, limit=limit)
