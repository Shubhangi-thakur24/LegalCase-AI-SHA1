import { type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import type { AuthUser } from "@/types/auth";
import { hasAnyPermission, hasEveryPermission, hasRole } from "@/auth/authorization";
import { AuthLoading } from "./states/AuthLoading";
import { ServiceUnavailable } from "./states/ServiceUnavailable";
import { protectedLoginState } from "@/utils/entryExperience";

export interface ProtectedRouteProps {
  children?: ReactNode;
  /** Restrict the route to specific roles. Unmatched roles render the unauthorized screen. */
  allow?: AuthUser["role"][];
  permissions?: string[];
  requireAllPermissions?: boolean;
}

/**
 * Gate for authenticated areas.
 *
 * restoring       → full-screen loading while the refresh cookie is checked
 * unauthenticated → redirect to /login, remembering the destination
 * expired         → redirect to /session-expired
 * authenticated   → render children (or the nested <Outlet /> from the router)
 */
export function ProtectedRoute({ children, allow, permissions, requireAllPermissions = false }: ProtectedRouteProps) {
  const { status, user, initialised } = useAuth();
  const location = useLocation();

  if (status === "restoring" || !initialised) {
    return <AuthLoading label="Restoring your secure session" />;
  }

  if (status === "expired") {
    return <Navigate to="/session-expired" replace state={{ from: location.pathname }} />;
  }

  if (status === "unauthenticated") {
    return (
      <Navigate
        to="/login"
        replace
        state={protectedLoginState(location.pathname, location.search)}
      />
    );
  }

  if (status === "authenticated" && !user) {
    return <AuthLoading label="Preparing your workspace" />;
  }


  if (status === "authenticated" && user) {
    if (!user.emailVerified && !location.pathname.startsWith("/verify-account")) {
      return <Navigate to={`/verify-account?email=${encodeURIComponent(user.email)}`} replace />;
    }
    const roleAllowed = !allow?.length || hasRole(user, allow);
    const permissionAllowed = !permissions?.length
      || (requireAllPermissions ? hasEveryPermission(user, permissions) : hasAnyPermission(user, permissions));
    if (!roleAllowed || !permissionAllowed) {
      return (
        <Navigate
          to="/unauthorized"
          replace
          state={{ from: location.pathname, required: allow, permissions }}
        />
      );
    }
  }

  if (status === "authenticated") return <>{children}</>;

  // The API has not answered yet — show an honest state instead of an empty screen.
  return <ServiceUnavailable />;
}
