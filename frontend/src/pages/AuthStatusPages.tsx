import { AuthError } from "@/components/auth/states/AuthError";
import { AuthSuccess } from "@/components/auth/states/AuthSuccess";
import { SessionExpired } from "@/components/auth/states/SessionExpired";
import { Unauthorized } from "@/components/auth/states/Unauthorized";

export function SessionExpiredPage() {
  return <SessionExpired />;
}

export function UnauthorizedPage() {
  return <Unauthorized />;
}

export function AuthErrorPage() {
  return <AuthError />;
}

export function AuthSuccessPage() {
  return <AuthSuccess />;
}
