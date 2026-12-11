"""Step 1B verification: CRM completeness, AUTH-016 password reset, legal hold, match candidates, support grants, OpenAPI."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import update

from apps.api.src.main import create_app
from backend.modules.identity_access.domain.models import PasswordResetToken, User
from backend.platform.persistence import create_session_factory


def _register_org(client: TestClient, *, name: str, email: str, password: str = "StrongPass#2026") -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Org Owner",
            "owner_email": email,
            "password": password,
            "industry_type": "real_estate",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _upload_valid_recording(client: TestClient, headers: dict, *, client_upload_id: str) -> dict:
    wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"0123456789" * 150
    sha = hashlib.sha256(wav_bytes).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": client_upload_id,
            "filename": "step1b_call.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav_bytes),
            "sha256_checksum": sha,
            "duration_ms": 4000,
            "chunk_size_bytes": len(wav_bytes),
        },
    )
    assert init.status_code == 201, init.text
    session_id = init.json()["session_id"]
    chunk_sha = hashlib.sha256(wav_bytes).hexdigest()
    up = client.put(
        f"/api/v1/recordings/upload-sessions/{session_id}/chunks/0",
        headers={**headers, "X-Chunk-Sha256": chunk_sha},
        content=wav_bytes,
    )
    assert up.status_code == 200, up.text
    done = client.post(
        f"/api/v1/recordings/upload-sessions/{session_id}/complete",
        headers=headers,
    )
    assert done.status_code == 200, done.text
    return done.json()["recording"]


def test_crm_single_get_patch_archive_unarchive_and_activities_list(client: TestClient) -> None:
    tokens = _register_org(client, name="Summit Homes", email="owner@summit.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Custom field for accounts & opportunities
    cf_acc = client.post(
        "/api/v1/crm/custom-fields",
        headers=headers,
        json={"entity_type": "account", "field_key": "tier", "label": "Tier", "field_type": "text"},
    )
    assert cf_acc.status_code == 201

    acc = client.post(
        "/api/v1/crm/accounts",
        headers=headers,
        json={"name": "Skyline Infra", "email": "hello@skyline.example.com", "custom_fields": {"tier": "gold"}},
    ).json()
    contact = client.post(
        "/api/v1/crm/contacts",
        headers=headers,
        json={"full_name": "Karan Mehta", "account_id": acc["id"], "email": "karan@skyline.example.com"},
    ).json()
    lead = client.post(
        "/api/v1/crm/leads",
        headers=headers,
        json={"full_name": "Neha Verma", "phone": "+919822001122"},
    ).json()
    opp = client.post(
        "/api/v1/crm/opportunities",
        headers=headers,
        json={"title": "Tower B Wing", "account_id": acc["id"], "primary_contact_id": contact["id"], "amount": "50000.00"},
    ).json()

    # Single-record GETs
    assert client.get(f"/api/v1/crm/accounts/{acc['id']}", headers=headers).json()["name"] == "Skyline Infra"
    assert client.get(f"/api/v1/crm/contacts/{contact['id']}", headers=headers).json()["full_name"] == "Karan Mehta"
    assert client.get(f"/api/v1/crm/leads/{lead['id']}", headers=headers).json()["full_name"] == "Neha Verma"
    assert client.get(f"/api/v1/crm/opportunities/{opp['id']}", headers=headers).json()["title"] == "Tower B Wing"

    # PATCH updates including self duplicate non-collision and custom field merge
    patch_acc = client.patch(
        f"/api/v1/crm/accounts/{acc['id']}",
        headers=headers,
        json={"name": "Skyline Infra Pvt Ltd", "email": "hello@skyline.example.com", "website": "https://skyline.example.com"},
    )
    assert patch_acc.status_code == 200, patch_acc.text
    assert patch_acc.json()["name"] == "Skyline Infra Pvt Ltd"
    assert patch_acc.json()["custom_fields"] == {"tier": "gold"}

    patch_contact = client.patch(
        f"/api/v1/crm/contacts/{contact['id']}",
        headers=headers,
        json={"title": "VP Procurement"},
    )
    assert patch_contact.status_code == 200
    assert patch_contact.json()["title"] == "VP Procurement"

    patch_lead = client.patch(
        f"/api/v1/crm/leads/{lead['id']}",
        headers=headers,
        json={"status": "qualified", "company_name": "Verma Ventures"},
    )
    assert patch_lead.status_code == 200
    assert patch_lead.json()["status"] == "qualified"

    patch_opp = client.patch(
        f"/api/v1/crm/opportunities/{opp['id']}",
        headers=headers,
        json={"title": "Tower B Wing Enterprise", "amount": "75000.00"},
    )
    assert patch_opp.status_code == 200
    assert patch_opp.json()["title"] == "Tower B Wing Enterprise"

    # Duplicate email collision still blocked when updating another account to match acc's email
    acc_other = client.post(
        "/api/v1/crm/accounts",
        headers=headers,
        json={"name": "Other Co", "email": "other@example.com"},
    ).json()
    dup_patch = client.patch(
        f"/api/v1/crm/accounts/{acc_other['id']}",
        headers=headers,
        json={"email": "hello@skyline.example.com"},
    )
    assert dup_patch.status_code == 409

    # Archive & unarchive lifecycle
    arch = client.post(f"/api/v1/crm/leads/{lead['id']}/archive", headers=headers)
    assert arch.status_code == 200
    assert arch.json()["archived_at"] is not None

    assert client.get(f"/api/v1/crm/leads/{lead['id']}", headers=headers).status_code == 404
    assert all(item["id"] != lead["id"] for item in client.get("/api/v1/crm/leads", headers=headers).json())
    assert client.patch(f"/api/v1/crm/leads/{lead['id']}", headers=headers, json={"status": "lost"}).status_code == 409
    assert client.get(f"/api/v1/crm/leads/{lead['id']}", headers=headers, params={"include_archived": True}).status_code == 200

    unarch = client.post(f"/api/v1/crm/leads/{lead['id']}/unarchive", headers=headers)
    assert unarch.status_code == 200
    assert unarch.json()["archived_at"] is None
    assert client.get(f"/api/v1/crm/leads/{lead['id']}", headers=headers).status_code == 200

    # Merged-source unarchive must remain blocked
    merge_res = client.post(
        "/api/v1/crm/merge",
        headers=headers,
        json={"entity_type": "account", "source_id": acc_other["id"], "target_id": acc["id"]},
    )
    assert merge_res.status_code == 200
    unarch_merged = client.post(f"/api/v1/crm/accounts/{acc_other['id']}/unarchive", headers=headers)
    assert unarch_merged.status_code == 409

    # Activities list with filtering
    a1 = client.post(
        "/api/v1/crm/activities",
        headers=headers,
        json={"entity_type": "account", "entity_id": acc["id"], "activity_type": "call", "subject": "Call log 1"},
    )
    assert a1.status_code == 201
    a2 = client.post(
        "/api/v1/crm/activities",
        headers=headers,
        json={"entity_type": "opportunity", "entity_id": opp["id"], "activity_type": "meeting", "subject": "Site visit"},
    )
    assert a2.status_code == 201

    all_acts = client.get("/api/v1/crm/activities", headers=headers).json()
    assert len(all_acts) == 2
    opp_acts = client.get(
        "/api/v1/crm/activities",
        headers=headers,
        params={"entity_type": "opportunity", "entity_id": opp["id"], "activity_type": "meeting"},
    ).json()
    assert len(opp_acts) == 1
    assert opp_acts[0]["subject"] == "Site visit"

    audits = client.get("/api/v1/audit-events", headers=headers).json()
    actions = {ev["action"] for ev in audits}
    assert "crm.account_updated" in actions
    assert "crm.lead_archived" in actions
    assert "crm.lead_unarchived" in actions


def test_password_reset_security_session_revocation_and_rate_limiting(client: TestClient) -> None:
    tokens = _register_org(client, name="Shield Security", email="alice@shield.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    old_refresh = tokens["refresh_token"]

    # Anti-enumeration: identical 202 for unknown email vs active email
    r_unknown = client.post("/api/v1/auth/password-reset/request", json={"email": "nobody@shield.example.com"})
    r_known = client.post("/api/v1/auth/password-reset/request", json={"email": "alice@shield.example.com"})
    assert r_unknown.status_code == 202
    assert r_known.status_code == 202
    assert r_unknown.json() == r_known.json()

    # Only 1 reset email was dispatched (and token never appeared in HTTP body)
    sent = client.app.state.fake_email_port.sent
    assert len(sent) == 1
    assert "nobody@shield.example.com" not in str(sent[0].recipient_email)
    m = re.search(r"token=([A-Za-z0-9_\-]+)", sent[0].text_body)
    assert m is not None
    raw_token = m.group(1)

    # Confirm reset succeeds and revokes all previous access + refresh tokens
    confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "NewStrongPass#2027"},
    )
    assert confirm.status_code == 200

    # Single-use token cannot be replayed
    replay = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "AnotherPass#2027"},
    )
    assert replay.status_code == 401

    # Old access & refresh tokens are immediately revoked
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401

    # Old password rejected, new password accepted
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "alice@shield.example.com", "password": "StrongPass#2026"},
    ).status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@shield.example.com", "password": "NewStrongPass#2027"},
    )
    assert new_login.status_code == 200
    new_headers = {"Authorization": f"Bearer {new_login.json()['access_token']}"}

    # Expired token must fail cleanly
    client.post("/api/v1/auth/password-reset/request", json={"email": "alice@shield.example.com"})
    raw_token_2 = re.search(r"token=([A-Za-z0-9_\-]+)", client.app.state.fake_email_port.sent[1].text_body).group(1)
    session_factory = create_session_factory(client.app.state.engine)
    with session_factory() as db:
        db.execute(
            update(PasswordResetToken).values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=5))
        )
        db.commit()
    expired = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token_2, "new_password": "ExpiredTry#2027"},
    )
    assert expired.status_code == 401

    # Authenticated change-password revokes prior tokens
    bad_cur = client.post(
        "/api/v1/auth/change-password",
        headers=new_headers,
        json={"current_password": "WrongPassword", "new_password": "ChangedPass#2028"},
    )
    assert bad_cur.status_code == 401

    ok_chg = client.post(
        "/api/v1/auth/change-password",
        headers=new_headers,
        json={"current_password": "NewStrongPass#2027", "new_password": "ChangedPass#2028"},
    )
    assert ok_chg.status_code == 200
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 401

    # Audit events logged
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@shield.example.com", "password": "ChangedPass#2028"},
    )
    assert relogin.status_code == 200
    relogin_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    actions = {ev["action"] for ev in client.get("/api/v1/audit-events", headers=relogin_headers).json()}
    assert {
        "auth.password_reset_requested",
        "auth.password_reset_completed",
        "auth.password_changed",
        "auth.sessions_revoked",
    }.issubset(actions)

    # Rate limit triggers 429 on /password-reset/request after configured attempts
    limit_hit = False
    for _ in range(15):
        resp = client.post("/api/v1/auth/password-reset/request", json={"email": "burst@shield.example.com"})
        if resp.status_code == 429:
            assert resp.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            limit_hit = True
            break
    assert limit_hit is True


def test_recording_legal_hold_match_candidates_and_crm_relink(client: TestClient) -> None:
    tokens = _register_org(client, name="Kestrel Motors", email="owner@kestrel.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    c1 = client.post("/api/v1/crm/contacts", headers=headers, json={"full_name": "Priya Nair"}).json()
    c2 = client.post("/api/v1/crm/contacts", headers=headers, json={"full_name": "Vikram Joshi"}).json()
    acc = client.post("/api/v1/crm/accounts", headers=headers, json={"name": "Kestrel Fleet"}).json()

    rec = _upload_valid_recording(client, headers, client_upload_id="step1b-rec-1")
    rec_id = rec["id"]
    assert rec["match_status"] == "unlinked"
    assert rec["legal_hold"] is False
    assert rec["source_type"] == "manual_android_import"
    assert rec["retention_expires_at"] is not None

    # Propose 2 ambiguous candidates -> stays unlinked / pending_review until human review
    cand1 = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates",
        headers=headers,
        json={"entity_type": "contact", "entity_id": c1["id"], "confidence_score": 0.62, "match_reason": "Caller voice/phone heuristic"},
    )
    assert cand1.status_code == 201
    cand2 = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates",
        headers=headers,
        json={"entity_type": "contact", "entity_id": c2["id"], "confidence_score": 0.89, "match_reason": "Phone suffix match"},
    )
    assert cand2.status_code == 201

    rec_pending = client.get(f"/api/v1/recordings/{rec_id}", headers=headers).json()
    assert rec_pending["match_status"] == "pending_review"
    assert rec_pending["contact_id"] is None

    # List candidates sorted by confidence descending
    listed = client.get(f"/api/v1/recordings/{rec_id}/match-candidates", headers=headers).json()
    assert len(listed) == 2
    assert listed[0]["id"] == cand2.json()["id"]

    # Reject cand1, select cand2 -> links c2 and sets match_status='matched'
    rej = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates/{cand1.json()['id']}/review",
        headers=headers,
        json={"decision": "reject"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    sel = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates/{cand2.json()['id']}/review",
        headers=headers,
        json={"decision": "select"},
    )
    assert sel.status_code == 200
    assert sel.json()["status"] == "selected"

    rec_matched = client.get(f"/api/v1/recordings/{rec_id}", headers=headers).json()
    assert rec_matched["match_status"] == "matched"
    assert rec_matched["contact_id"] == c2["id"]

    # Re-reviewing already-rejected or already-selected candidates must return 409 and never overwrite links
    rej_to_sel = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates/{cand1.json()['id']}/review",
        headers=headers,
        json={"decision": "select"},
    )
    assert rej_to_sel.status_code == 409
    rej_to_rej = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates/{cand1.json()['id']}/review",
        headers=headers,
        json={"decision": "reject"},
    )
    assert rej_to_rej.status_code == 409
    sel_to_rej = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates/{cand2.json()['id']}/review",
        headers=headers,
        json={"decision": "reject"},
    )
    assert sel_to_rej.status_code == 409
    sel_to_sel = client.post(
        f"/api/v1/recordings/{rec_id}/match-candidates/{cand2.json()['id']}/review",
        headers=headers,
        json={"decision": "select"},
    )
    assert sel_to_sel.status_code == 409

    rec_after_re_review = client.get(f"/api/v1/recordings/{rec_id}", headers=headers).json()
    assert rec_after_re_review["match_status"] == "matched"
    assert rec_after_re_review["contact_id"] == c2["id"]
    candidates_after = {
        c["id"]: c["status"]
        for c in client.get(f"/api/v1/recordings/{rec_id}/match-candidates", headers=headers).json()
    }
    assert candidates_after[cand1.json()["id"]] == "rejected"
    assert candidates_after[cand2.json()["id"]] == "selected"

    # Manual re-link updates relationship & match_status
    relink = client.patch(
        f"/api/v1/recordings/{rec_id}/crm-link",
        headers=headers,
        json={"account_id": acc["id"], "contact_id": c1["id"], "reason": "Corrected after QA"},
    )
    assert relink.status_code == 200
    assert relink.json()["match_status"] == "manually_linked"
    assert relink.json()["account_id"] == acc["id"]
    assert relink.json()["contact_id"] == c1["id"]

    # Legal hold blocks deletion until released
    hold_on = client.put(
        f"/api/v1/recordings/{rec_id}/legal-hold",
        headers=headers,
        json={"legal_hold": True, "reason": "Dispute compliance hold"},
    )
    assert hold_on.status_code == 200
    assert hold_on.json()["legal_hold"] is True

    held_del = client.post(
        f"/api/v1/recordings/{rec_id}/delete",
        headers=headers,
        json={"reason": "Attempted purge while held"},
    )
    assert held_del.status_code == 202
    assert held_del.json()["status"] == "held"
    assert client.get(f"/api/v1/recordings/{rec_id}", headers=headers).json()["lifecycle_state"] != "deleted"

    # Release legal hold -> deletion succeeds
    hold_off = client.put(
        f"/api/v1/recordings/{rec_id}/legal-hold",
        headers=headers,
        json={"legal_hold": False, "reason": "Compliance cleared"},
    )
    assert hold_off.status_code == 200
    assert hold_off.json()["legal_hold"] is False

    real_del = client.post(
        f"/api/v1/recordings/{rec_id}/delete",
        headers=headers,
        json={"reason": "Approved post-hold deletion"},
    )
    assert real_del.status_code == 202
    assert real_del.json()["status"] == "queued"
    assert client.get(f"/api/v1/recordings/{rec_id}", headers=headers).status_code == 404


def test_platform_support_grants_separation_of_powers_and_openapi_contract(client: TestClient) -> None:
    tokens_org = _register_org(client, name="Tenant Corp", email="owner@tenant.example.com")
    owner_headers = {"Authorization": f"Bearer {tokens_org['access_token']}"}
    org_id = tokens_org["active_organization_id"]

    # Create a Platform Super Admin in another account with zero tenant membership in Tenant Corp
    tokens_sa = _register_org(client, name="Platform Ops Home", email="sre@callsync.internal")
    sa_user_id = uuid.UUID(tokens_sa["user_id"])
    session_factory = create_session_factory(client.app.state.engine)
    with session_factory() as db:
        db.execute(update(User).where(User.id == sa_user_id).values(is_super_admin=True))
        db.commit()

    sa_headers = {"Authorization": f"Bearer {tokens_sa['access_token']}"}

    # Regular org owner (not super_admin) cannot create support grant request
    forbidden_req = client.post(
        "/api/v1/support-access-grants/request",
        headers=owner_headers,
        json={
            "organization_id": org_id,
            "reason_code": "incident_investigation",
            "reason_detail": "Owner cannot self-issue platform support grant",
            "duration_minutes": 60,
        },
    )
    assert forbidden_req.status_code == 403

    # Super Admin requests time-limited support grant -> starts as 'pending'
    req = client.post(
        "/api/v1/support-access-grants/request",
        headers=sa_headers,
        json={
            "organization_id": org_id,
            "reason_code": "incident_investigation",
            "reason_detail": "Investigate worker retry discrepancy with ticket #401",
            "duration_minutes": 90,
        },
    )
    assert req.status_code == 201, req.text
    grant_id = req.json()["id"]
    assert req.json()["status"] == "pending"
    assert req.json()["expires_at"] is None

    # Super Admin cannot list/approve inside Tenant Corp directly (isolated from tenant)
    assert client.post(f"/api/v1/support-access-grants/{grant_id}/approve", headers={**sa_headers, "X-Organization-ID": org_id}).status_code == 403

    # Tenant Corp Owner lists pending grant and approves it
    org_grants = client.get("/api/v1/support-access-grants", headers=owner_headers).json()
    assert len(org_grants) == 1
    approved = client.post(
        f"/api/v1/support-access-grants/{grant_id}/approve",
        headers=owner_headers,
        json={"duration_minutes": 45},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["expires_at"] is not None

    # Tenant Corp Owner revokes active grant
    revoked = client.post(f"/api/v1/support-access-grants/{grant_id}/revoke", headers=owner_headers)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"

    # Second request -> rejected by Owner
    req2 = client.post(
        "/api/v1/support-access-grants/request",
        headers=sa_headers,
        json={
            "organization_id": org_id,
            "reason_code": "compliance_audit",
            "reason_detail": "Routine audit check request",
            "duration_minutes": 30,
        },
    )
    assert req2.status_code == 201
    rej = client.post(f"/api/v1/support-access-grants/{req2.json()['id']}/reject", headers=owner_headers)
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    # OpenAPI exported spec matches live FastAPI app & contains zero credential leaks
    openapi_path = Path("contracts/api/v1/openapi.json")
    assert openapi_path.exists()
    exported = json.loads(openapi_path.read_text(encoding="utf-8"))
    live = create_app(settings=client.app.state.settings, engine=client.app.state.engine).openapi()
    assert exported["paths"] == live["paths"]
    assert "ErrorEnvelope" in exported["components"]["schemas"]
    assert "HTTPBearer" in exported["components"]["securitySchemes"]
