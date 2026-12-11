"""Organization setup, hierarchy, custom RBAC, invitations, and bulk CSV import service."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timedelta, timezone

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.modules.audit.application.service import AuditService
from backend.modules.identity_access.application.service import AuthService
from backend.modules.identity_access.domain.models import (
    Organization,
    OrganizationMembership,
    Role,
    RolePermission,
    User,
)
from backend.modules.notifications.application.service import NotificationService
from backend.modules.organization.domain.models import (
    EmployeeImportJob,
    EmployeeImportRow,
    Invitation,
    OrgUnit,
    OrgUnitMember,
)
from backend.platform.authorization import SCOPE_RANK, assert_no_privilege_escalation
from backend.platform.config import Settings
from backend.platform.context import ActorContext
from backend.platform.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationAppError,
)
from backend.platform.persistence import TenantQueryGuard
from backend.platform.security import generate_refresh_token, hash_password, hash_refresh_token


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class OrganizationService:
    """Tenant-isolated organization, hierarchy, role, invitation, and CSV import operations."""

    def __init__(
        self,
        settings: Settings,
        auth_service: AuthService,
        notification_service: NotificationService,
    ) -> None:
        self._settings = settings
        self._auth_service = auth_service
        self._notification_service = notification_service

    # --- Organization profile & industry terminology ---

    def get_current_organization(self, session: Session, *, actor: ActorContext) -> Organization:
        org = session.get(Organization, actor.organization_id)
        if org is None:
            raise NotFoundError("Organization not found.")
        return org

    def update_current_organization(
        self,
        session: Session,
        *,
        actor: ActorContext,
        name: str | None = None,
        industry_type: str | None = None,
        terminology: dict[str, str] | None = None,
    ) -> Organization:
        org = self.get_current_organization(session, actor=actor)
        changes: dict[str, object] = {}
        if name is not None:
            org.name = name.strip()
            changes["name"] = org.name
        if industry_type is not None:
            org.industry_type = industry_type.strip() or None
            changes["industry_type"] = org.industry_type
        if terminology is not None:
            org.terminology_json = {
                str(k).strip(): str(v).strip()
                for k, v in terminology.items()
                if str(k).strip() and str(v).strip()
            }
            changes["terminology_keys"] = sorted(org.terminology_json.keys())

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="organization.updated",
            target_type="organization",
            target_id=str(org.id),
            correlation_id=actor.correlation_id,
            metadata=changes,
        )
        session.commit()
        return org

    # --- Hierarchy / OrgUnits ---

    def create_org_unit(
        self,
        session: Session,
        *,
        actor: ActorContext,
        name: str,
        unit_type: str = "team",
        parent_id: uuid.UUID | None = None,
    ) -> OrgUnit:
        if parent_id is not None:
            TenantQueryGuard.get_for_org_or_404(
                session,
                OrgUnit,
                actor.organization_id,
                parent_id,
                resource_name="Parent org unit",
            )
        clean_name = name.strip()
        existing = session.scalar(
            TenantQueryGuard.select_for_org(OrgUnit, actor.organization_id).where(
                OrgUnit.name == clean_name,
                OrgUnit.parent_id == parent_id,
            )
        )
        if existing is not None:
            raise ConflictError("An organizational unit with this name already exists under that parent.")

        unit = OrgUnit(
            organization_id=actor.organization_id,
            parent_id=parent_id,
            name=clean_name,
            unit_type=unit_type.strip().lower(),
            is_active=True,
        )
        session.add(unit)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="org_unit.created",
            target_type="org_unit",
            target_id=str(unit.id),
            correlation_id=actor.correlation_id,
            metadata={"name": unit.name, "unit_type": unit.unit_type},
        )
        session.commit()
        return unit

    def list_org_units(self, session: Session, *, actor: ActorContext) -> list[OrgUnit]:
        stmt = TenantQueryGuard.select_for_org(OrgUnit, actor.organization_id).order_by(OrgUnit.name)
        return list(session.scalars(stmt).all())

    def update_org_unit_parent(
        self,
        session: Session,
        *,
        actor: ActorContext,
        unit_id: uuid.UUID,
        new_parent_id: uuid.UUID | None,
        name: str | None = None,
    ) -> OrgUnit:
        unit = TenantQueryGuard.get_for_org_or_404(
            session, OrgUnit, actor.organization_id, unit_id, resource_name="Org unit"
        )
        if new_parent_id is not None:
            if new_parent_id == unit.id:
                raise ValidationAppError("An organizational unit cannot be its own parent.")
            TenantQueryGuard.get_for_org_or_404(
                session,
                OrgUnit,
                actor.organization_id,
                new_parent_id,
                resource_name="Parent org unit",
            )
            # Prevent cycles by walking upward from new_parent_id.
            all_units = {
                u.id: u.parent_id
                for u in session.scalars(
                    TenantQueryGuard.select_for_org(OrgUnit, actor.organization_id)
                ).all()
            }
            cursor: uuid.UUID | None = new_parent_id
            while cursor is not None:
                if cursor == unit.id:
                    raise ValidationAppError("Hierarchy update would create a cycle.")
                cursor = all_units.get(cursor)
            unit.parent_id = new_parent_id
        elif new_parent_id is None and name is None:
            unit.parent_id = None

        if name is not None:
            unit.name = name.strip()

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="org_unit.updated",
            target_type="org_unit",
            target_id=str(unit.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return unit

    def assign_member_to_unit(
        self,
        session: Session,
        *,
        actor: ActorContext,
        org_unit_id: uuid.UUID,
        membership_id: uuid.UUID,
        is_manager: bool = False,
    ) -> OrgUnitMember:
        TenantQueryGuard.get_for_org_or_404(
            session, OrgUnit, actor.organization_id, org_unit_id, resource_name="Org unit"
        )
        TenantQueryGuard.get_for_org_or_404(
            session,
            OrganizationMembership,
            actor.organization_id,
            membership_id,
            resource_name="Membership",
        )
        existing = session.scalar(
            TenantQueryGuard.select_for_org(OrgUnitMember, actor.organization_id).where(
                OrgUnitMember.org_unit_id == org_unit_id,
                OrgUnitMember.membership_id == membership_id,
            )
        )
        if existing is not None:
            existing.is_manager = is_manager
            link = existing
        else:
            link = OrgUnitMember(
                organization_id=actor.organization_id,
                org_unit_id=org_unit_id,
                membership_id=membership_id,
                is_manager=is_manager,
            )
            session.add(link)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="org_unit_member.assigned",
            target_type="org_unit_member",
            target_id=str(link.id),
            correlation_id=actor.correlation_id,
            metadata={
                "org_unit_id": str(org_unit_id),
                "membership_id": str(membership_id),
                "is_manager": is_manager,
            },
        )
        session.commit()
        return link

    @staticmethod
    def get_visible_unit_ids(
        session: Session, *, organization_id: uuid.UUID, membership_id: uuid.UUID
    ) -> set[uuid.UUID]:
        """Return org unit IDs and descendant subtree IDs where membership belongs."""
        direct_units = set(
            session.scalars(
                select(OrgUnitMember.org_unit_id).where(
                    OrgUnitMember.organization_id == organization_id,
                    OrgUnitMember.membership_id == membership_id,
                )
            ).all()
        )
        if not direct_units:
            return set()

        children_by_parent: dict[uuid.UUID | None, list[uuid.UUID]] = {}
        for unit in session.scalars(
            TenantQueryGuard.select_for_org(OrgUnit, organization_id).where(OrgUnit.is_active.is_(True))
        ).all():
            children_by_parent.setdefault(unit.parent_id, []).append(unit.id)

        visited: set[uuid.UUID] = set()
        stack = list(direct_units)
        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            stack.extend(children_by_parent.get(current, []))
        return visited

    # --- Custom Roles & Memberships (with privilege-escalation & session invalidation) ---

    def list_roles(self, session: Session, *, actor: ActorContext) -> list[Role]:
        stmt = (
            TenantQueryGuard.select_for_org(Role, actor.organization_id)
            .options(selectinload(Role.permissions))
            .order_by(Role.name)
        )
        return list(session.scalars(stmt).all())

    def create_custom_role(
        self,
        session: Session,
        *,
        actor: ActorContext,
        name: str,
        scope: str,
        permissions: list[str],
    ) -> Role:
        assert_no_privilege_escalation(
            actor, target_permissions=permissions, target_scope=scope
        )
        clean_name = name.strip()
        existing = session.scalar(
            TenantQueryGuard.select_for_org(Role, actor.organization_id).where(Role.name == clean_name)
        )
        if existing is not None:
            raise ConflictError("A role with this name already exists in the organization.")

        role = Role(
            organization_id=actor.organization_id,
            name=clean_name,
            scope=scope,
            is_system=False,
        )
        session.add(role)
        session.flush()
        for perm in sorted(set(permissions)):
            session.add(
                RolePermission(
                    organization_id=actor.organization_id,
                    role_id=role.id,
                    permission=perm,
                )
            )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="role.created",
            target_type="role",
            target_id=str(role.id),
            correlation_id=actor.correlation_id,
            metadata={"name": role.name, "scope": role.scope, "permissions": sorted(set(permissions))},
        )
        session.commit()
        return session.scalar(
            TenantQueryGuard.select_for_org(Role, actor.organization_id)
            .options(selectinload(Role.permissions))
            .where(Role.id == role.id)
        )  # type: ignore[return-value]

    def list_memberships(
        self, session: Session, *, actor: ActorContext
    ) -> list[OrganizationMembership]:
        stmt = (
            TenantQueryGuard.select_for_org(OrganizationMembership, actor.organization_id)
            .options(
                selectinload(OrganizationMembership.user),
                selectinload(OrganizationMembership.role),
            )
            .order_by(OrganizationMembership.created_at)
        )
        return list(session.scalars(stmt).all())

    def update_membership(
        self,
        session: Session,
        *,
        actor: ActorContext,
        membership_id: uuid.UUID,
        role_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> OrganizationMembership:
        membership = session.scalar(
            TenantQueryGuard.select_for_org(OrganizationMembership, actor.organization_id)
            .options(
                selectinload(OrganizationMembership.user),
                selectinload(OrganizationMembership.role).selectinload(Role.permissions),
            )
            .where(OrganizationMembership.id == membership_id)
        )
        if membership is None:
            raise NotFoundError("Membership not found.")

        old_perms = {p.permission for p in membership.role.permissions}
        old_scope = membership.role.scope
        revoke_sessions = False

        if role_id is not None and role_id != membership.role_id:
            target_role = session.scalar(
                TenantQueryGuard.select_for_org(Role, actor.organization_id)
                .options(selectinload(Role.permissions))
                .where(Role.id == role_id)
            )
            if target_role is None:
                raise NotFoundError("Role not found.")
            target_perms = [p.permission for p in target_role.permissions]
            assert_no_privilege_escalation(
                actor, target_permissions=target_perms, target_scope=target_role.scope
            )
            if (old_perms - set(target_perms)) or (
                SCOPE_RANK.get(target_role.scope, 0) < SCOPE_RANK.get(old_scope, 0)
            ):
                revoke_sessions = True
            membership.role_id = target_role.id

        if status is not None:
            if status not in {"active", "suspended", "deactivated"}:
                raise ValidationAppError("Invalid membership status.")
            if membership.id == actor.membership_id and status != "active":
                raise ValidationAppError("You cannot suspend or deactivate your own active membership.")
            if status != "active":
                revoke_sessions = True
            membership.status = status

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="membership.updated",
            target_type="organization_membership",
            target_id=str(membership.id),
            correlation_id=actor.correlation_id,
            metadata={"role_id": str(membership.role_id), "status": membership.status},
        )
        if revoke_sessions:
            self._auth_service.revoke_all_user_sessions(
                session,
                user=membership.user,
                reason="membership_or_privilege_updated",
                organization_id=actor.organization_id,
                correlation_id=actor.correlation_id,
            )
        else:
            session.commit()

        return session.scalar(
            TenantQueryGuard.select_for_org(OrganizationMembership, actor.organization_id)
            .options(
                selectinload(OrganizationMembership.user),
                selectinload(OrganizationMembership.role),
            )
            .where(OrganizationMembership.id == membership.id)
        )  # type: ignore[return-value]

    # --- Invitations ---

    def create_invitation(
        self,
        session: Session,
        *,
        actor: ActorContext,
        email: str,
        full_name: str,
        role_id: uuid.UUID,
        org_unit_id: uuid.UUID | None = None,
        expires_in_days: int = 7,
    ) -> tuple[Invitation, str]:
        normalized_email = email.strip().lower()
        role = session.scalar(
            TenantQueryGuard.select_for_org(Role, actor.organization_id)
            .options(selectinload(Role.permissions))
            .where(Role.id == role_id)
        )
        if role is None:
            raise NotFoundError("Role not found.")
        assert_no_privilege_escalation(
            actor,
            target_permissions=[p.permission for p in role.permissions],
            target_scope=role.scope,
        )
        if org_unit_id is not None:
            TenantQueryGuard.get_for_org_or_404(
                session, OrgUnit, actor.organization_id, org_unit_id, resource_name="Org unit"
            )

        existing_member = session.scalar(
            TenantQueryGuard.select_for_org(OrganizationMembership, actor.organization_id)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(User.email == normalized_email, OrganizationMembership.status == "active")
        )
        if existing_member is not None:
            raise ConflictError("User is already an active member of this organization.")

        existing_pending = session.scalar(
            TenantQueryGuard.select_for_org(Invitation, actor.organization_id).where(
                Invitation.email == normalized_email,
                Invitation.status == "pending",
            )
        )
        if existing_pending is not None:
            raise ConflictError("A pending invitation already exists for this email.")

        invitation, raw_token = self._create_invitation_record(
            session,
            organization_id=actor.organization_id,
            invited_by_user_id=actor.user_id,
            email=normalized_email,
            full_name=full_name.strip(),
            role_id=role.id,
            org_unit_id=org_unit_id,
            expires_in_days=expires_in_days,
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return invitation, raw_token

    def list_invitations(self, session: Session, *, actor: ActorContext) -> list[Invitation]:
        stmt = TenantQueryGuard.select_for_org(Invitation, actor.organization_id).order_by(
            Invitation.created_at.desc()
        )
        return list(session.scalars(stmt).all())

    def revoke_invitation(
        self, session: Session, *, actor: ActorContext, invitation_id: uuid.UUID
    ) -> Invitation:
        invitation = TenantQueryGuard.get_for_org_or_404(
            session, Invitation, actor.organization_id, invitation_id, resource_name="Invitation"
        )
        if invitation.status != "pending":
            raise ConflictError(f"Cannot revoke invitation in '{invitation.status}' state.")
        invitation.status = "revoked"
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="invitation.revoked",
            target_type="invitation",
            target_id=str(invitation.id),
            correlation_id=actor.correlation_id,
        )
        session.commit()
        return invitation

    def accept_invitation(
        self,
        session: Session,
        *,
        raw_token: str,
        full_name: str | None = None,
        password: str | None = None,
        correlation_id: str | None = None,
    ) -> OrganizationMembership:
        token_digest = hash_refresh_token(raw_token)
        invitation = session.scalar(
            select(Invitation).where(Invitation.token_hash == token_digest)
        )
        if invitation is None:
            raise NotFoundError("Invalid invitation token.")
        if invitation.status != "pending":
            raise ConflictError(f"Invitation is already '{invitation.status}'.")

        now = datetime.now(timezone.utc)
        if _ensure_utc(invitation.expires_at) <= now:
            invitation.status = "expired"
            session.commit()
            raise ConflictError("Invitation has expired.")

        user = session.scalar(select(User).where(User.email == invitation.email))
        if user is None:
            if not password:
                raise ValidationAppError("Password is required to create a new account.")
            try:
                digest = hash_password(password)
            except ValueError as exc:
                raise ValidationAppError(str(exc)) from exc
            user = User(
                email=invitation.email,
                full_name=(full_name or invitation.full_name).strip(),
                password_hash=digest,
                is_active=True,
                auth_epoch=1,
            )
            session.add(user)
            session.flush()
        elif not user.is_active:
            raise AuthorizationError("User account is deactivated.")

        existing_mem = session.scalar(
            TenantQueryGuard.select_for_org(
                OrganizationMembership, invitation.organization_id
            ).where(OrganizationMembership.user_id == user.id)
        )
        if existing_mem is not None:
            existing_mem.role_id = invitation.role_id
            existing_mem.status = "active"
            membership = existing_mem
        else:
            membership = OrganizationMembership(
                organization_id=invitation.organization_id,
                user_id=user.id,
                role_id=invitation.role_id,
                status="active",
            )
            session.add(membership)
            session.flush()

        if invitation.org_unit_id is not None:
            existing_unit_mem = session.scalar(
                TenantQueryGuard.select_for_org(
                    OrgUnitMember, invitation.organization_id
                ).where(
                    OrgUnitMember.org_unit_id == invitation.org_unit_id,
                    OrgUnitMember.membership_id == membership.id,
                )
            )
            if existing_unit_mem is None:
                session.add(
                    OrgUnitMember(
                        organization_id=invitation.organization_id,
                        org_unit_id=invitation.org_unit_id,
                        membership_id=membership.id,
                        is_manager=False,
                    )
                )

        invitation.status = "completed"
        invitation.accepted_at = now
        AuditService.record(
            session,
            organization_id=invitation.organization_id,
            actor_user_id=user.id,
            action="invitation.accepted",
            target_type="invitation",
            target_id=str(invitation.id),
            correlation_id=correlation_id,
            metadata={"membership_id": str(membership.id)},
        )
        session.commit()
        return membership

    # --- Bulk Employee CSV Onboarding (PRD ADM-003 / SRS ORG-010 -> P0) ---

    def preview_employee_csv(
        self,
        session: Session,
        *,
        actor: ActorContext,
        csv_content: str,
    ) -> EmployeeImportJob:
        """Parse and validate employee CSV rows before committing any memberships/invites."""
        if not csv_content.strip():
            raise ValidationAppError("CSV content cannot be empty.")
        reader = csv.DictReader(io.StringIO(csv_content))
        if not reader.fieldnames:
            raise ValidationAppError("CSV header row is required.")
        headers = {h.strip().lower() for h in reader.fieldnames if h}
        required_cols = {"email", "full_name", "role_name"}
        missing = required_cols - headers
        if missing:
            raise ValidationAppError(
                f"CSV missing required columns: {', '.join(sorted(missing))}."
            )

        roles_by_name = {
            r.name.lower(): r
            for r in session.scalars(
                TenantQueryGuard.select_for_org(Role, actor.organization_id).options(
                    selectinload(Role.permissions)
                )
            ).all()
        }
        units_by_name = {
            u.name.lower(): u
            for u in session.scalars(
                TenantQueryGuard.select_for_org(OrgUnit, actor.organization_id)
            ).all()
        }
        existing_emails = {
            email.lower()
            for email in session.scalars(
                select(User.email)
                .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
                .where(
                    OrganizationMembership.organization_id == actor.organization_id,
                    OrganizationMembership.status == "active",
                )
            ).all()
        }
        pending_invite_emails = {
            email.lower()
            for email in session.scalars(
                select(Invitation.email).where(
                    Invitation.organization_id == actor.organization_id,
                    Invitation.status == "pending",
                )
            ).all()
        }

        job = EmployeeImportJob(
            organization_id=actor.organization_id,
            created_by_user_id=actor.user_id,
            status="previewed",
        )
        session.add(job)
        session.flush()

        seen_in_csv: set[str] = set()
        valid_count = 0
        invalid_count = 0
        row_count = 0

        for idx, raw_row in enumerate(reader, start=1):
            row_count += 1
            norm = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
            raw_email = norm.get("email", "").lower()
            full_name = norm.get("full_name", "")
            role_name = norm.get("role_name", "")
            org_unit_name = norm.get("org_unit_name") or None

            error = self._validate_import_row(
                actor=actor,
                email=raw_email,
                full_name=full_name,
                role_name=role_name,
                org_unit_name=org_unit_name,
                roles_by_name=roles_by_name,
                units_by_name=units_by_name,
                existing_emails=existing_emails,
                pending_invite_emails=pending_invite_emails,
                seen_in_csv=seen_in_csv,
            )
            if error:
                invalid_count += 1
                row_status = "invalid"
            else:
                valid_count += 1
                row_status = "valid"
                seen_in_csv.add(raw_email)

            session.add(
                EmployeeImportRow(
                    organization_id=actor.organization_id,
                    job_id=job.id,
                    row_number=idx,
                    email=raw_email,
                    full_name=full_name,
                    role_name=role_name,
                    org_unit_name=org_unit_name,
                    status=row_status,
                    error_message=error,
                )
            )

        job.total_rows = row_count
        job.valid_rows = valid_count
        job.invalid_rows = invalid_count
        session.commit()
        return self.get_import_job(session, actor=actor, job_id=job.id)

    def commit_employee_import(
        self,
        session: Session,
        *,
        actor: ActorContext,
        job_id: uuid.UUID,
    ) -> EmployeeImportJob:
        """Commit valid rows of a previewed CSV import into invitations, skipping invalid rows."""
        job = self.get_import_job(session, actor=actor, job_id=job_id)
        if job.status == "committed":
            return job

        roles_by_name = {
            r.name.lower(): r
            for r in session.scalars(
                TenantQueryGuard.select_for_org(Role, actor.organization_id).options(
                    selectinload(Role.permissions)
                )
            ).all()
        }
        units_by_name = {
            u.name.lower(): u
            for u in session.scalars(
                TenantQueryGuard.select_for_org(OrgUnit, actor.organization_id)
            ).all()
        }

        committed = 0
        skipped = 0
        for row in job.rows:
            if row.status != "valid":
                row.status = "skipped"
                skipped += 1
                continue
            role = roles_by_name.get(row.role_name.lower())
            if role is None:
                row.status = "skipped"
                row.error_message = "Role no longer exists."
                skipped += 1
                continue
            try:
                assert_no_privilege_escalation(
                    actor,
                    target_permissions=[p.permission for p in role.permissions],
                    target_scope=role.scope,
                )
            except (AuthorizationError, ValidationAppError) as exc:
                row.status = "skipped"
                row.error_message = exc.message
                skipped += 1
                continue

            unit = units_by_name.get(row.org_unit_name.lower()) if row.org_unit_name else None
            invitation, _ = self._create_invitation_record(
                session,
                organization_id=actor.organization_id,
                invited_by_user_id=actor.user_id,
                email=row.email,
                full_name=row.full_name,
                role_id=role.id,
                org_unit_id=unit.id if unit else None,
                expires_in_days=7,
                correlation_id=actor.correlation_id,
            )
            row.status = "committed"
            row.invitation_id = invitation.id
            committed += 1

        job.committed_rows = committed
        job.skipped_rows = skipped
        job.status = "committed"
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="employee_import.committed",
            target_type="employee_import_job",
            target_id=str(job.id),
            correlation_id=actor.correlation_id,
            metadata={"committed_rows": committed, "skipped_rows": skipped},
        )
        session.commit()
        return self.get_import_job(session, actor=actor, job_id=job.id)

    def get_import_job(
        self, session: Session, *, actor: ActorContext, job_id: uuid.UUID
    ) -> EmployeeImportJob:
        job = session.scalar(
            TenantQueryGuard.select_for_org(EmployeeImportJob, actor.organization_id)
            .options(selectinload(EmployeeImportJob.rows))
            .where(EmployeeImportJob.id == job_id)
        )
        if job is None:
            raise NotFoundError("Employee import job not found.")
        return job

    def _validate_import_row(
        self,
        *,
        actor: ActorContext,
        email: str,
        full_name: str,
        role_name: str,
        org_unit_name: str | None,
        roles_by_name: dict[str, Role],
        units_by_name: dict[str, OrgUnit],
        existing_emails: set[str],
        pending_invite_emails: set[str],
        seen_in_csv: set[str],
    ) -> str | None:
        if not email:
            return "Email is required."
        try:
            validate_email(email, check_deliverability=False)
        except EmailNotValidError as exc:
            return f"Invalid email: {exc}"
        if not full_name:
            return "Full name is required."
        if email in seen_in_csv:
            return "Duplicate email within CSV."
        if email in existing_emails:
            return "User is already an active organization member."
        if email in pending_invite_emails:
            return "Pending invitation already exists."

        role = roles_by_name.get(role_name.lower())
        if role is None:
            return f"Unknown role: {role_name or '(empty)'}."
        try:
            assert_no_privilege_escalation(
                actor,
                target_permissions=[p.permission for p in role.permissions],
                target_scope=role.scope,
            )
        except (AuthorizationError, ValidationAppError) as exc:
            return exc.message

        if org_unit_name and org_unit_name.lower() not in units_by_name:
            return f"Unknown org unit: {org_unit_name}."
        return None

    def _create_invitation_record(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        invited_by_user_id: uuid.UUID,
        email: str,
        full_name: str,
        role_id: uuid.UUID,
        org_unit_id: uuid.UUID | None,
        expires_in_days: int,
        correlation_id: str | None,
    ) -> tuple[Invitation, str]:
        raw_token = generate_refresh_token()
        invitation = Invitation(
            organization_id=organization_id,
            email=email,
            full_name=full_name,
            role_id=role_id,
            org_unit_id=org_unit_id,
            invited_by_user_id=invited_by_user_id,
            token_hash=hash_refresh_token(raw_token),
            status="pending",
            expires_at=datetime.now(timezone.utc) + timedelta(days=expires_in_days),
        )
        session.add(invitation)
        session.flush()

        org = session.get(Organization, organization_id)
        org_label = org.name if org else "CallSync"
        invite_url = f"{self._settings.web_app_url.rstrip('/')}/invitation?token={raw_token}"
        self._notification_service.send_transactional_email(
            session,
            organization_id=organization_id,
            template_key="organization_invitation",
            recipient_email=email,
            recipient_name=full_name,
            subject=f"You are invited to join {org_label} on CallSync",
            html_body=f"<p>Hello {full_name},</p><p>You were invited to {org_label}. Accept here: <a href='{invite_url}'>Accept Invitation</a></p>",
            text_body=f"Hello {full_name}, you were invited to {org_label}. Accept here: {invite_url}",
            idempotency_key=f"invite:{invitation.id}",
        )
        AuditService.record(
            session,
            organization_id=organization_id,
            actor_user_id=invited_by_user_id,
            action="invitation.created",
            target_type="invitation",
            target_id=str(invitation.id),
            correlation_id=correlation_id,
            metadata={"email": email, "role_id": str(role_id)},
        )
        return invitation, raw_token
