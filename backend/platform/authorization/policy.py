"""Server-side RBAC policy and privilege-escalation guards."""

from __future__ import annotations

from collections.abc import Iterable

from backend.platform.authorization.permissions import PERMISSION_CATALOGUE, SCOPE_RANK
from backend.platform.context import ActorContext
from backend.platform.errors import AuthorizationError, ValidationAppError


def require_permission(actor: ActorContext, permission: str) -> None:
    """Deny access unless the actor explicitly holds the required permission."""
    if not actor.has_permission(permission):
        raise AuthorizationError(f"Missing required permission: {permission}.")


def assert_no_privilege_escalation(
    actor: ActorContext,
    *,
    target_permissions: Iterable[str],
    target_scope: str,
) -> None:
    """Prevent an administrator from granting permissions or scopes above their own grant."""
    if target_scope not in SCOPE_RANK:
        raise ValidationAppError(f"Unsupported authorization scope: {target_scope}.")
    requested = set(target_permissions)
    unknown = requested - PERMISSION_CATALOGUE
    if unknown:
        raise ValidationAppError(f"Unknown permissions: {', '.join(sorted(unknown))}.")
    if SCOPE_RANK[target_scope] > SCOPE_RANK.get(actor.scope, 0):
        raise AuthorizationError("Cannot grant a scope broader than your own active scope.")
    exceeding = requested - set(actor.permissions)
    if exceeding:
        raise AuthorizationError(
            f"Cannot grant permissions outside your own grant: {', '.join(sorted(exceeding))}."
        )
