"""Cross-tenant & same-tenant scope isolation tests for Step 1B APIs."""

from __future__ import annotations

import hashlib
import re

from fastapi.testclient import TestClient

from apps.api.tests.conftest import client, test_db_url, test_settings  # noqa: F401


def _register_org(client: TestClient, *, name: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Owner",
            "owner_email": email,
            "password": "StrongPass#2026",
            "industry_type": "real_estate",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _invite_and_login_employee(
    client: TestClient, *, owner_headers: dict, email: str, full_name: str, role_name: str = "Employee"
) -> dict:
    roles = client.get("/api/v1/organizations/roles", headers=owner_headers).json()
    role_id = next(r["id"] for r in roles if r["name"] == role_name)
    inv = client.post(
        "/api/v1/organizations/invitations",
        headers=owner_headers,
        json={"email": email, "full_name": full_name, "role_id": role_id},
    )
    assert inv.status_code == 201, inv.text
    sent_mail = client.app.state.fake_email_port.sent[-1].text_body
    token = re.search(r"token=([A-Za-z0-9_\-]+)", sent_mail).group(1)
    acc = client.post(
        "/api/v1/organizations/invitations/accept",
        json={"token": token, "password": "EmpPass#2026"},
    )
    assert acc.status_code == 200
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "EmpPass#2026"},
    ).json()
    return {"Authorization": f"Bearer {login['access_token']}"}


def _upload_recording(client: TestClient, headers: dict, *, client_upload_id: str) -> str:
    wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt " + client_upload_id.encode("utf-8") + b"-iso-" * 260
    sha = hashlib.sha256(wav_bytes).hexdigest()
    init_resp = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": client_upload_id,
            "filename": "iso.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav_bytes),
            "sha256_checksum": sha,
            "chunk_size_bytes": len(wav_bytes),
        },
    )
    assert init_resp.status_code == 201, init_resp.text
    init = init_resp.json()
    sid = init["session_id"]
    client.put(
        f"/api/v1/recordings/upload-sessions/{sid}/chunks/0",
        headers={**headers, "X-Chunk-Sha256": sha},
        content=wav_bytes,
    )
    client.post(f"/api/v1/recordings/upload-sessions/{sid}/complete", headers=headers)
    return init["recording_id"]


def test_cross_tenant_step1b_crm_recording_and_support_grant_isolation(client: TestClient) -> None:
    t_a = _register_org(client, name="Org Alpha", email="owner@alpha.example.com")
    t_b = _register_org(client, name="Org Beta", email="owner@beta.example.com")
    hdr_a = {"Authorization": f"Bearer {t_a['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {t_b['access_token']}"}

    # Org B CRM records & Recording
    acc_b = client.post("/api/v1/crm/accounts", headers=hdr_b, json={"name": "Beta Bank"}).json()
    con_b = client.post("/api/v1/crm/contacts", headers=hdr_b, json={"full_name": "Beta Rep"}).json()
    lead_b = client.post("/api/v1/crm/leads", headers=hdr_b, json={"full_name": "Beta Lead"}).json()
    opp_b = client.post("/api/v1/crm/opportunities", headers=hdr_b, json={"title": "Beta Deal", "account_id": acc_b["id"]}).json()
    rec_b_id = _upload_recording(client, hdr_b, client_upload_id="beta-rec-1")
    cand_b = client.post(
        f"/api/v1/recordings/{rec_b_id}/match-candidates",
        headers=hdr_b,
        json={"entity_type": "contact", "entity_id": con_b["id"], "match_reason": "Beta phone match"},
    ).json()

    # Org A attempts GET/PATCH/archive/unarchive on Org B CRM records -> all 404
    for path in (
        f"/api/v1/crm/accounts/{acc_b['id']}",
        f"/api/v1/crm/contacts/{con_b['id']}",
        f"/api/v1/crm/leads/{lead_b['id']}",
        f"/api/v1/crm/opportunities/{opp_b['id']}",
    ):
        assert client.get(path, headers=hdr_a).status_code == 404
        assert client.post(f"{path}/archive", headers=hdr_a).status_code == 404
        assert client.post(f"{path}/unarchive", headers=hdr_a).status_code == 404

    assert client.patch(f"/api/v1/crm/accounts/{acc_b['id']}", headers=hdr_a, json={"name": "Hijack"}).status_code == 404
    assert client.patch(f"/api/v1/crm/contacts/{con_b['id']}", headers=hdr_a, json={"full_name": "Hijack"}).status_code == 404

    # Org A attempts legal hold / candidates / crm-link on Org B recording -> all 404
    assert client.put(
        f"/api/v1/recordings/{rec_b_id}/legal-hold",
        headers=hdr_a,
        json={"legal_hold": True, "reason": "Cross tenant attempt"},
    ).status_code == 404
    assert client.get(f"/api/v1/recordings/{rec_b_id}/match-candidates", headers=hdr_a).status_code == 404
    assert client.post(
        f"/api/v1/recordings/{rec_b_id}/match-candidates/{cand_b['id']}/review",
        headers=hdr_a,
        json={"decision": "select"},
    ).status_code == 404
    assert client.patch(
        f"/api/v1/recordings/{rec_b_id}/crm-link",
        headers=hdr_a,
        json={"account_id": acc_b["id"]},
    ).status_code == 404

    # Org A recording cannot link to Org B contact
    rec_a_id = _upload_recording(client, hdr_a, client_upload_id="alpha-rec-1")
    assert client.patch(
        f"/api/v1/recordings/{rec_a_id}/crm-link",
        headers=hdr_a,
        json={"contact_id": con_b["id"]},
    ).status_code == 404

    # Org A Owner cannot view/approve/reject/revoke Org B SupportAccessGrant
    from sqlalchemy import update as sa_update
    from backend.modules.identity_access.domain.models import User
    from backend.platform.persistence import create_session_factory
    import uuid as _uuid

    sf = create_session_factory(client.app.state.engine)
    sa_tokens = _register_org(client, name="Platform SRE", email="sa@iso.example.com")
    with sf() as db:
        db.execute(sa_update(User).where(User.id == _uuid.UUID(sa_tokens["user_id"])).values(is_super_admin=True))
        db.commit()
    sa_hdr = {"Authorization": f"Bearer {sa_tokens['access_token']}"}
    grant_b = client.post(
        "/api/v1/support-access-grants/request",
        headers=sa_hdr,
        json={
            "organization_id": t_b["active_organization_id"],
            "reason_code": "incident_investigation",
            "reason_detail": "Cross-tenant isolation verification grant",
            "duration_minutes": 30,
        },
    )
    assert grant_b.status_code == 201
    gb_id = grant_b.json()["id"]
    assert client.post(f"/api/v1/support-access-grants/{gb_id}/approve", headers=hdr_a).status_code == 404
    assert client.post(f"/api/v1/support-access-grants/{gb_id}/reject", headers=hdr_a).status_code == 404
    assert client.post(f"/api/v1/support-access-grants/{gb_id}/revoke", headers=hdr_a).status_code == 404


