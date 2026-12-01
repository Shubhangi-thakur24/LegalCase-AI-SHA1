import type { ReactNode } from "react";
import type { UserRole } from "@/types/auth";
import { useAuthorization } from "@/hooks/useAuthorization";

/**
 * Permission-aware UI boundary. It never substitutes for backend enforcement.
 * No permission is inferred from a role unless `roles` is explicitly supplied.
 */
export function RequirePermission({
  permission,
  permissions,
  roles,
  requireAll = false,
  fallback = null,
  children,
}: {
  permission?: string;
  permissions?: readonly string[];
  roles?: readonly UserRole[];
  requireAll?: boolean;
  fallback?: ReactNode;
  children: ReactNode;
}) {
  const authorization = useAuthorization();
  const requested = permission ? [permission] : permissions ?? [];
  const permissionAllowed = requested.length === 0
    || (requireAll ? authorization.hasEveryPermission(requested) : authorization.hasAnyPermission(requested));
  const roleAllowed = !roles || roles.length === 0 || authorization.hasRole(roles);
  return permissionAllowed && roleAllowed ? <>{children}</> : <>{fallback}</>;
}