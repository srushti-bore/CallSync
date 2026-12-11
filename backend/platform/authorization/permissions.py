"""Canonical CallSync P0 permission catalogue and default role definitions."""

from __future__ import annotations

SCOPE_RANK: dict[str, int] = {
    "self": 1,
    "assigned": 2,
    "team": 3,
    "hierarchy": 4,
    "organization": 5,
}

PERMISSION_CATALOGUE: frozenset[str] = frozenset(
    {
        "org:read",
        "org:update",
        "members:read",
        "members:manage",
        "roles:read",
        "roles:manage",
        "crm:read",
        "crm:write",
        "crm:delete",
        "crm:merge",
        "recordings:read",
        "recordings:upload",
        "recordings:delete",
        "ai:read",
        "ai:review",
        "analytics:read",
        "export:run",
        "audit:read",
    }
)

DEFAULT_ROLE_DEFINITIONS: dict[str, dict[str, object]] = {
    "Organization Owner": {
        "scope": "organization",
        "is_system": True,
        "permissions": sorted(PERMISSION_CATALOGUE),
    },
    "Organization Admin": {
        "scope": "organization",
        "is_system": True,
        "permissions": sorted(PERMISSION_CATALOGUE - {"org:update"}),
    },
    "Manager": {
        "scope": "hierarchy",
        "is_system": True,
        "permissions": [
            "org:read",
            "members:read",
            "crm:read",
            "crm:write",
            "crm:merge",
            "recordings:read",
            "recordings:upload",
            "ai:read",
            "ai:review",
            "analytics:read",
        ],
    },
    "Supervisor": {
        "scope": "team",
        "is_system": True,
        "permissions": [
            "org:read",
            "crm:read",
            "crm:write",
            "recordings:read",
            "ai:read",
            "ai:review",
            "analytics:read",
        ],
    },
    "Employee": {
        "scope": "assigned",
        "is_system": True,
        "permissions": [
            "org:read",
            "crm:read",
            "crm:write",
            "recordings:read",
            "recordings:upload",
            "ai:read",
            "ai:review",
        ],
    },
    "Read-only/Auditor": {
        "scope": "organization",
        "is_system": True,
        "permissions": [
            "org:read",
            "members:read",
            "roles:read",
            "crm:read",
            "recordings:read",
            "ai:read",
            "analytics:read",
            "audit:read",
        ],
    },
}