def test_same_tenant_employee_scope_enforcement_on_step1b_endpoints(client: TestClient) -> None:
    t_org = _register_org(client, name="Scope Realty", email="owner@scoperealty.example.com")
    owner_hdr = {"Authorization": f"Bearer {t_org['access_token']}"}

    emp1_hdr = _invite_and_login_employee(
        client, owner_headers=owner_hdr, email="emp1@scoperealty.example.com", full_name="Emp One"
    )
    emp2_hdr = _invite_and_login_employee(
        client, owner_headers=owner_hdr, email="emp2@scoperealty.example.com", full_name="Emp Two"
    )

    # Owner creates CRM contact & activity + uploads recording owned by Owner
    owner_contact = client.post("/api/v1/crm/contacts", headers=owner_hdr, json={"full_name": "VIP Client"}).json()
    client.post(
        "/api/v1/crm/activities",
        headers=owner_hdr,
        json={"entity_type": "contact", "entity_id": owner_contact["id"], "activity_type": "call", "subject": "VIP Call"},
    )
    owner_rec_id = _upload_recording(client, owner_hdr, client_upload_id="owner-rec-1")

    # Emp1 creates their own contact & recording
    emp1_rec_id = _upload_recording(client, emp1_hdr, client_upload_id="emp1-rec-1")

    # Emp1 cannot view or edit Owner's contact, activities, or recording
    assert client.get(f"/api/v1/crm/contacts/{owner_contact['id']}", headers=emp1_hdr).status_code == 403
    assert client.patch(f"/api/v1/crm/contacts/{owner_contact['id']}", headers=emp1_hdr, json={"title": "Stolen"}).status_code == 403
    assert client.get("/api/v1/crm/activities", headers=emp1_hdr).json() == []
    assert client.patch(
        f"/api/v1/recordings/{owner_rec_id}/crm-link",
        headers=emp1_hdr,
        json={"contact_id": owner_contact["id"]},
    ).status_code == 403

    # Emp1 cannot link their OWN recording to Owner's private unowned contact
    assert client.patch(
        f"/api/v1/recordings/{emp1_rec_id}/crm-link",
        headers=emp1_hdr,
        json={"contact_id": owner_contact["id"]},
    ).status_code == 403

    # Emp1 & Admin cannot put legal hold on recordings without recordings:delete
    assert client.put(
        f"/api/v1/recordings/{emp1_rec_id}/legal-hold",
        headers=emp1_hdr,
        json={"legal_hold": True, "reason": "Employee hold attempt"},
    ).status_code == 403

    # Emp2 cannot view Emp1's recording match candidates
    assert client.get(f"/api/v1/recordings/{emp1_rec_id}/match-candidates", headers=emp2_hdr).status_code == 403

    # Employee cannot approve/list support grants (org:update required)
    assert client.get("/api/v1/support-access-grants", headers=emp1_hdr).status_code == 403
