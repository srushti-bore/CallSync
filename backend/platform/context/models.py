"""Immutable request and tenant-scoped actor contexts."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RequestContext:
    """Transport-level context bound to each incoming HTTP request or job."""

    correlation_id: str
    client_ip: str | None = None
    user_agent: str | None = None


@dataclass(frozen=True)
class ActorContext:
    """Validated authenticated user and active organization authorization context."""

    user_id: uuid.UUID
    organization_id: uuid.UUID
    membership_id: uuid.UUID
    role_id: uuid.UUID
    role_name: str
    scope: str
    permissions: frozenset[str] = field(default_factory=frozenset)
    is_super_admin: bool = False
    correlation_id: str = ""

    def has_permission(self, permission: str) -> bool:
        """Check whether the actor holds the requested explicit permission."""
        return permission in self.permissions
