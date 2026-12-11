"""Cross-tenant isolation and hierarchical role-scope negative tests for Step 2."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.tests.conftest import test_db_url, test_settings, client  # noqa: F401
from backend.modules.identity_access.domain.models import (
    OrganizationMembership,
    Role,
    User,
)
from backend.platform.security import hash_password


def _register_org(client: TestClient, *, name: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Owner",
            "owner_email": email,
            "password": "TenantPass#2026",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_cross_tenant_crm_access_merge_and_search_blocked(client: TestClient) -> None:
    t_a = _register_org(client, name="Tenant A CRM", email="a@crm.example.com")
    t_b = _register_org(client, name="Tenant B CRM", email="b@crm.example.com")
    hdr_a = {"Authorization": f"Bearer {t_a['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {t_b['access_token']}"}

    acc_a = client.post(
        "/api/v1/crm/accounts",
        headers=hdr_a,
        json={"name": "Secret Alpha Client"},
    ).json()
    acc_b = client.post(
        "/api/v1/crm/accounts",
        headers=hdr_b,
        json={"name": "Beta Client"},
    ).json()

    # Tenant B cannot link a Contact to Tenant A's Account.
    forged_contact = client.post(
        "/api/v1/crm/contacts",
        headers=hdr_b,
        json={"full_name": "Intruder", "account_id": acc_a["id"]},
    )
    assert forged_contact.status_code == 404

    # Tenant B cannot view Tenant A's account timeline.
    forged_timeline = client.get(
        f"/api/v1/crm/timeline/account/{acc_a['id']}",
        headers=hdr_b,
    )
    assert forged_timeline.status_code == 404

    # Tenant B cannot merge Tenant A's account into Tenant B's account.
    forged_merge = client.post(
        "/api/v1/crm/merge",
        headers=hdr_b,
        json={"entity_type": "account", "source_id": acc_a["id"], "target_id": acc_b["id"]},
    )
    assert forged_merge.status_code == 404

    # Tenant B search never returns Tenant A's record.
    search_b = client.get("/api/v1/crm/search", headers=hdr_b, params={"q": "Secret Alpha"}).json()
    assert search_b["accounts"] == []


def test_assigned_and_hierarchy_scope_isolation_within_same_tenant(client: TestClient) -> None:
    owner = _register_org(client, name="Scoped Org", email="owner@scoped.example.com")
    org_id = uuid.UUID(owner["active_organization_id"])
    owner_hdr = {"Authorization": f"Bearer {owner['access_token']}"}

    # Create two teams: North and South
    north_id = client.post(
        "/api/v1/organizations/units",
        headers=owner_hdr,
        json={"name": "North Team", "unit_type": "team"},
    ).json()["id"]
    south_id = client.post(
        "/api/v1/organizations/units",
        headers=owner_hdr,
        json={"name": "South Team", "unit_type": "team"},
    ).json()["id"]

    # Create Manager (hierarchy scope), Emp1 (assigned scope, North), Emp2 (assigned scope, South)
    with client.app.state.session_factory() as session:
        mgr_role = session.scalar(
            select(Role).where(Role.organization_id == org_id, Role.name == "Manager")
        )
        emp_role = session.scalar(
            select(Role).where(Role.organization_id == org_id, Role.name == "Employee")
        )
        assert mgr_role is not None and emp_role is not None

        def _add_member(email: str, role_id: uuid.UUID) -> uuid.UUID:
            u = User(
                email=email,
                full_name=email.split("@")[0],
                password_hash=hash_password("MemberPass#2026"),
                is_active=True,
                auth_epoch=1,
            )
            session.add(u)
            session.flush()
            m = OrganizationMembership(
                organization_id=org_id, user_id=u.id, role_id=role_id, status="active"
            )
            session.add(m)
            session.flush()
            return m.id

        mgr_mem = _add_member("mgr@scoped.example.com", mgr_role.id)
        emp1_mem = _add_member("emp1@scoped.example.com", emp_role.id)
        emp2_mem = _add_member("emp2@scoped.example.com", emp_role.id)
        session.commit()

    # Assign Manager & Emp1 to North Team; Emp2 to South Team
    client.post(
        f"/api/v1/organizations/units/{north_id}/members",
        headers=owner_hdr,
        json={"membership_id": str(mgr_mem), "is_manager": True},
    )
    client.post(
        f"/api/v1/organizations/units/{north_id}/members",
        headers=owner_hdr,
        json={"membership_id": str(emp1_mem)},
    )
    client.post(
        f"/api/v1/organizations/units/{south_id}/members",
        headers=owner_hdr,
        json={"membership_id": str(emp2_mem)},
    )

    # Create one lead for Emp1 (North), one for Emp2 (South), and one unassigned-to-unit lead for Owner
    lead_north = client.post(
        "/api/v1/crm/leads",
        headers=owner_hdr,
        json={
            "full_name": "North Lead",
            "owner_membership_id": str(emp1_mem),
            "org_unit_id": north_id,
        },
    ).json()
    lead_south = client.post(
        "/api/v1/crm/leads",
        headers=owner_hdr,
        json={
            "full_name": "South Lead",
            "owner_membership_id": str(emp2_mem),
            "org_unit_id": south_id,
        },
    ).json()
    lead_owner = client.post(
        "/api/v1/crm/leads",
        headers=owner_hdr,
        json={"full_name": "Owner Private Lead"},
    ).json()

    emp1_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "emp1@scoped.example.com", "password": "MemberPass#2026"},
    ).json()["access_token"]
    mgr_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "mgr@scoped.example.com", "password": "MemberPass#2026"},
    ).json()["access_token"]

    # Emp1 (assigned scope) sees ONLY North Lead
    emp1_leads = client.get(
        "/api/v1/crm/leads", headers={"Authorization": f"Bearer {emp1_tok}"}
    ).json()
    assert [l["id"] for l in emp1_leads] == [lead_north["id"]]

    # Manager (North Team) sees North Lead, does NOT see South Lead or Owner Private Lead
    mgr_leads = client.get(
        "/api/v1/crm/leads", headers={"Authorization": f"Bearer {mgr_tok}"}
    ).json()
    assert [l["id"] for l in mgr_leads] == [lead_north["id"]]
    assert lead_south["id"] not in [l["id"] for l in mgr_leads]
    assert lead_owner["id"] not in [l["id"] for l in mgr_leads]

    # Deactivating Emp1 membership immediately invalidates Emp1's existing token.
    deact = client.patch(
        f"/api/v1/organizations/memberships/{emp1_mem}",
        headers=owner_hdr,
        json={"status": "deactivated"},
    )
    assert deact.status_code == 200
    after_deact = client.get(
        "/api/v1/crm/leads", headers={"Authorization": f"Bearer {emp1_tok}"}
    )
    assert after_deact.status_code in {401, 403}
