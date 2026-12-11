"""JWT access token and opaque DB-backed refresh token primitives per ADR-004."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from jwt import InvalidTokenError

from backend.platform.errors import AuthenticationError


@dataclass(frozen=True)
class AccessTokenClaims:
    """Validated claims extracted from a short-lived CallSync JWT access token."""

    user_id: uuid.UUID
    jti: str
    auth_epoch: int
    organization_id: uuid.UUID | None
    issued_at: datetime
    expires_at: datetime


def create_access_token(
    *,
    user_id: uuid.UUID,
    auth_epoch: int,
    secret: str,
    algorithm: str = "HS256",
    expire_minutes: int = 15,
    organization_id: uuid.UUID | None = None,
) -> str:
    """Issue a short-lived signed JWT access token."""
    now = datetime.now(timezone.utc)
    payload: dict[str, object] = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "ver": auth_epoch,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expire_minutes)).timestamp()),
    }
    if organization_id is not None:
        payload["org_id"] = str(organization_id)
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(
    token: str,
    *,
    secret: str,
    algorithm: str = "HS256",
) -> AccessTokenClaims:
    """Decode and validate signature, expiry, and required CallSync claims."""
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={"require": ["sub", "jti", "ver", "iat", "exp"]},
        )
        org_raw = payload.get("org_id")
        return AccessTokenClaims(
            user_id=uuid.UUID(str(payload["sub"])),
            jti=str(payload["jti"]),
            auth_epoch=int(payload["ver"]),
            organization_id=uuid.UUID(str(org_raw)) if org_raw else None,
            issued_at=datetime.fromtimestamp(int(payload["iat"]), tz=timezone.utc),
            expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc),
        )
    except (InvalidTokenError, ValueError, KeyError) as exc:
        raise AuthenticationError("Invalid or expired access token.") from exc


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Hash an opaque refresh token deterministically using SHA-256 for DB storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
