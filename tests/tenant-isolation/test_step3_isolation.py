"""Cross-tenant isolation and role-scope negative tests for Step 3."""

from __future__ import annotations

import hashlib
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


def _make_wav(tag: bytes) -> bytes:
    return b"RIFF\x24\x00\x00\x00WAVEfmt " + tag * 50


def test_cross_tenant_recording_ai_review_jobs_and_analytics_blocked(client: TestClient) -> None:
    t_a = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Tenant A Rec",
            "owner_full_name": "Owner A",
            "owner_email": "ownera@rec.example.com",
            "password": "StrongPass#2026",
        },
    ).json()
    t_b = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Tenant B Rec",
            "owner_full_name": "Owner B",
            "owner_email": "ownerb@rec.example.com",
            "password": "StrongPass#2026",
        },
    ).json()
    hdr_a = {"Authorization": f"Bearer {t_a['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {t_b['access_token']}"}

    wav = _make_wav(b"tenant-a-secret-call")
    sha = hashlib.sha256(wav).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=hdr_a,
        json={
            "client_upload_id": "ta-rec-1",
            "filename": "alpha.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "duration_ms": 4000,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**hdr_a, "X-Chunk-SHA256": sha},
        content=wav,
    )
    client.post(f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=hdr_a)
    rec_a_id = init["recording_id"]

    # Tenant B cannot read, play, delete, view AI, or submit corrections on Tenant A's recording
    assert client.get(f"/api/v1/recordings/{rec_a_id}", headers=hdr_b).status_code == 404
    assert client.get(f"/api/v1/recordings/{rec_a_id}/playback-url", headers=hdr_b).status_code == 404
    assert client.get(f"/api/v1/recordings/{rec_a_id}/intelligence", headers=hdr_b).status_code == 404
    assert (
        client.post(
            f"/api/v1/recordings/{rec_a_id}/corrections",
            headers=hdr_b,
            json={"target_category": "summary", "corrected_value": "hack", "reason": "test"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/recordings/{rec_a_id}/delete",
            headers=hdr_b,
            json={"reason": "cross-tenant attempt"},
        ).status_code
        == 404
    )

    # Tenant B analytics shows 0 recordings (unavailable), never Tenant A's counts
    dash_b = client.get("/api/v1/analytics/dashboard", headers=hdr_b).json()
    assert dash_b["recordings_and_ai"]["total_recordings"] == 0
    assert dash_b["recordings_and_ai"]["data_state"] == "unavailable"


def test_employee_scope_isolation_for_recordings_review_and_member_analytics(
    client: TestClient,
) -> None:
    owner = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Scope Org",
            "owner_full_name": "Owner",
            "owner_email": "owner@scope3.example.com",
            "password": "StrongPass#2026",
        },
    ).json()
    org_id = uuid.UUID(owner["active_organization_id"])
    owner_hdr = {"Authorization": f"Bearer {owner['access_token']}"}

    with client.app.state.session_factory() as session:
        emp_role = session.scalar(
            select(Role).where(Role.organization_id == org_id, Role.name == "Employee")
        )
        auditor_role = session.scalar(
            select(Role).where(Role.organization_id == org_id, Role.name == "Read-only/Auditor")
        )
        assert emp_role is not None and auditor_role is not None

        def _add(email: str, role_id: uuid.UUID) -> None:
            u = User(
                email=email,
                full_name="Member",
                password_hash=hash_password("MemberPass#2026"),
                is_active=True,
                auth_epoch=1,
            )
            session.add(u)
            session.flush()
            session.add(
                OrganizationMembership(
                    organization_id=org_id, user_id=u.id, role_id=role_id, status="active"
                )
            )

        _add("emp1@scope3.example.com", emp_role.id)
        _add("emp2@scope3.example.com", emp_role.id)
        _add("auditor@scope3.example.com", auditor_role.id)
        session.commit()

    emp1_hdr = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'emp1@scope3.example.com', 'password': 'MemberPass#2026'}).json()['access_token']}"
    }
    emp2_hdr = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'emp2@scope3.example.com', 'password': 'MemberPass#2026'}).json()['access_token']}"
    }
    auditor_hdr = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'email': 'auditor@scope3.example.com', 'password': 'MemberPass#2026'}).json()['access_token']}"
    }

    wav = _make_wav(b"emp1-recording")
    sha = hashlib.sha256(wav).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=emp1_hdr,
        json={
            "client_upload_id": "emp1-rec-1",
            "filename": "emp1.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**emp1_hdr, "X-Chunk-SHA256": sha},
        content=wav,
    )
    client.post(f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=emp1_hdr)
    rec_id = init["recording_id"]

    # Emp2 cannot view Emp1's recording or intelligence
    assert client.get("/api/v1/recordings", headers=emp2_hdr).json() == []
    assert client.get(f"/api/v1/recordings/{rec_id}", headers=emp2_hdr).status_code == 403
    assert client.get(f"/api/v1/recordings/{rec_id}/intelligence", headers=emp2_hdr).status_code == 403

    # Auditor lacks ai:review permission -> cannot submit corrections
    assert (
        client.post(
            f"/api/v1/recordings/{rec_id}/corrections",
            headers=auditor_hdr,
            json={"target_category": "summary", "corrected_value": "x", "reason": "no perm"},
        ).status_code
        == 403
    )

    # Employee lacks analytics:read / team scope for /analytics/members -> denied (403)
    assert client.get("/api/v1/analytics/members", headers=emp1_hdr).status_code == 403
    # Owner sees member aggregation cleanly
    members_agg = client.get("/api/v1/analytics/members", headers=owner_hdr)
    assert members_agg.status_code == 200
    assert len(members_agg.json()["members"]) == 1


