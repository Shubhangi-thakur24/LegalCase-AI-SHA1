import { httpAuthProvider } from "./auth/httpProvider";
import { localAuthProvider } from "./auth/localProvider";
import type { AuthProvider, AuthProviderMode } from "./auth/types";

/**
 * Authentication facade.
 *
 * The application talks only to `authService`. Which implementation sits behind it
 * is decided once, from configuration:
 *
 *   VITE_AUTH_PROVIDER=http|local   explicit choice
 *   VITE_API_BASE_URL=<url>         implies "http" when set
 *   (nothing configured)            "local" — accounts live securely on the device
 */
export function resolveAuthProviderMode(): AuthProviderMode {
  const explicit = String(import.meta.env.VITE_AUTH_PROVIDER ?? "").trim().toLowerCase();
  if (explicit === "http" || explicit === "local") return explicit;
  return String(import.meta.env.VITE_API_BASE_URL ?? "").trim() ? "http" : "local";
}

export const authProviderMode: AuthProviderMode = resolveAuthProviderMode();

export const authService: AuthProvider = authProviderMode === "http" ? httpAuthProvider : localAuthProvider;

export type {
  AuthProvider,
  AuthProviderMode,
  DeliveryPreview,
  ProfileUpdatePayload,
  LoginPayload,
  RegisterPayload,
  ResendResult,
  ResetRequestResult,
  ResetResult,
  SignUpResult,
  VerifyResult,
} from "./auth/types";
