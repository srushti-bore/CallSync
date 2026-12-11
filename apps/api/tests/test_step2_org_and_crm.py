"""Tests for Step 2: Organization hierarchy, custom RBAC, Brevo adapter, CSV import, and Universal CRM."""

from __future__ import annotations

import re
import uuid

from fastapi.testclient import TestClient

from backend.modules.notifications.adapters.brevo import BrevoEmailAdapter
from backend.modules.notifications.ports.email import EmailSendRequest


def _register_org(client: TestClient, *, name: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Org Owner",
            "owner_email": email,
            "password": "StrongPass#2026",
            "industry_type": "real_estate",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_organization_terminology_hierarchy_and_cycle_guard(client: TestClient) -> None:
    tokens = _register_org(client, name="Sunrise Estates", email="owner@sunrise.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    patch_org = client.patch(
        "/api/v1/organizations/current",
        headers=headers,
        json={
            "industry_type": "real_estate",
            "terminology": {"lead": "Buyer Inquiry", "opportunity": "Property Deal"},
        },
    )
    assert patch_org.status_code == 200
    assert patch_org.json()["terminology"]["lead"] == "Buyer Inquiry"

    parent = client.post(
        "/api/v1/organizations/units",
        headers=headers,
        json={"name": "West Region", "unit_type": "region"},
    )
    assert parent.status_code == 201
    parent_id = parent.json()["id"]

    child = client.post(
        "/api/v1/organizations/units",
        headers=headers,
        json={"name": "Pune Sales Team", "unit_type": "team", "parent_id": parent_id},
    )
    assert child.status_code == 201
    child_id = child.json()["id"]

    # Cyclic parent update must be rejected.
    cycle = client.patch(
        f"/api/v1/organizations/units/{parent_id}",
        headers=headers,
        json={"parent_id": child_id},
    )
    assert cycle.status_code == 422


def test_custom_role_invitation_and_brevo_adapter_behavior(client: TestClient) -> None:
    tokens = _register_org(client, name="Apex FinServ", email="owner@apex.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    custom_role = client.post(
        "/api/v1/organizations/roles",
        headers=headers,
        json={
            "name": "CRM Coordinator",
            "scope": "team",
            "permissions": ["org:read", "crm:read", "crm:write", "members:manage", "roles:manage"],
        },
    )
    assert custom_role.status_code == 201
    coord_role_id = custom_role.json()["id"]

    # Send invitation -> captured by FakeEmailAdapter
    invite_resp = client.post(
        "/api/v1/organizations/invitations",
        headers=headers,
        json={
            "email": "coord@apex.example.com",
            "full_name": "Coordinator User",
            "role_id": coord_role_id,
        },
    )
    assert invite_resp.status_code == 201
    sent = client.app.state.fake_email_port.sent
    assert len(sent) == 1
    match = re.search(r"token=([A-Za-z0-9_\-]+)", sent[0].text_body)
    assert match is not None
    raw_token = match.group(1)

    accept_resp = client.post(
        "/api/v1/organizations/invitations/accept",
        json={"token": raw_token, "password": "CoordPass#2026"},
    )
    assert accept_resp.status_code == 200
    assert accept_resp.json()["status"] == "active"

    # Coordinator login -> attempt to escalate to org:update or organization scope -> rejected (403)
    coord_login = client.post(
        "/api/v1/auth/login",
        json={"email": "coord@apex.example.com", "password": "CoordPass#2026"},
    ).json()
    coord_headers = {"Authorization": f"Bearer {coord_login['access_token']}"}
    escalate = client.post(
        "/api/v1/organizations/roles",
        headers=coord_headers,
        json={
            "name": "Sneaky Owner",
            "scope": "organization",
            "permissions": ["org:update"],
        },
    )
    assert escalate.status_code == 403

    # Brevo adapter without API key fails explicitly rather than faking success.
    adapter = BrevoEmailAdapter(
        api_key=None, sender_email="no-reply@callsync.app", sender_name="CallSync"
    )
    res = adapter.send_email(
        EmailSendRequest(
            recipient_email="user@example.com",
            recipient_name="User",
            subject="Test",
            html_body="<p>hi</p>",
            text_body="hi",
            idempotency_key="k1",
        )
    )
    assert res.accepted is False
    assert res.provider == "brevo"


def test_bulk_employee_csv_preview_and_commit(client: TestClient) -> None:
    tokens = _register_org(client, name="EdTech One", email="owner@edtech.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    client.post(
        "/api/v1/organizations/units",
        headers=headers,
        json={"name": "Admissions", "unit_type": "team"},
    )

    csv_text = "\n".join(
        [
            "email,full_name,role_name,org_unit_name",
            "rep1@edtech.example.com,Rep One,Employee,Admissions",
            "bad-email,Bad User,Employee,Admissions",
            "rep2@edtech.example.com,Rep Two,NonExistentRole,Admissions",
            "rep1@edtech.example.com,Dup Rep,Employee,Admissions",
            "mgr@edtech.example.com,Team Manager,Manager,Admissions",
        ]
    )
    preview = client.post(
        "/api/v1/organizations/employee-imports/preview",
        headers=headers,
        json={"csv_content": csv_text},
    )
    assert preview.status_code == 201
    pdata = preview.json()
    assert pdata["status"] == "previewed"
    assert pdata["total_rows"] == 5
    assert pdata["valid_rows"] == 2
    assert pdata["invalid_rows"] == 3

    commit = client.post(
        f"/api/v1/organizations/employee-imports/{pdata['id']}/commit",
        headers=headers,
    )
    assert commit.status_code == 200
    cdata = commit.json()
    assert cdata["status"] == "committed"
    assert cdata["committed_rows"] == 2
    assert cdata["skipped_rows"] == 3
    assert len(client.app.state.fake_email_port.sent) == 2

    # Idempotent re-commit does not duplicate invitations/emails.
    recommit = client.post(
        f"/api/v1/organizations/employee-imports/{pdata['id']}/commit",
        headers=headers,
    )
    assert recommit.status_code == 200
    assert len(client.app.state.fake_email_port.sent) == 2


def test_universal_crm_custom_fields_pipeline_duplicates_merge_timeline_search(
    client: TestClient,
) -> None:
    tokens = _register_org(client, name="Metro Clinic", email="owner@metro.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # 1. Custom field definition for lead
    cf = client.post(
        "/api/v1/crm/custom-fields",
        headers=headers,
        json={
            "entity_type": "lead",
            "field_key": "treatment_interest",
            "label": "Treatment Interest",
            "field_type": "select",
            "is_required": True,
            "options": ["dental", "ortho"],
        },
    )
    assert cf.status_code == 201

    # Missing required custom field -> rejected (422)
    missing_cf = client.post(
        "/api/v1/crm/leads",
        headers=headers,
        json={"full_name": "Asha Nair", "email": "asha@example.com"},
    )
    assert missing_cf.status_code == 422

    # Valid lead creation
    lead1 = client.post(
        "/api/v1/crm/leads",
        headers=headers,
        json={
            "full_name": "Asha Nair",
            "email": "asha@example.com",
            "phone": "+919876543210",
            "custom_fields": {"treatment_interest": "dental"},
        },
    )
    assert lead1.status_code == 201

    # Duplicate lead blocked by default (409)
    dup_lead = client.post(
        "/api/v1/crm/leads",
        headers=headers,
        json={
            "full_name": "Asha N.",
            "email": "asha@example.com",
            "custom_fields": {"treatment_interest": "dental"},
        },
    )
    assert dup_lead.status_code == 409

    # 2. Accounts, Contacts, Duplicate Merge
    acc1 = client.post(
        "/api/v1/crm/accounts",
        headers=headers,
        json={"name": "Horizon Build", "email": "info@horizon.example.com"},
    ).json()
    acc2 = client.post(
        "/api/v1/crm/accounts",
        headers=headers,
        json={
            "name": "Horizon Build Duplicate",
            "phone": "+919900011223",
            "allow_duplicate": True,
        },
    ).json()
    contact = client.post(
        "/api/v1/crm/contacts",
        headers=headers,
        json={"full_name": "Rohan Kulkarni", "account_id": acc2["id"], "phone": "+919911223344"},
    ).json()

    # Activity on acc2 before merge -> should move to acc1 after merge
    client.post(
        "/api/v1/crm/activities",
        headers=headers,
        json={
            "entity_type": "account",
            "entity_id": acc2["id"],
            "activity_type": "call",
            "subject": "Initial discovery call",
        },
    )

    merge_resp = client.post(
        "/api/v1/crm/merge",
        headers=headers,
        json={"entity_type": "account", "source_id": acc2["id"], "target_id": acc1["id"]},
    )
    assert merge_resp.status_code == 200
    assert merge_resp.json()["target_record_id"] == acc1["id"]

    # Contact & timeline now linked to target account acc1
    contacts = client.get("/api/v1/crm/contacts", headers=headers).json()
    assert contacts[0]["account_id"] == acc1["id"]
    timeline_acc1 = client.get(f"/api/v1/crm/timeline/account/{acc1['id']}", headers=headers).json()
    assert len(timeline_acc1) == 1
    assert "Initial discovery call" in timeline_acc1[0]["summary"]

    # 3. Pipeline, Opportunity, Lost reason rule & Task (due_at stays null if omitted)
    pipelines = client.get("/api/v1/crm/pipelines", headers=headers).json()
    assert len(pipelines) == 1
    lost_stage = next(s for s in pipelines[0]["stages"] if s["is_lost"])

    opp = client.post(
        "/api/v1/crm/opportunities",
        headers=headers,
        json={
            "title": "Annual Dental Plan",
            "account_id": acc1["id"],
            "primary_contact_id": contact["id"],
            "amount": "25000.00",
            "currency": "INR",
        },
    ).json()

    # Transition to Lost without reason -> 422
    no_reason = client.post(
        f"/api/v1/crm/opportunities/{opp['id']}/stage",
        headers=headers,
        json={"to_stage_id": lost_stage["id"]},
    )
    assert no_reason.status_code == 422

    with_reason = client.post(
        f"/api/v1/crm/opportunities/{opp['id']}/stage",
        headers=headers,
        json={"to_stage_id": lost_stage["id"], "lost_reason": "Budget deferred"},
    )
    assert with_reason.status_code == 200
    assert with_reason.json()["status"] == "lost"
    assert with_reason.json()["lost_reason"] == "Budget deferred"

    task = client.post(
        "/api/v1/crm/tasks",
        headers=headers,
        json={"title": "Follow up next quarter", "entity_type": "opportunity", "entity_id": opp["id"]},
    )
    assert task.status_code == 201
    assert task.json()["due_at"] is None  # Never fabricated

    opp_timeline = client.get(
        f"/api/v1/crm/timeline/opportunity/{opp['id']}", headers=headers
    ).json()
    assert any(item["kind"] == "stage_change" for item in opp_timeline)
    assert any(item["kind"] == "task" for item in opp_timeline)

    # 4. Scoped CRM search
    search_res = client.get("/api/v1/crm/search", headers=headers, params={"q": "Dental"}).json()
    assert len(search_res["opportunities"]) == 1
    assert search_res["opportunities"][0]["id"] == opp["id"]
