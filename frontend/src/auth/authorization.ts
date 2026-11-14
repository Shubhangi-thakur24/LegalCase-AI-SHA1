import type { AuthUser, UserRole } from "@/types/auth";

/** Central authorization predicates for backend-issued claims. */
export function hasRole(user: AuthUser | null | undefined, roles: readonly UserRole[]) {
  return Boolean(user && roles.includes(user.role));
}

export function hasPermission(user: AuthUser | null | undefined, permission: string) {
  return Boolean(user?.permissions?.includes(permission));
}

export function hasAnyPermission(user: AuthUser | null | undefined, permissions: readonly string[]) {
  return permissions.length > 0 && permissions.some((permission) => hasPermission(user, permission));
}

export function hasEveryPermission(user: AuthUser | null | undefined, permissions: readonly string[]) {
  return permissions.length > 0 && permissions.every((permission) => hasPermission(user, permission));
}