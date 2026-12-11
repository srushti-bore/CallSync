"""Tests for Step 1 FastAPI health, custom Argon2id auth, token rotation/revocation, and audit."""

from __future__ import annotations

import uuid

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select

from backend.modules.audit.domain.models import AuditEvent
from backend.modules.identity_access.domain.models import User
from backend.platform.config import Settings
from backend.platform.errors import AuthorizationError
from backend.platform.observability import redact_mapping
from backend.platform.security import verify_password


def _register_org(client: TestClient, *, name: str, email: str, password: str = "StrongPass#2026") -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Owner User",
            "owner_email": email,
            "password": password,
            "industry_type": "real_estate",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_health_and_readiness(client: TestClient) -> None:
    live = client.get("/health")
    assert live.status_code == 200
    assert live.json() == {"status": "ok", "service": "callsync-api"}
    assert "X-Correlation-ID" in live.headers

    ready = client.get("/api/v1/health")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "ok"}


def test_register_uses_argon2id_and_creates_audit_event(client: TestClient) -> None:
    tokens = _register_org(client, name="Acme Realty", email="owner@acme.example.com")
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["active_organization_id"]

    with client.app.state.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "owner@acme.example.com"))
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert verify_password("StrongPass#2026", user.password_hash)

    audit_resp = client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert audit_resp.status_code == 200
    actions = [ev["action"] for ev in audit_resp.json()]
    assert "organization.created" in actions


def test_login_failure_returns_structured_error_without_leak(client: TestClient) -> None:
    _register_org(client, name="Beta Corp", email="owner@beta.example.com")
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@beta.example.com", "password": "WrongPassword!"},
        headers={"X-Correlation-ID": "req_test_123"},
    )
    assert bad.status_code == 401
    body = bad.json()
    assert body["error"]["code"] == "AUTHENTICATION_FAILED"
    assert body["error"]["correlation_id"] == "req_test_123"
    assert "traceback" not in bad.text.lower()


def test_refresh_rotation_and_reuse_detection_revokes_family(client: TestClient) -> None:
    tokens = _register_org(client, name="Gamma Services", email="owner@gamma.example.com")
    first_refresh = tokens["refresh_token"]

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert rotated.status_code == 200
    second_refresh = rotated.json()["refresh_token"]
    assert second_refresh != first_refresh

    # Replay the already-rotated refresh token -> triggers family revocation.
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    # Subsequent attempt with the legitimate second refresh token must now also fail.
    subsequent = client.post("/api/v1/auth/refresh", json={"refresh_token": second_refresh})
    assert subsequent.status_code == 401


def test_logout_revokes_access_and_refresh_immediately(client: TestClient) -> None:
    tokens = _register_org(client, name="Delta Advisory", email="owner@delta.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": tokens["refresh_token"], "revoke_all_sessions": False},
    )
    assert logout_resp.status_code == 204

    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401

    refresh_after = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_after.status_code == 401


def test_audit_events_are_append_only(client: TestClient) -> None:
    tokens = _register_org(client, name="Epsilon Legal", email="owner@epsilon.example.com")
    org_id = uuid.UUID(tokens["active_organization_id"])

    with client.app.state.session_factory() as session:
        event_row = session.scalar(
            select(AuditEvent).where(AuditEvent.organization_id == org_id)
        )
        assert event_row is not None
        event_row.action = "tampered"
        with pytest.raises(AuthorizationError):
            session.flush()
        session.rollback()

        event_row = session.scalar(
            select(AuditEvent).where(AuditEvent.organization_id == org_id)
        )
        assert event_row is not None
        session.delete(event_row)
        with pytest.raises(AuthorizationError):
            session.flush()
        session.rollback()


def test_log_redaction_and_production_secret_validation() -> None:
    sanitized = redact_mapping(
        {
            "password": "secret-value",
            "nested": {"access_token": "jwt", "raw_audio": b"123", "safe": "ok"},
            "transcript": "private call text",
        }
    )
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["access_token"] == "[REDACTED]"
    assert sanitized["nested"]["raw_audio"] == "[REDACTED]"
    assert sanitized["nested"]["safe"] == "ok"
    assert sanitized["transcript"] == "[REDACTED]"

    with pytest.raises(ValidationError):
        Settings(env="production", jwt_secret="change-me")


def test_alembic_upgrade_and_downgrade_roundtrip(tmp_path) -> None:
    db_path = tmp_path / "roundtrip.db"
    url = f"sqlite+pysqlite:///{db_path.as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
