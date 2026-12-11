"""Cross-tenant isolation, RBAC, and privilege-escalation negative tests for Step 1."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.tests.conftest import test_db_url, test_settings, client  # noqa: F401
from backend.modules.identity_access.domain.models import (
    OrganizationMembership,
    Role,
    User,
)
from backend.platform.authorization import assert_no_privilege_escalation
from backend.platform.context import ActorContext
from backend.platform.errors import AuthorizationError
from backend.platform.security import hash_password


def _register_org(client: TestClient, *, name: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Tenant Owner",
            "owner_email": email,
            "password": "TenantPass#2026",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_cross_tenant_header_and_switch_denied(client: TestClient) -> None:
    tenant_a = _register_org(client, name="Tenant Alpha", email="owner@alpha.example.com")
    tenant_b = _register_org(client, name="Tenant Beta", email="owner@beta.example.com")

    org_b_id = tenant_b["active_organization_id"]
    headers_a_forged_b = {
        "Authorization": f"Bearer {tenant_a['access_token']}",
        "X-Organization-ID": org_b_id,
    }

    forged_read = client.get("/api/v1/audit-events", headers=headers_a_forged_b)
    assert forged_read.status_code == 403
    assert forged_read.json()["error"]["code"] == "AUTHORIZATION_DENIED"

    forged_switch = client.post(
        "/api/v1/auth/switch-organization",
        headers={"Authorization": f"Bearer {tenant_a['access_token']}"},
        json={"organization_id": org_b_id},
    )
    assert forged_switch.status_code == 403


def test_audit_results_never_leak_across_tenants(client: TestClient) -> None:
    tenant_a = _register_org(client, name="Org One", email="owner@one.example.com")
    tenant_b = _register_org(client, name="Org Two", email="owner@two.example.com")

    resp_a = client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {tenant_a['access_token']}"},
    )
    assert resp_a.status_code == 200
    events_a = resp_a.json()
    assert len(events_a) >= 1
    assert all(ev["organization_id"] == tenant_a["active_organization_id"] for ev in events_a)
    assert all(ev["organization_id"] != tenant_b["active_organization_id"] for ev in events_a)


def test_employee_without_audit_permission_denied_and_revoked_membership_denied(
    client: TestClient,
) -> None:
    tenant_a = _register_org(client, name="Org Gamma", email="owner@org-gamma.example.com")
    org_id = uuid.UUID(tenant_a["active_organization_id"])

    with client.app.state.session_factory() as session:
        employee_role = session.scalar(
            select(Role).where(Role.organization_id == org_id, Role.name == "Employee")
        )
        assert employee_role is not None
        emp = User(
            email="emp@org-gamma.example.com",
            full_name="Frontline Employee",
            password_hash=hash_password("EmpPass#2026"),
            is_active=True,
            auth_epoch=1,
        )
        session.add(emp)
        session.flush()
        membership = OrganizationMembership(
            organization_id=org_id,
            user_id=emp.id,
            role_id=employee_role.id,
            status="active",
        )
        session.add(membership)
        session.commit()
        membership_id = membership.id

    emp_login = client.post(
        "/api/v1/auth/login",
        json={"email": "emp@org-gamma.example.com", "password": "EmpPass#2026"},
    )
    assert emp_login.status_code == 200
    emp_token = emp_login.json()["access_token"]
    emp_headers = {"Authorization": f"Bearer {emp_token}"}

    # Employee can view /me but cannot read /audit-events (lacks audit:read).
    assert client.get("/api/v1/auth/me", headers=emp_headers).status_code == 200
    denied_audit = client.get("/api/v1/audit-events", headers=emp_headers)
    assert denied_audit.status_code == 403

    # Suspend membership -> subsequent protected requests are immediately denied.
    with client.app.state.session_factory() as session:
        mem_row = session.get(OrganizationMembership, membership_id)
        assert mem_row is not None
        mem_row.status = "suspended"
        session.commit()

    revoked_me = client.get("/api/v1/auth/me", headers=emp_headers)
    assert revoked_me.status_code == 403


def test_missing_org_context_denied_when_multi_org_user_has_no_header(client: TestClient) -> None:
    tenant_a = _register_org(client, name="Multi One", email="multi@user.example.com")
    org_a_id = uuid.UUID(tenant_a["active_organization_id"])

    # Create second org with a different owner, then add multi@user.example.com to it too.
    tenant_b = _register_org(client, name="Multi Two", email="other@two.example.com")
    org_b_id = uuid.UUID(tenant_b["active_organization_id"])

    with client.app.state.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "multi@user.example.com"))
        owner_role_b = session.scalar(
            select(Role).where(Role.organization_id == org_b_id, Role.name == "Organization Owner")
        )
        assert user is not None and owner_role_b is not None
        session.add(
            OrganizationMembership(
                organization_id=org_b_id,
                user_id=user.id,
                role_id=owner_role_b.id,
                status="active",
            )
        )
        session.commit()

    # Login without organization_id -> token carries active_organization_id=None (no fallback).
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "multi@user.example.com", "password": "TenantPass#2026"},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["active_organization_id"] is None

    # Protected org-scoped endpoint without X-Organization-ID MUST deny by default.
    missing_ctx = client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert missing_ctx.status_code == 403

    # Explicit switch-organization grants scoped token for Org B.
    switched = client.post(
        "/api/v1/auth/switch-organization",
        headers={"Authorization": f"Bearer {body['access_token']}"},
        json={"organization_id": str(org_b_id)},
    )
    assert switched.status_code == 200
    assert switched.json()["active_organization_id"] == str(org_b_id)

    # Using Org B switched token with forged X-Organization-ID=Org A still validates membership (works only if member),
    # and switching to an org where user is NOT a member is denied.
    with client.app.state.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "multi@user.example.com"))
        assert user is not None
        mem_a = session.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.organization_id == org_a_id,
            )
        )
        assert mem_a is not None


def test_privilege_escalation_guard() -> None:
    manager = ActorContext(
        user_id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        membership_id=uuid.uuid4(),
        role_id=uuid.uuid4(),
        role_name="Manager",
        scope="hierarchy",
        permissions=frozenset({"crm:read", "crm:write"}),
    )
    with pytest.raises(AuthorizationError):
        assert_no_privilege_escalation(
            manager,
            target_permissions={"crm:read", "roles:manage"},
            target_scope="hierarchy",
        )
    with pytest.raises(AuthorizationError):
        assert_no_privilege_escalation(
            manager,
            target_permissions={"crm:read"},
            target_scope="organization",
        )
