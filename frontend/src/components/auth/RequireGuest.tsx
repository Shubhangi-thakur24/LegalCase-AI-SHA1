import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import { AuthLoading } from "./states/AuthLoading";

export interface RequireGuestProps {
  children: ReactNode;
}

const AUTH_ROUTES = ["/login", "/register", "/forgot-password", "/reset-password"];

/**
 * Keeps signed-in users out of the sign-in and sign-up screens.
 * A visitor who arrived from a protected page is returned there after signing in.
 */
export function RequireGuest({ children }: RequireGuestProps) {
  const { status, user, initialised } = useAuth();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const destination = from && !AUTH_ROUTES.some((route) => from.startsWith(route)) ? from : "/dashboard";

  if (status === "restoring" || !initialised) {
    return <AuthLoading label="Checking your session" />;
  }

  if (status === "authenticated" && user) {
    return <Navigate to={destination} replace />;
  }

  return <>{children}</>;
}
