import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import { AuthLoading } from "./states/AuthLoading";
import { authDestination } from "@/utils/authDestination";

export interface RequireGuestProps {
  children: ReactNode;
}

const AUTH_ROUTES = ["/login", "/register", "/forgot-password", "/reset-password"];


export function RequireGuest({ children }: RequireGuestProps) {
  const { status, user, initialised } = useAuth();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const destination = from && !AUTH_ROUTES.some((route) => from.startsWith(route)) ? from : "/dashboard";

  if (status === "restoring" || !initialised) {
    return <AuthLoading label="Checking your session" />;
  }

  if (status === "authenticated" && user) {
    return <Navigate to={authDestination(user, destination)} replace />;
  }

  return <>{children}</>;
}
