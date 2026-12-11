"""Tenant-isolated universal CRM application service."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, TypeVar

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from backend.modules.audit.application.service import AuditService
from backend.modules.crm.domain.models import (
    Account,
    Activity,
    Contact,
    CustomFieldDefinition,
    Lead,
    MergeLineage,
    Opportunity,
    OpportunityStageHistory,
    Pipeline,
    PipelineStage,
    Task,
)
from backend.modules.identity_access.domain.models import OrganizationMembership
from backend.modules.organization.application.service import OrganizationService
from backend.modules.organization.domain.models import OrgUnit, OrgUnitMember
from backend.platform.context import ActorContext
from backend.platform.errors import AuthorizationError, ConflictError, NotFoundError, ValidationAppError
from backend.platform.persistence import TenantQueryGuard

EntityT = TypeVar("EntityT", Account, Contact, Lead, Opportunity, Task)

_VALID_ENTITY_TYPES = {"account", "contact", "lead", "opportunity"}
_VALID_ACTIVITY_ENTITY_TYPES = _VALID_ENTITY_TYPES
_VALID_CUSTOM_FIELD_TYPES = {"text", "number", "boolean", "date", "select"}
_VALID_ACTIVITY_TYPES = {"call", "meeting", "email", "note", "visit"}
_VALID_TASK_STATUSES = {"pending", "in_progress", "completed", "cancelled"}

_DEFAULT_STAGES = [
    ("New", 1, False, False, False, []),
    ("Qualified", 2, False, False, False, []),
    ("Proposal", 3, False, False, False, []),
    ("Negotiation", 4, False, False, False, []),
    ("Won", 5, True, False, False, []),
    ("Lost", 6, False, True, True, []),
]


def _norm_email(value: str | None) -> str | None:
    return value.strip().lower() if value and value.strip() else None


def _norm_phone(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"[^\d+]", "", value.strip())
    return digits or None


class CRMService:
    """Universal CRM workflows: entities, pipelines, custom fields, merge, timeline, and search."""

    # --- Scope & Ownership Helpers ---

    @staticmethod
    def _apply_scope(
        session: Session,
        actor: ActorContext,
        stmt: Select[Any],
        model: type[Any],
    ) -> Select[Any]:
        """Enforce organization and role-scope visibility at the SQLAlchemy boundary."""
        if actor.scope == "organization":
            return stmt
        if actor.scope in {"team", "hierarchy"}:
            visible_units = OrganizationService.get_visible_unit_ids(
                session,
                organization_id=actor.organization_id,
                membership_id=actor.membership_id,
            )
            if visible_units:
                if hasattr(model, "org_unit_id"):
                    return stmt.where(
                        or_(
                            model.owner_membership_id == actor.membership_id,
                            model.org_unit_id.in_(visible_units),
                        )
                    )
                visible_memberships = select(OrgUnitMember.membership_id).where(
                    OrgUnitMember.organization_id == actor.organization_id,
                    OrgUnitMember.org_unit_id.in_(visible_units),
                )
                return stmt.where(
                    or_(
                        model.owner_membership_id == actor.membership_id,
                        model.owner_membership_id.in_(visible_memberships),
                    )
                )
            return stmt.where(model.owner_membership_id == actor.membership_id)
        return stmt.where(model.owner_membership_id == actor.membership_id)

    @staticmethod
    def _assert_visible(
        session: Session,
        actor: ActorContext,
        record: Any,
    ) -> None:
        """Verify an individual record belongs to actor's tenant and scope."""
        TenantQueryGuard.assert_same_tenant(record, actor.organization_id)
        if actor.scope == "organization":
            return
        if getattr(record, "owner_membership_id", None) == actor.membership_id:
            return
        if actor.scope in {"team", "hierarchy"}:
            unit_id = getattr(record, "org_unit_id", None)
            if unit_id is not None:
                visible_units = OrganizationService.get_visible_unit_ids(
                    session,
                    organization_id=actor.organization_id,
                    membership_id=actor.membership_id,
                )
                if unit_id in visible_units:
                    return
        raise AuthorizationError("Record is outside your authorized scope.")

    @staticmethod
    def _validate_owner_and_unit(
        session: Session,
        *,
        actor: ActorContext,
        owner_membership_id: uuid.UUID | None,
        org_unit_id: uuid.UUID | None,
    ) -> tuple[uuid.UUID, uuid.UUID | None]:
        resolved_owner = owner_membership_id or actor.membership_id
        TenantQueryGuard.get_for_org_or_404(
            session,
            OrganizationMembership,
            actor.organization_id,
            resolved_owner,
            resource_name="Owner membership",
        )
        if org_unit_id is not None:
            TenantQueryGuard.get_for_org_or_404(
                session,
                OrgUnit,
                actor.organization_id,
                org_unit_id,
                resource_name="Org unit",
            )
        return resolved_owner, org_unit_id

    def _get_entity_or_404(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
        include_archived: bool = False,
    ) -> Any:
        model = self._model_for_entity_type(entity_type)
        record = TenantQueryGuard.get_for_org_or_404(
            session,
            model,
            actor.organization_id,
            entity_id,
            resource_name=entity_type.capitalize(),
        )
        if not include_archived and getattr(record, "archived_at", None) is not None:
            raise NotFoundError(f"{entity_type.capitalize()} not found.")
        self._assert_visible(session, actor, record)
        return record

    @staticmethod
    def _model_for_entity_type(entity_type: str) -> type[Any]:
        mapping = {
            "account": Account,
            "contact": Contact,
            "lead": Lead,
            "opportunity": Opportunity,
        }
        model = mapping.get(entity_type)
        if model is None:
            raise ValidationAppError(f"Unsupported CRM entity type: {entity_type}.")
        return model

    # --- Custom Fields (CRM-002 / CRM-016 -> P0) ---

    def create_custom_field(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        field_key: str,
        label: str,
        field_type: str,
        is_required: bool = False,
        options: list[str] | None = None,
    ) -> CustomFieldDefinition:
        if entity_type not in _VALID_ENTITY_TYPES:
            raise ValidationAppError(f"Unsupported entity_type: {entity_type}.")
        if field_type not in _VALID_CUSTOM_FIELD_TYPES:
            raise ValidationAppError(f"Unsupported field_type: {field_type}.")
        clean_key = re.sub(r"[^a-z0-9_]+", "_", field_key.strip().lower()).strip("_")
        if not clean_key:
            raise ValidationAppError("Custom field key must contain alphanumeric characters.")
        if field_type == "select" and not options:
            raise ValidationAppError("Select custom fields must define non-empty options.")

        existing = session.scalar(
            TenantQueryGuard.select_for_org(CustomFieldDefinition, actor.organization_id).where(
                CustomFieldDefinition.entity_type == entity_type,
                CustomFieldDefinition.field_key == clean_key,
            )
        )
        if existing is not None:
            raise ConflictError("Custom field key already exists for this entity type.")

        field_def = CustomFieldDefinition(
            organization_id=actor.organization_id,
            entity_type=entity_type,
            field_key=clean_key,
            label=label.strip(),
            field_type=field_type,
            is_required=is_required,
            options_json=[o.strip() for o in (options or []) if o.strip()],
            is_active=True,
        )
        session.add(field_def)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.custom_field_created",
            target_type="custom_field_definition",
            target_id=str(field_def.id),
            correlation_id=actor.correlation_id,
            metadata={"entity_type": entity_type, "field_key": clean_key},
        )
        session.commit()
        return field_def

    def list_custom_fields(
        self, session: Session, *, actor: ActorContext, entity_type: str | None = None
    ) -> list[CustomFieldDefinition]:
        stmt = TenantQueryGuard.select_for_org(CustomFieldDefinition, actor.organization_id).where(
            CustomFieldDefinition.is_active.is_(True)
        )
        if entity_type:
            stmt = stmt.where(CustomFieldDefinition.entity_type == entity_type)
        return list(session.scalars(stmt.order_by(CustomFieldDefinition.field_key)).all())

    def _validate_custom_fields(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        entity_type: str,
        values: dict[str, Any] | None,
    ) -> dict[str, Any]:
        defs = list(
            session.scalars(
                TenantQueryGuard.select_for_org(CustomFieldDefinition, organization_id).where(
                    CustomFieldDefinition.entity_type == entity_type,
                    CustomFieldDefinition.is_active.is_(True),
                )
            ).all()
        )
        defs_by_key = {d.field_key: d for d in defs}
        incoming = dict(values or {})

        unknown = set(incoming.keys()) - set(defs_by_key.keys())
        if unknown:
            raise ValidationAppError(
                f"Unknown custom fields for {entity_type}: {', '.join(sorted(unknown))}."
            )

        for key, definition in defs_by_key.items():
            val = incoming.get(key)
            if val is None or val == "":
                if definition.is_required:
                    raise ValidationAppError(f"Custom field '{definition.label}' is required.")
                continue
            self._validate_custom_field_value(definition, val)
        return incoming

    @staticmethod
    def _validate_custom_field_value(definition: CustomFieldDefinition, val: Any) -> None:
        ftype = definition.field_type
        if ftype == "text" and not isinstance(val, str):
            raise ValidationAppError(f"Custom field '{definition.field_key}' must be text.")
        if ftype == "number" and (isinstance(val, bool) or not isinstance(val, (int, float))):
            raise ValidationAppError(f"Custom field '{definition.field_key}' must be a number.")
        if ftype == "boolean" and not isinstance(val, bool):
            raise ValidationAppError(f"Custom field '{definition.field_key}' must be a boolean.")
        if ftype == "date":
            if not isinstance(val, str):
                raise ValidationAppError(f"Custom field '{definition.field_key}' must be ISO date text.")
            try:
                date.fromisoformat(val)
            except ValueError as exc:
                raise ValidationAppError(
                    f"Custom field '{definition.field_key}' must be a valid YYYY-MM-DD date."
                ) from exc
        if ftype == "select" and val not in definition.options_json:
            raise ValidationAppError(
                f"Custom field '{definition.field_key}' must be one of: {', '.join(definition.options_json)}."
            )

    # --- Pipelines & Stages ---

    def ensure_default_pipeline(self, session: Session, *, organization_id: uuid.UUID) -> Pipeline:
        existing = session.scalar(
            TenantQueryGuard.select_for_org(Pipeline, organization_id)
            .options(selectinload(Pipeline.stages))
            .where(Pipeline.is_default.is_(True))
        )
        if existing is not None:
            return existing

        pipeline = Pipeline(
            organization_id=organization_id,
            name="Default Pipeline",
            entity_type="opportunity",
            is_default=True,
            is_active=True,
        )
        session.add(pipeline)
        session.flush()
        for name, pos, is_won, is_lost, requires_reason, req_fields in _DEFAULT_STAGES:
            session.add(
                PipelineStage(
                    organization_id=organization_id,
                    pipeline_id=pipeline.id,
                    name=name,
                    position=pos,
                    is_won=is_won,
                    is_lost=is_lost,
                    requires_lost_reason=requires_reason,
                    required_fields_json=req_fields,
                )
            )
        session.flush()
        return session.scalar(
            TenantQueryGuard.select_for_org(Pipeline, organization_id)
            .options(selectinload(Pipeline.stages))
            .where(Pipeline.id == pipeline.id)
        )  # type: ignore[return-value]

    def create_pipeline(
        self,
        session: Session,
        *,
        actor: ActorContext,
        name: str,
        stages: list[dict[str, Any]],
        is_default: bool = False,
    ) -> Pipeline:
        if not stages:
            raise ValidationAppError("Pipeline must define at least one stage.")
        clean_name = name.strip()
        if (
            session.scalar(
                TenantQueryGuard.select_for_org(Pipeline, actor.organization_id).where(
                    Pipeline.name == clean_name
                )
            )
            is not None
        ):
            raise ConflictError("A pipeline with this name already exists.")

        if is_default:
            session.execute(
                update(Pipeline)
                .where(Pipeline.organization_id == actor.organization_id, Pipeline.is_default.is_(True))
                .values(is_default=False)
            )

        pipeline = Pipeline(
            organization_id=actor.organization_id,
            name=clean_name,
            entity_type="opportunity",
            is_default=is_default,
            is_active=True,
        )
        session.add(pipeline)
        session.flush()
        for idx, stage in enumerate(stages, start=1):
            session.add(
                PipelineStage(
                    organization_id=actor.organization_id,
                    pipeline_id=pipeline.id,
                    name=str(stage["name"]).strip(),
                    position=int(stage.get("position", idx)),
                    is_won=bool(stage.get("is_won", False)),
                    is_lost=bool(stage.get("is_lost", False)),
                    requires_lost_reason=bool(stage.get("requires_lost_reason", False)),
                    required_fields_json=list(stage.get("required_fields", [])),
                )
            )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.pipeline_created",
            target_type="pipeline",
            target_id=str(pipeline.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return session.scalar(
            TenantQueryGuard.select_for_org(Pipeline, actor.organization_id)
            .options(selectinload(Pipeline.stages))
            .where(Pipeline.id == pipeline.id)
        )  # type: ignore[return-value]

    def list_pipelines(self, session: Session, *, actor: ActorContext) -> list[Pipeline]:
        pipelines = list(
            session.scalars(
                TenantQueryGuard.select_for_org(Pipeline, actor.organization_id)
                .options(selectinload(Pipeline.stages))
                .where(Pipeline.is_active.is_(True))
            ).all()
        )
        if not pipelines:
            default = self.ensure_default_pipeline(session, organization_id=actor.organization_id)
            session.commit()
            return [default]
        return pipelines

    # --- Duplicate Detection ---

    def find_duplicates(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        email: str | None = None,
        phone: str | None = None,
        name: str | None = None,
        exclude_id: uuid.UUID | None = None,
    ) -> list[Any]:
        norm_email = _norm_email(email)
        norm_phone = _norm_phone(phone)
        clean_name = name.strip().lower() if name and name.strip() else None

        model = self._model_for_entity_type(entity_type)
        conditions = []
        if hasattr(model, "email") and norm_email:
            conditions.append(model.email == norm_email)
        if hasattr(model, "phone") and norm_phone:
            conditions.append(model.phone == norm_phone)
        if entity_type == "account" and clean_name:
            conditions.append(func.lower(Account.name) == clean_name)

        if not conditions:
            return []

        stmt = TenantQueryGuard.select_for_org(model, actor.organization_id).where(
            model.archived_at.is_(None),
            or_(*conditions),
        )
        if exclude_id is not None:
            stmt = stmt.where(model.id != exclude_id)
        return list(session.scalars(stmt).all())

    def _enforce_duplicate_guard(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        email: str | None = None,
        phone: str | None = None,
        name: str | None = None,
        allow_duplicate: bool = False,
        exclude_id: uuid.UUID | None = None,
    ) -> None:
        if allow_duplicate:
            return
        matches = self.find_duplicates(
            session,
            actor=actor,
            entity_type=entity_type,
            email=email,
            phone=phone,
            name=name,
            exclude_id=exclude_id,
        )
        if matches:
            raise ConflictError(
                f"Likely duplicate {entity_type} record(s) found.",
                details=[{"duplicate_id": str(m.id)} for m in matches],
            )

    def _apply_patch_common_fields(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        record: Any,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate ownership/org-unit/custom-field updates on a non-archived CRM record."""
        if record.archived_at is not None:
            raise ConflictError(f"Archived {entity_type} records cannot be updated before unarchiving.")

        changed: dict[str, Any] = {}
        if "owner_membership_id" in updates or "org_unit_id" in updates:
            next_owner = (
                updates["owner_membership_id"]
                if "owner_membership_id" in updates
                else record.owner_membership_id
            )
            next_unit = (
                updates["org_unit_id"] if "org_unit_id" in updates else record.org_unit_id
            )
            if next_owner is not None:
                TenantQueryGuard.get_for_org_or_404(
                    session,
                    OrganizationMembership,
                    actor.organization_id,
                    next_owner,
                    resource_name="Owner membership",
                )
            if next_unit is not None:
                TenantQueryGuard.get_for_org_or_404(
                    session, OrgUnit, actor.organization_id, next_unit, resource_name="Org unit"
                )
            if "owner_membership_id" in updates:
                record.owner_membership_id = next_owner
                changed["owner_membership_id"] = str(next_owner) if next_owner else None
            if "org_unit_id" in updates:
                record.org_unit_id = next_unit
                changed["org_unit_id"] = str(next_unit) if next_unit else None

        if "custom_fields" in updates and updates["custom_fields"] is not None:
            merged_cf = {**(record.custom_fields_json or {}), **updates["custom_fields"]}
            record.custom_fields_json = self._validate_custom_fields(
                session,
                organization_id=actor.organization_id,
                entity_type=entity_type,
                values=merged_cf,
            )
            changed["custom_fields"] = list(updates["custom_fields"].keys())
        return changed

    def get_record(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
        include_archived: bool = False,
    ) -> Any:
        """Retrieve a single tenant- and scope-authorized CRM record."""
        return self._get_entity_or_404(
            session,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            include_archived=include_archived,
        )

    def archive_record(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
    ) -> Any:
        """Non-destructively archive an active CRM record with audit logging."""
        record = self._get_entity_or_404(
            session, actor=actor, entity_type=entity_type, entity_id=entity_id, include_archived=True
        )
        if record.archived_at is None:
            record.archived_at = datetime.now(timezone.utc)
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action=f"crm.{entity_type}_archived",
                target_type=entity_type,
                target_id=str(record.id),
                correlation_id=actor.correlation_id,
            )
            session.commit()
        return record

    def unarchive_record(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
    ) -> Any:
        """Restore an archived CRM record unless archived by a lineage merge."""
        record = self._get_entity_or_404(
            session, actor=actor, entity_type=entity_type, entity_id=entity_id, include_archived=True
        )
        if record.archived_at is not None:
            merged = session.scalar(
                TenantQueryGuard.select_for_org(MergeLineage, actor.organization_id).where(
                    MergeLineage.entity_type == entity_type,
                    MergeLineage.source_record_id == entity_id,
                )
            )
            if merged is not None:
                raise ConflictError("Merged source records cannot be unarchived directly.")
            record.archived_at = None
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action=f"crm.{entity_type}_unarchived",
                target_type=entity_type,
                target_id=str(record.id),
                correlation_id=actor.correlation_id,
            )
            session.commit()
        return record

    # --- Account CRUD ---

    def create_account(
        self,
        session: Session,
        *,
        actor: ActorContext,
        name: str,
        industry: str | None = None,
        website: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        owner_membership_id: uuid.UUID | None = None,
        org_unit_id: uuid.UUID | None = None,
        custom_fields: dict[str, Any] | None = None,
        allow_duplicate: bool = False,
    ) -> Account:
        norm_email = _norm_email(email)
        norm_phone = _norm_phone(phone)
        self._enforce_duplicate_guard(
            session,
            actor=actor,
            entity_type="account",
            email=norm_email,
            phone=norm_phone,
            name=name,
            allow_duplicate=allow_duplicate,
        )
        owner_id, unit_id = self._validate_owner_and_unit(
            session, actor=actor, owner_membership_id=owner_membership_id, org_unit_id=org_unit_id
        )
        validated_cf = self._validate_custom_fields(
            session, organization_id=actor.organization_id, entity_type="account", values=custom_fields
        )
        account = Account(
            organization_id=actor.organization_id,
            name=name.strip(),
            industry=industry.strip() if industry else None,
            website=website.strip() if website else None,
            phone=norm_phone,
            email=norm_email,
            owner_membership_id=owner_id,
            org_unit_id=unit_id,
            custom_fields_json=validated_cf,
        )
        session.add(account)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.account_created",
            target_type="account",
            target_id=str(account.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return account

    def list_accounts(
        self,
        session: Session,
        *,
        actor: ActorContext,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[Account]:
        base = TenantQueryGuard.select_for_org(Account, actor.organization_id)
        if not include_archived:
            base = base.where(Account.archived_at.is_(None))
        stmt = self._apply_scope(session, actor, base, Account)
        return list(
            session.scalars(stmt.order_by(Account.created_at.desc()).offset(offset).limit(limit)).all()
        )

    def update_account(
        self,
        session: Session,
        *,
        actor: ActorContext,
        account_id: uuid.UUID,
        updates: dict[str, Any],
    ) -> Account:
        acc = self._get_entity_or_404(
            session, actor=actor, entity_type="account", entity_id=account_id, include_archived=True
        )
        changed = self._apply_patch_common_fields(
            session, actor=actor, entity_type="account", record=acc, updates=updates
        )
        next_name = acc.name
        if "name" in updates:
            if updates["name"] is None or not str(updates["name"]).strip():
                raise ValidationAppError("Account name cannot be empty.")
            next_name = str(updates["name"]).strip()
        next_email = _norm_email(updates["email"]) if "email" in updates else acc.email
        next_phone = _norm_phone(updates["phone"]) if "phone" in updates else acc.phone
        if any(k in updates for k in ("name", "email", "phone")):
            self._enforce_duplicate_guard(
                session,
                actor=actor,
                entity_type="account",
                email=next_email,
                phone=next_phone,
                name=next_name,
                allow_duplicate=bool(updates.get("allow_duplicate", False)),
                exclude_id=acc.id,
            )
        if "name" in updates:
            acc.name = next_name
            changed["name"] = next_name
        if "industry" in updates:
            acc.industry = updates["industry"].strip() if updates["industry"] else None
            changed["industry"] = acc.industry
        if "website" in updates:
            acc.website = updates["website"].strip() if updates["website"] else None
            changed["website"] = acc.website
        if "email" in updates:
            acc.email = next_email
            changed["email"] = bool(next_email)
        if "phone" in updates:
            acc.phone = next_phone
            changed["phone"] = bool(next_phone)
        if changed:
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="crm.account_updated",
                target_type="account",
                target_id=str(acc.id),
                correlation_id=actor.correlation_id,
                metadata={"fields": sorted(changed.keys())},
            )
            session.commit()
        return acc

    # --- Contact CRUD ---

    def create_contact(
        self,
        session: Session,
        *,
        actor: ActorContext,
        full_name: str,
        account_id: uuid.UUID | None = None,
        email: str | None = None,
        phone: str | None = None,
        title: str | None = None,
        owner_membership_id: uuid.UUID | None = None,
        org_unit_id: uuid.UUID | None = None,
        custom_fields: dict[str, Any] | None = None,
        allow_duplicate: bool = False,
    ) -> Contact:
        if account_id is not None:
            self._get_entity_or_404(
                session, actor=actor, entity_type="account", entity_id=account_id
            )
        norm_email = _norm_email(email)
        norm_phone = _norm_phone(phone)
        self._enforce_duplicate_guard(
            session,
            actor=actor,
            entity_type="contact",
            email=norm_email,
            phone=norm_phone,
            allow_duplicate=allow_duplicate,
        )
        owner_id, unit_id = self._validate_owner_and_unit(
            session, actor=actor, owner_membership_id=owner_membership_id, org_unit_id=org_unit_id
        )
        validated_cf = self._validate_custom_fields(
            session, organization_id=actor.organization_id, entity_type="contact", values=custom_fields
        )
        contact = Contact(
            organization_id=actor.organization_id,
            account_id=account_id,
            full_name=full_name.strip(),
            email=norm_email,
            phone=norm_phone,
            title=title.strip() if title else None,
            owner_membership_id=owner_id,
            org_unit_id=unit_id,
            custom_fields_json=validated_cf,
        )
        session.add(contact)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.contact_created",
            target_type="contact",
            target_id=str(contact.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return contact

    def list_contacts(
        self,
        session: Session,
        *,
        actor: ActorContext,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[Contact]:
        base = TenantQueryGuard.select_for_org(Contact, actor.organization_id)
        if not include_archived:
            base = base.where(Contact.archived_at.is_(None))
        stmt = self._apply_scope(session, actor, base, Contact)
        return list(
            session.scalars(stmt.order_by(Contact.created_at.desc()).offset(offset).limit(limit)).all()
        )

    def update_contact(
        self,
        session: Session,
        *,
        actor: ActorContext,
        contact_id: uuid.UUID,
        updates: dict[str, Any],
    ) -> Contact:
        contact = self._get_entity_or_404(
            session, actor=actor, entity_type="contact", entity_id=contact_id, include_archived=True
        )
        changed = self._apply_patch_common_fields(
            session, actor=actor, entity_type="contact", record=contact, updates=updates
        )
        if "account_id" in updates:
            if updates["account_id"] is not None:
                self._get_entity_or_404(
                    session, actor=actor, entity_type="account", entity_id=updates["account_id"]
                )
            contact.account_id = updates["account_id"]
            changed["account_id"] = str(updates["account_id"]) if updates["account_id"] else None
        next_email = _norm_email(updates["email"]) if "email" in updates else contact.email
        next_phone = _norm_phone(updates["phone"]) if "phone" in updates else contact.phone
        if "email" in updates or "phone" in updates:
            self._enforce_duplicate_guard(
                session,
                actor=actor,
                entity_type="contact",
                email=next_email,
                phone=next_phone,
                allow_duplicate=bool(updates.get("allow_duplicate", False)),
                exclude_id=contact.id,
            )
        if "full_name" in updates:
            if updates["full_name"] is None or not str(updates["full_name"]).strip():
                raise ValidationAppError("Contact full_name cannot be empty.")
            contact.full_name = str(updates["full_name"]).strip()
            changed["full_name"] = contact.full_name
        if "email" in updates:
            contact.email = next_email
            changed["email"] = bool(next_email)
        if "phone" in updates:
            contact.phone = next_phone
            changed["phone"] = bool(next_phone)
        if "title" in updates:
            contact.title = updates["title"].strip() if updates["title"] else None
            changed["title"] = contact.title
        if changed:
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="crm.contact_updated",
                target_type="contact",
                target_id=str(contact.id),
                correlation_id=actor.correlation_id,
                metadata={"fields": sorted(changed.keys())},
            )
            session.commit()
        return contact

    # --- Lead CRUD ---

    def create_lead(
        self,
        session: Session,
        *,
        actor: ActorContext,
        full_name: str,
        company_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        source: str | None = None,
        status: str = "new",
        owner_membership_id: uuid.UUID | None = None,
        org_unit_id: uuid.UUID | None = None,
        custom_fields: dict[str, Any] | None = None,
        allow_duplicate: bool = False,
    ) -> Lead:
        norm_email = _norm_email(email)
        norm_phone = _norm_phone(phone)
        self._enforce_duplicate_guard(
            session,
            actor=actor,
            entity_type="lead",
            email=norm_email,
            phone=norm_phone,
            allow_duplicate=allow_duplicate,
        )
        owner_id, unit_id = self._validate_owner_and_unit(
            session, actor=actor, owner_membership_id=owner_membership_id, org_unit_id=org_unit_id
        )
        validated_cf = self._validate_custom_fields(
            session, organization_id=actor.organization_id, entity_type="lead", values=custom_fields
        )
        lead = Lead(
            organization_id=actor.organization_id,
            full_name=full_name.strip(),
            company_name=company_name.strip() if company_name else None,
            email=norm_email,
            phone=norm_phone,
            source=source.strip() if source else None,
            status=status.strip().lower(),
            owner_membership_id=owner_id,
            org_unit_id=unit_id,
            custom_fields_json=validated_cf,
        )
        session.add(lead)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.lead_created",
            target_type="lead",
            target_id=str(lead.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return lead

    def list_leads(
        self,
        session: Session,
        *,
        actor: ActorContext,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[Lead]:
        base = TenantQueryGuard.select_for_org(Lead, actor.organization_id)
        if not include_archived:
            base = base.where(Lead.archived_at.is_(None))
        stmt = self._apply_scope(session, actor, base, Lead)
        return list(
            session.scalars(stmt.order_by(Lead.created_at.desc()).offset(offset).limit(limit)).all()
        )

    def update_lead(
        self,
        session: Session,
        *,
        actor: ActorContext,
        lead_id: uuid.UUID,
        updates: dict[str, Any],
    ) -> Lead:
        lead = self._get_entity_or_404(
            session, actor=actor, entity_type="lead", entity_id=lead_id, include_archived=True
        )
        changed = self._apply_patch_common_fields(
            session, actor=actor, entity_type="lead", record=lead, updates=updates
        )
        next_email = _norm_email(updates["email"]) if "email" in updates else lead.email
        next_phone = _norm_phone(updates["phone"]) if "phone" in updates else lead.phone
        if "email" in updates or "phone" in updates:
            self._enforce_duplicate_guard(
                session,
                actor=actor,
                entity_type="lead",
                email=next_email,
                phone=next_phone,
                allow_duplicate=bool(updates.get("allow_duplicate", False)),
                exclude_id=lead.id,
            )
        if "full_name" in updates:
            if updates["full_name"] is None or not str(updates["full_name"]).strip():
                raise ValidationAppError("Lead full_name cannot be empty.")
            lead.full_name = str(updates["full_name"]).strip()
            changed["full_name"] = lead.full_name
        if "company_name" in updates:
            lead.company_name = updates["company_name"].strip() if updates["company_name"] else None
            changed["company_name"] = lead.company_name
        if "email" in updates:
            lead.email = next_email
            changed["email"] = bool(next_email)
        if "phone" in updates:
            lead.phone = next_phone
            changed["phone"] = bool(next_phone)
        if "source" in updates:
            lead.source = updates["source"].strip() if updates["source"] else None
            changed["source"] = lead.source
        if "status" in updates:
            if updates["status"] is None or not str(updates["status"]).strip():
                raise ValidationAppError("Lead status cannot be empty.")
            lead.status = str(updates["status"]).strip().lower()
            changed["status"] = lead.status
        if changed:
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="crm.lead_updated",
                target_type="lead",
                target_id=str(lead.id),
                correlation_id=actor.correlation_id,
                metadata={"fields": sorted(changed.keys())},
            )
            session.commit()
        return lead

    # --- Opportunity CRUD & Stage Transitions ---

    def create_opportunity(
        self,
        session: Session,
        *,
        actor: ActorContext,
        title: str,
        account_id: uuid.UUID | None = None,
        primary_contact_id: uuid.UUID | None = None,
        pipeline_id: uuid.UUID | None = None,
        stage_id: uuid.UUID | None = None,
        amount: Decimal | None = None,
        currency: str | None = None,
        expected_close_date: date | None = None,
        owner_membership_id: uuid.UUID | None = None,
        org_unit_id: uuid.UUID | None = None,
        custom_fields: dict[str, Any] | None = None,
    ) -> Opportunity:
        if account_id is not None:
            self._get_entity_or_404(
                session, actor=actor, entity_type="account", entity_id=account_id
            )
        if primary_contact_id is not None:
            self._get_entity_or_404(
                session, actor=actor, entity_type="contact", entity_id=primary_contact_id
            )

        pipeline: Pipeline
        if pipeline_id is not None:
            pipeline = session.scalar(
                TenantQueryGuard.select_for_org(Pipeline, actor.organization_id)
                .options(selectinload(Pipeline.stages))
                .where(Pipeline.id == pipeline_id)
            )  # type: ignore[assignment]
            if pipeline is None:
                raise NotFoundError("Pipeline not found.")
        else:
            pipeline = self.ensure_default_pipeline(session, organization_id=actor.organization_id)

        stage: PipelineStage | None = None
        if stage_id is not None:
            stage = next((s for s in pipeline.stages if s.id == stage_id), None)
            if stage is None:
                raise ValidationAppError("Stage does not belong to the selected pipeline.")
        elif pipeline.stages:
            stage = pipeline.stages[0]
        if stage is None:
            raise ValidationAppError("Pipeline has no stages configured.")

        owner_id, unit_id = self._validate_owner_and_unit(
            session, actor=actor, owner_membership_id=owner_membership_id, org_unit_id=org_unit_id
        )
        validated_cf = self._validate_custom_fields(
            session,
            organization_id=actor.organization_id,
            entity_type="opportunity",
            values=custom_fields,
        )

        opp = Opportunity(
            organization_id=actor.organization_id,
            account_id=account_id,
            primary_contact_id=primary_contact_id,
            pipeline_id=pipeline.id,
            stage_id=stage.id,
            title=title.strip(),
            amount=amount,
            currency=currency.strip().upper() if currency else None,
            expected_close_date=expected_close_date,
            status="won" if stage.is_won else ("lost" if stage.is_lost else "open"),
            owner_membership_id=owner_id,
            org_unit_id=unit_id,
            custom_fields_json=validated_cf,
        )
        session.add(opp)
        session.flush()
        session.add(
            OpportunityStageHistory(
                organization_id=actor.organization_id,
                opportunity_id=opp.id,
                from_stage_id=None,
                to_stage_id=stage.id,
                changed_by_user_id=actor.user_id,
            )
        )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.opportunity_created",
            target_type="opportunity",
            target_id=str(opp.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return opp

    def list_opportunities(
        self,
        session: Session,
        *,
        actor: ActorContext,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[Opportunity]:
        base = TenantQueryGuard.select_for_org(Opportunity, actor.organization_id)
        if not include_archived:
            base = base.where(Opportunity.archived_at.is_(None))
        stmt = self._apply_scope(session, actor, base, Opportunity)
        return list(
            session.scalars(
                stmt.order_by(Opportunity.created_at.desc()).offset(offset).limit(limit)
            ).all()
        )

    def update_opportunity(
        self,
        session: Session,
        *,
        actor: ActorContext,
        opportunity_id: uuid.UUID,
        updates: dict[str, Any],
    ) -> Opportunity:
        opp = self._get_entity_or_404(
            session,
            actor=actor,
            entity_type="opportunity",
            entity_id=opportunity_id,
            include_archived=True,
        )
        changed = self._apply_patch_common_fields(
            session, actor=actor, entity_type="opportunity", record=opp, updates=updates
        )
        if "account_id" in updates:
            if updates["account_id"] is not None:
                self._get_entity_or_404(
                    session, actor=actor, entity_type="account", entity_id=updates["account_id"]
                )
            opp.account_id = updates["account_id"]
            changed["account_id"] = str(updates["account_id"]) if updates["account_id"] else None
        if "primary_contact_id" in updates:
            if updates["primary_contact_id"] is not None:
                self._get_entity_or_404(
                    session,
                    actor=actor,
                    entity_type="contact",
                    entity_id=updates["primary_contact_id"],
                )
            opp.primary_contact_id = updates["primary_contact_id"]
            changed["primary_contact_id"] = (
                str(updates["primary_contact_id"]) if updates["primary_contact_id"] else None
            )
        if "title" in updates:
            if updates["title"] is None or not str(updates["title"]).strip():
                raise ValidationAppError("Opportunity title cannot be empty.")
            opp.title = str(updates["title"]).strip()
            changed["title"] = opp.title
        if "amount" in updates:
            opp.amount = updates["amount"]
            changed["amount"] = str(opp.amount) if opp.amount is not None else None
        if "currency" in updates:
            opp.currency = updates["currency"].strip().upper() if updates["currency"] else None
            changed["currency"] = opp.currency
        if "expected_close_date" in updates:
            opp.expected_close_date = updates["expected_close_date"]
            changed["expected_close_date"] = (
                opp.expected_close_date.isoformat() if opp.expected_close_date else None
            )
        if changed:
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="crm.opportunity_updated",
                target_type="opportunity",
                target_id=str(opp.id),
                correlation_id=actor.correlation_id,
                metadata={"fields": sorted(changed.keys())},
            )
            session.commit()
        return opp

    def transition_opportunity_stage(
        self,
        session: Session,
        *,
        actor: ActorContext,
        opportunity_id: uuid.UUID,
        to_stage_id: uuid.UUID,
        lost_reason: str | None = None,
    ) -> Opportunity:
        opp = self._get_entity_or_404(
            session, actor=actor, entity_type="opportunity", entity_id=opportunity_id
        )
        target_stage = TenantQueryGuard.get_for_org_or_404(
            session,
            PipelineStage,
            actor.organization_id,
            to_stage_id,
            resource_name="Pipeline stage",
        )
        if target_stage.pipeline_id != opp.pipeline_id:
            raise ValidationAppError("Target stage belongs to a different pipeline.")

        if target_stage.requires_lost_reason and not (lost_reason and lost_reason.strip()):
            raise ValidationAppError("A lost reason is required for this stage.")

        for req_field in target_stage.required_fields_json:
            if req_field.startswith("custom:"):
                cf_key = req_field.split(":", 1)[1]
                if opp.custom_fields_json.get(cf_key) in (None, ""):
                    raise ValidationAppError(f"Field '{cf_key}' is required before moving to '{target_stage.name}'.")
            else:
                if getattr(opp, req_field, None) in (None, ""):
                    raise ValidationAppError(
                        f"Field '{req_field}' is required before moving to '{target_stage.name}'."
                    )

        old_stage_id = opp.stage_id
        opp.stage_id = target_stage.id
        opp.status = "won" if target_stage.is_won else ("lost" if target_stage.is_lost else "open")
        if target_stage.is_lost:
            opp.lost_reason = lost_reason.strip() if lost_reason else None
        else:
            opp.lost_reason = None

        session.add(
            OpportunityStageHistory(
                organization_id=actor.organization_id,
                opportunity_id=opp.id,
                from_stage_id=old_stage_id,
                to_stage_id=target_stage.id,
                changed_by_user_id=actor.user_id,
                lost_reason=opp.lost_reason,
            )
        )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.opportunity_stage_changed",
            target_type="opportunity",
            target_id=str(opp.id),
            correlation_id=actor.correlation_id,
            metadata={
                "from_stage_id": str(old_stage_id),
                "to_stage_id": str(target_stage.id),
                "status": opp.status,
            },
        )
        session.commit()
        return opp

    # --- Activities & Tasks ---

    def create_activity(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
        activity_type: str,
        subject: str,
        body: str | None = None,
        occurred_at: datetime | None = None,
    ) -> Activity:
        if entity_type not in _VALID_ACTIVITY_ENTITY_TYPES:
            raise ValidationAppError(f"Unsupported activity entity_type: {entity_type}.")
        if activity_type not in _VALID_ACTIVITY_TYPES:
            raise ValidationAppError(f"Unsupported activity_type: {activity_type}.")
        self._get_entity_or_404(
            session, actor=actor, entity_type=entity_type, entity_id=entity_id
        )
        activity = Activity(
            organization_id=actor.organization_id,
            entity_type=entity_type,
            entity_id=entity_id,
            activity_type=activity_type,
            subject=subject.strip(),
            body=body.strip() if body else None,
            occurred_at=occurred_at or datetime.now(timezone.utc),
            actor_user_id=actor.user_id,
            owner_membership_id=actor.membership_id,
        )
        session.add(activity)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.activity_created",
            target_type="activity",
            target_id=str(activity.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return activity

    def list_activities(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
        activity_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Activity]:
        """List scoped CRM activities (calls, meetings, emails, notes, visits)."""
        if entity_type is not None and entity_type not in _VALID_ACTIVITY_ENTITY_TYPES:
            raise ValidationAppError(f"Unsupported activity entity_type: {entity_type}.")
        if activity_type is not None and activity_type not in _VALID_ACTIVITY_TYPES:
            raise ValidationAppError(f"Unsupported activity_type: {activity_type}.")
        if entity_type is not None and entity_id is not None:
            self._get_entity_or_404(
                session, actor=actor, entity_type=entity_type, entity_id=entity_id
            )

        base = TenantQueryGuard.select_for_org(Activity, actor.organization_id)
        if entity_type is not None:
            base = base.where(Activity.entity_type == entity_type)
        if entity_id is not None:
            base = base.where(Activity.entity_id == entity_id)
        if activity_type is not None:
            base = base.where(Activity.activity_type == activity_type)
        stmt = self._apply_scope(session, actor, base, Activity)
        return list(
            session.scalars(stmt.order_by(Activity.occurred_at.desc()).offset(offset).limit(limit)).all()
        )

    def create_task(
        self,
        session: Session,
        *,
        actor: ActorContext,
        title: str,
        description: str | None = None,
        due_at: datetime | None = None,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
        owner_membership_id: uuid.UUID | None = None,
        org_unit_id: uuid.UUID | None = None,
    ) -> Task:
        if entity_type is not None or entity_id is not None:
            if not (entity_type and entity_id):
                raise ValidationAppError("Both entity_type and entity_id must be provided together.")
            self._get_entity_or_404(
                session, actor=actor, entity_type=entity_type, entity_id=entity_id
            )
        owner_id, unit_id = self._validate_owner_and_unit(
            session, actor=actor, owner_membership_id=owner_membership_id, org_unit_id=org_unit_id
        )
        task = Task(
            organization_id=actor.organization_id,
            entity_type=entity_type,
            entity_id=entity_id,
            title=title.strip(),
            description=description.strip() if description else None,
            status="pending",
            due_at=due_at,
            owner_membership_id=owner_id,
            org_unit_id=unit_id,
            source="manual",
        )
        session.add(task)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.task_created",
            target_type="task",
            target_id=str(task.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return task

    def list_tasks(
        self, session: Session, *, actor: ActorContext, limit: int = 50, offset: int = 0
    ) -> list[Task]:
        stmt = self._apply_scope(
            session,
            actor,
            TenantQueryGuard.select_for_org(Task, actor.organization_id),
            Task,
        )
        return list(
            session.scalars(stmt.order_by(Task.created_at.desc()).offset(offset).limit(limit)).all()
        )

    def update_task_status(
        self, session: Session, *, actor: ActorContext, task_id: uuid.UUID, status: str
    ) -> Task:
        if status not in _VALID_TASK_STATUSES:
            raise ValidationAppError(f"Unsupported task status: {status}.")
        task = TenantQueryGuard.get_for_org_or_404(
            session, Task, actor.organization_id, task_id, resource_name="Task"
        )
        self._assert_visible(session, actor, task)
        task.status = status
        task.completed_at = datetime.now(timezone.utc) if status == "completed" else None
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.task_updated",
            target_type="task",
            target_id=str(task.id),
            correlation_id=actor.correlation_id,
            metadata={"status": status},
        )
        session.commit()
        return task

    # --- Duplicate Merge with Lineage Preservation (CRM-003 / CRM-015 -> P0) ---

    def merge_records(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
    ) -> MergeLineage:
        if entity_type not in {"account", "contact", "lead"}:
            raise ValidationAppError("Merge is supported for account, contact, and lead records.")
        if source_id == target_id:
            raise ValidationAppError("Cannot merge a record into itself.")

        source = self._get_entity_or_404(
            session, actor=actor, entity_type=entity_type, entity_id=source_id
        )
        target = self._get_entity_or_404(
            session, actor=actor, entity_type=entity_type, entity_id=target_id
        )
        if getattr(source, "merged_into_id", None) is not None:
            raise ConflictError("Source record has already been merged.")
        if getattr(target, "merged_into_id", None) is not None:
            raise ConflictError("Target record has already been merged.")

        snapshot: dict[str, Any] = {
            "id": str(source.id),
            "email": getattr(source, "email", None),
            "phone": getattr(source, "phone", None),
            "custom_fields_json": getattr(source, "custom_fields_json", {}),
        }
        if entity_type == "account":
            snapshot["name"] = source.name
            for field in ("industry", "website", "phone", "email"):
                if getattr(target, field) in (None, "") and getattr(source, field):
                    setattr(target, field, getattr(source, field))
            session.execute(
                update(Contact)
                .where(Contact.organization_id == actor.organization_id, Contact.account_id == source.id)
                .values(account_id=target.id)
            )
            session.execute(
                update(Opportunity)
                .where(
                    Opportunity.organization_id == actor.organization_id,
                    Opportunity.account_id == source.id,
                )
                .values(account_id=target.id)
            )
        elif entity_type == "contact":
            snapshot["full_name"] = source.full_name
            for field in ("email", "phone", "title", "account_id"):
                if getattr(target, field) in (None, "") and getattr(source, field):
                    setattr(target, field, getattr(source, field))
            session.execute(
                update(Opportunity)
                .where(
                    Opportunity.organization_id == actor.organization_id,
                    Opportunity.primary_contact_id == source.id,
                )
                .values(primary_contact_id=target.id)
            )
        elif entity_type == "lead":
            snapshot["full_name"] = source.full_name
            for field in ("company_name", "email", "phone", "source"):
                if getattr(target, field) in (None, "") and getattr(source, field):
                    setattr(target, field, getattr(source, field))

        merged_cf = dict(getattr(source, "custom_fields_json", {}) or {})
        merged_cf.update(getattr(target, "custom_fields_json", {}) or {})
        target.custom_fields_json = merged_cf

        # Re-link activities and tasks from source to target.
        session.execute(
            update(Activity)
            .where(
                Activity.organization_id == actor.organization_id,
                Activity.entity_type == entity_type,
                Activity.entity_id == source.id,
            )
            .values(entity_id=target.id)
        )
        session.execute(
            update(Task)
            .where(
                Task.organization_id == actor.organization_id,
                Task.entity_type == entity_type,
                Task.entity_id == source.id,
            )
            .values(entity_id=target.id)
        )

        source.merged_into_id = target.id
        source.archived_at = datetime.now(timezone.utc)

        lineage = MergeLineage(
            organization_id=actor.organization_id,
            entity_type=entity_type,
            source_record_id=source.id,
            target_record_id=target.id,
            merged_by_user_id=actor.user_id,
            snapshot_json=snapshot,
        )
        session.add(lineage)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="crm.records_merged",
            target_type=entity_type,
            target_id=str(target.id),
            correlation_id=actor.correlation_id,
            metadata={"source_id": str(source.id), "lineage_id": str(lineage.id)},
        )
        session.commit()
        return lineage

    # --- Chronological Customer Timeline ---

    def get_timeline(
        self,
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        self._get_entity_or_404(
            session, actor=actor, entity_type=entity_type, entity_id=entity_id
        )
        items: list[dict[str, Any]] = []

        for act in session.scalars(
            TenantQueryGuard.select_for_org(Activity, actor.organization_id).where(
                Activity.entity_type == entity_type,
                Activity.entity_id == entity_id,
            )
        ).all():
            items.append(
                {
                    "kind": "activity",
                    "id": str(act.id),
                    "summary": f"[{act.activity_type}] {act.subject}",
                    "timestamp": act.occurred_at.isoformat(),
                }
            )

        for task in session.scalars(
            TenantQueryGuard.select_for_org(Task, actor.organization_id).where(
                Task.entity_type == entity_type,
                Task.entity_id == entity_id,
            )
        ).all():
            items.append(
                {
                    "kind": "task",
                    "id": str(task.id),
                    "summary": f"[{task.status}] {task.title}",
                    "timestamp": task.created_at.isoformat(),
                }
            )

        if entity_type == "opportunity":
            for hist in session.scalars(
                TenantQueryGuard.select_for_org(OpportunityStageHistory, actor.organization_id).where(
                    OpportunityStageHistory.opportunity_id == entity_id
                )
            ).all():
                items.append(
                    {
                        "kind": "stage_change",
                        "id": str(hist.id),
                        "summary": f"Stage changed to {hist.to_stage_id}",
                        "timestamp": hist.changed_at.isoformat(),
                    }
                )

        items.sort(key=lambda item: item["timestamp"], reverse=True)
        return items

    # --- Tenant-Scoped & Scope-Filtered CRM Search (DEC-011) ---

    def search(
        self,
        session: Session,
        *,
        actor: ActorContext,
        query: str,
        limit: int = 20,
    ) -> dict[str, list[dict[str, Any]]]:
        term = query.strip()
        if not term:
            return {"accounts": [], "contacts": [], "leads": [], "opportunities": []}

        bounded = max(1, min(limit, 50))
        pattern = f"%{term}%"

        accounts_stmt = self._apply_scope(
            session,
            actor,
            TenantQueryGuard.select_for_org(Account, actor.organization_id).where(
                Account.archived_at.is_(None),
                or_(
                    Account.name.ilike(pattern),
                    Account.email.ilike(pattern),
                    Account.phone.ilike(pattern),
                ),
            ),
            Account,
        ).limit(bounded)

        contacts_stmt = self._apply_scope(
            session,
            actor,
            TenantQueryGuard.select_for_org(Contact, actor.organization_id).where(
                Contact.archived_at.is_(None),
                or_(
                    Contact.full_name.ilike(pattern),
                    Contact.email.ilike(pattern),
                    Contact.phone.ilike(pattern),
                ),
            ),
            Contact,
        ).limit(bounded)

        leads_stmt = self._apply_scope(
            session,
            actor,
            TenantQueryGuard.select_for_org(Lead, actor.organization_id).where(
                Lead.archived_at.is_(None),
                or_(
                    Lead.full_name.ilike(pattern),
                    Lead.company_name.ilike(pattern),
                    Lead.email.ilike(pattern),
                    Lead.phone.ilike(pattern),
                ),
            ),
            Lead,
        ).limit(bounded)

        opps_stmt = self._apply_scope(
            session,
            actor,
            TenantQueryGuard.select_for_org(Opportunity, actor.organization_id).where(
                Opportunity.archived_at.is_(None),
                Opportunity.title.ilike(pattern),
            ),
            Opportunity,
        ).limit(bounded)

        return {
            "accounts": [
                {"id": str(a.id), "name": a.name, "email": a.email, "phone": a.phone}
                for a in session.scalars(accounts_stmt).all()
            ],
            "contacts": [
                {"id": str(c.id), "full_name": c.full_name, "email": c.email, "phone": c.phone}
                for c in session.scalars(contacts_stmt).all()
            ],
            "leads": [
                {
                    "id": str(l.id),
                    "full_name": l.full_name,
                    "company_name": l.company_name,
                    "email": l.email,
                    "phone": l.phone,
                }
                for l in session.scalars(leads_stmt).all()
            ],
            "opportunities": [
                {"id": str(o.id), "title": o.title, "status": o.status}
                for o in session.scalars(opps_stmt).all()
            ],
        }
