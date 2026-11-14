/** Shared authentication domain types. Shaped to match a FastAPI + JWT backend. */

export type UserRole = "member" | "admin" | "reviewer";

export interface AuthUser {
  id: string;
  email: string;
  fullName: string;
  role: UserRole;
  /** Backend-issued permission claims. Empty/absent means no explicit grant. */
  permissions?: string[];
  emailVerified: boolean;
  organisation?: string;
  createdAt?: string;
}

export interface AuthTokens {
  accessToken: string;
  /** FastAPI typically returns the refresh token as an httpOnly cookie. */
  refreshToken?: string;
  tokenType?: string;
  expiresIn?: number;
}

export type AuthErrorCode =
  | "invalid_credentials"
  | "email_not_verified"
  | "account_locked"
  | "email_already_registered"
  | "weak_password"
  | "invalid_token"
  | "token_expired"
  | "rate_limited"
  | "network_error"
  | "service_unavailable"
  | "unknown";

export interface AuthErrorPayload {
  code: AuthErrorCode;
  message: string;
  fieldErrors?: Record<string, string>;
  status: number;
}

export type AuthStatus =
  | "restoring"
  | "unauthenticated"
  | "authenticated"
  | "expired";
