from backend.platform.authorization.permissions import (
    DEFAULT_ROLE_DEFINITIONS,
    PERMISSION_CATALOGUE,
    SCOPE_RANK,
)
from backend.platform.authorization.policy import (
    assert_no_privilege_escalation,
    require_permission,
)

__all__ = [
    "DEFAULT_ROLE_DEFINITIONS",
    "PERMISSION_CATALOGUE",
    "SCOPE_RANK",
    "assert_no_privilege_escalation",
    "require_permission",
]
