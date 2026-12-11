export function hasPermission(
  permissions: readonly string[] | undefined | null,
  required: string | string[]
): boolean {
  if (!permissions || permissions.length === 0) return false;
  if (Array.isArray(required)) {
    return required.some((perm) => permissions.includes(perm));
  }
  return permissions.includes(required);
}

export function canAccessCrmWrite(permissions?: readonly string[] | null) {
  return hasPermission(permissions, "crm:write");
}

export function canAccessCrmMerge(permissions?: readonly string[] | null) {
  return hasPermission(permissions, "crm:merge");
}

export function canReviewAi(permissions?: readonly string[] | null) {
  return hasPermission(permissions, "ai:review");
}

export function canManageOrg(permissions?: readonly string[] | null) {
  return hasPermission(permissions, ["org:update", "members:manage", "roles:manage"]);
}
