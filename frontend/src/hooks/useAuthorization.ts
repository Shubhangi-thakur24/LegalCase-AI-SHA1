import { useCallback } from "react";
import { useAuth } from "./useAuth";
import { hasAnyPermission, hasEveryPermission, hasPermission, hasRole } from "@/auth/authorization";
import type { UserRole } from "@/types/auth";

/** Role/permission UX checks over the existing AuthContext. */
export function useAuthorization() {
  const { user } = useAuth();
  return {
    user,
    hasRole: useCallback((roles: readonly UserRole[]) => hasRole(user, roles), [user]),
    hasPermission: useCallback((permission: string) => hasPermission(user, permission), [user]),
    hasAnyPermission: useCallback((permissions: readonly string[]) => hasAnyPermission(user, permissions), [user]),
    hasEveryPermission: useCallback((permissions: readonly string[]) => hasEveryPermission(user, permissions), [user]),
  };
}