def test_remediation_intra_tenant_job_usage_and_sse_scope_isolation(client: TestClient) -> None:
    """Verify B1 (assigned jobs/replay), B2 (supervisor usage scope), and B3 (SSE filtering)."""
    import json
    from backend.modules.organization.domain.models import OrgUnit, OrgUnitMember

    owner = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Scope Isolation V2",
            "owner_full_name": "Owner",
            "owner_email": "owner@iso2.example.com",
            "password": "StrongPass#2026",
            "industry_type": "real_estate",
        },
    ).json()
    org_id = uuid.UUID(owner["active_organization_id"])
    owner_hdr = {"Authorization": f"Bearer {owner['access_token']}"}

    with client.app.state.session_factory() as db:
        emp_role = db.scalar(select(Role).where(Role.organization_id == org_id, Role.name == "Employee"))
        sup_role = db.scalar(select(Role).where(Role.organization_id == org_id, Role.name == "Supervisor"))
        assert emp_role is not None and sup_role is not None

        unit_alpha = OrgUnit(organization_id=org_id, name="Team Alpha", unit_type="team")
        unit_beta = OrgUnit(organization_id=org_id, name="Team Beta", unit_type="team")
        db.add_all([unit_alpha, unit_beta])
        db.flush()

        def _mk_member(email: str, role_id: uuid.UUID, unit: OrgUnit) -> None:
            u = User(
                email=email,
                full_name=email,
                password_hash=hash_password("MemberPass#2026"),
                is_active=True,
                auth_epoch=1,
            )
            db.add(u)
            db.flush()
            mem = OrganizationMembership(organization_id=org_id, user_id=u.id, role_id=role_id, status="active")
            db.add(mem)
            db.flush()
            db.add(OrgUnitMember(organization_id=org_id, org_unit_id=unit.id, membership_id=mem.id))

        _mk_member("e1@iso2.example.com", emp_role.id, unit_alpha)
        _mk_member("e2@iso2.example.com", emp_role.id, unit_beta)
        _mk_member("supa@iso2.example.com", sup_role.id, unit_alpha)
        db.commit()

    def _hdr(email: str) -> dict[str, str]:
        tok = client.post("/api/v1/auth/login", json={"email": email, "password": "MemberPass#2026"}).json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}

    e1_hdr = _hdr("e1@iso2.example.com")
    e2_hdr = _hdr("e2@iso2.example.com")
    supa_hdr = _hdr("supa@iso2.example.com")

    def _upload(hdr: dict[str, str], cid: str, tag: bytes) -> dict:
        wav = _make_wav(tag)
        sha = hashlib.sha256(wav).hexdigest()
        init = client.post(
            "/api/v1/recordings/upload-sessions",
            headers=hdr,
            json={
                "client_upload_id": cid,
                "filename": f"{cid}.wav",
                "mime_type": "audio/wav",
                "file_size_bytes": len(wav),
                "sha256_checksum": sha,
                "chunk_size_bytes": 4096,
            },
        ).json()
        client.put(
            f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
            headers={**hdr, "X-Chunk-SHA256": sha},
            content=wav,
        )
        return client.post(
            f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=hdr
        ).json()

    from backend.platform.errors import ValidationAppError

    # Emp 1 uploads -> failed job (for replay denial check), plus a successful upload; Emp 2 uploads in Team Beta
    client.app.state.ai_provider.next_error = ValidationAppError("Force fail for replay scope test")
    comp_e1_fail = _upload(e1_hdr, "iso2-e1-fail", b"team-alpha-fail")
    comp_e1_ok = _upload(e1_hdr, "iso2-e1-ok", b"team-alpha-ok")
    comp_e2_ok = _upload(e2_hdr, "iso2-e2-ok", b"team-beta-ok")

    rec_e1_id = comp_e1_ok["recording"]["id"]
    rec_e2_id = comp_e2_ok["recording"]["id"]
    job_e1_fail_id = comp_e1_fail["job_run_id"]

    # B1: Emp 2 cannot list Emp 1's jobs, view Emp 1's job details, or replay Emp 1's job
    e2_jobs = client.get("/api/v1/recordings/jobs", headers=e2_hdr).json()
    assert all(j["target_id"] == rec_e2_id for j in e2_jobs)
    assert client.get(f"/api/v1/recordings/jobs/{job_e1_fail_id}", headers=e2_hdr).status_code == 403
    assert client.post(f"/api/v1/recordings/jobs/{job_e1_fail_id}/replay", headers=e2_hdr).status_code == 403

    # Owner and Emp 1 CAN view/replay Emp 1's job
    assert client.get(f"/api/v1/recordings/jobs/{job_e1_fail_id}", headers=e1_hdr).status_code == 200
    assert client.post(f"/api/v1/recordings/jobs/{job_e1_fail_id}/replay", headers=e1_hdr).status_code == 200

    # B2: Supervisor of Team Alpha sees Team Alpha AI usage only, never Team Beta
    sup_usage = client.get("/api/v1/ai/usage", headers=supa_hdr)
    assert sup_usage.status_code == 200
    sup_rec_ids = {row["recording_id"] for row in sup_usage.json()}
    assert rec_e1_id in sup_rec_ids
    assert rec_e2_id not in sup_rec_ids
    owner_rec_ids = {row["recording_id"] for row in client.get("/api/v1/ai/usage", headers=owner_hdr).json()}
    assert {rec_e1_id, rec_e2_id}.issubset(owner_rec_ids)

    # B3: SSE server-side per-subscriber filtering & suspended-member stream termination
    async def _fake_pubsub(_channel: str):
        yield json.dumps({"event": "recording.job_completed", "data": {"job_run_id": comp_e1_ok["job_run_id"], "recording_id": rec_e1_id}})
        yield json.dumps({"event": "recording.job_completed", "data": {"job_run_id": comp_e2_ok["job_run_id"], "recording_id": rec_e2_id}})

    client.app.state.sse_pubsub_factory = _fake_pubsub
    try:
        sse_e2 = client.get("/api/v1/events/stream", headers=e2_hdr).text
        assert rec_e2_id in sse_e2
        assert rec_e1_id not in sse_e2

        sse_supa = client.get("/api/v1/events/stream", headers=supa_hdr).text
        assert rec_e1_id in sse_supa
        assert rec_e2_id not in sse_supa

        sse_owner = client.get("/api/v1/events/stream", headers=owner_hdr).text
        assert rec_e1_id in sse_owner and rec_e2_id in sse_owner

        # Suspend Emp 2 -> SSE stream delivers nothing (or token rejected)
        with client.app.state.session_factory() as db:
            u2 = db.scalar(select(User).where(User.email == "e2@iso2.example.com"))
            assert u2 is not None
            m2 = db.scalar(select(OrganizationMembership).where(OrganizationMembership.user_id == u2.id))
            assert m2 is not None
            m2.status = "suspended"
            db.commit()
        assert client.get("/api/v1/events/stream", headers=e2_hdr).status_code == 403
    finally:
        client.app.state.sse_pubsub_factory = None
