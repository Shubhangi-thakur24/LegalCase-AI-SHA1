import { ApiError, apiRequest, endpoints } from "../apiClient";
import { tokenStorage } from "../tokenStorage";
import type { AuthUser } from "@/types/auth";
import type { AuthProvider } from "./types";

/**
 * HTTP provider for the LegalCase FastAPI service.
 *
 * Expected endpoints (JSON):
 *   POST /auth/login               { email, password, remember } → { access_token, token_type, user }
 *   POST /auth/register            { full_name, email, organisation?, password } → { email, requires_verification }
 *   GET  /auth/me                  → user
 *   POST /auth/refresh             (httpOnly refresh cookie) → { access_token }
 *   POST /auth/logout
 *   POST /auth/verify-email        { token? , code?, email? } → { verified }
 *   POST /auth/resend-verification { email } → { sent }
 *   POST /auth/forgot-password     { email } → 202
 *   POST /auth/reset-password      { token, new_password } → { reset }
 */

function normaliseUser(
  raw: Partial<AuthUser> & Record<string, unknown>,
  authenticatedFallback = false
): AuthUser {
  const role = raw.role === "admin" || raw.role === "reviewer" || raw.role === "member" ? raw.role : "member";
  const permissions = Array.isArray(raw.permissions)
    ? raw.permissions.filter((permission): permission is string => typeof permission === "string" && Boolean(permission.trim()))
    : undefined;
  return {
    id: String(raw.id ?? ""),
    email: String(raw.email ?? ""),
    fullName: String(raw.full_name ?? raw.fullName ?? raw.name ?? ""),
    role,
    permissions,
    emailVerified: Boolean(raw.email_verified ?? raw.emailVerified ?? authenticatedFallback),
    organisation: raw.organisation ? String(raw.organisation) : undefined,
    createdAt: raw.created_at ? String(raw.created_at) : undefined,
  };
}

export const httpAuthProvider: AuthProvider = {
  mode: "http",

  async signIn(payload, signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.login, {
      method: "POST",
      body: {
        email: payload.email.trim().toLowerCase(),
        password: payload.password,
        remember: payload.remember ?? true,
      },
      auth: false,
      signal,
    });

    const accessToken = (data.access_token as string | undefined) ?? (data.accessToken as string | undefined);
    if (accessToken) tokenStorage.set(accessToken);

    const user = normaliseUser((data.user as Record<string, unknown>) ?? {}, true);
    return { user, accessToken };
  },

  async signUp(payload, signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.register, {
      method: "POST",
      body: {
        full_name: payload.fullName.trim(),
        email: payload.email.trim().toLowerCase(),
        organisation: payload.organisation?.trim() || undefined,
        password: payload.password,
      },
      auth: false,
      signal,
    });
    const email = String(data.email ?? payload.email.trim().toLowerCase());
    const accessToken = (data.access_token as string | undefined) ?? (data.accessToken as string | undefined);
    const rawUser = (data.user as Record<string, unknown> | undefined) ?? undefined;

    if (rawUser?.id) {
      if (accessToken) tokenStorage.set(accessToken);
      return {
        email,
        requiresVerification: false,
        user: normaliseUser(rawUser, true),
        accessToken,
      };
    }

    if (accessToken) {
      tokenStorage.set(accessToken);
      const user = await httpAuthProvider.getSession(signal);
      return { email, requiresVerification: false, user, accessToken };
    }

    // Backends that create the account without returning a session are followed
    // by a normal credential exchange. No frontend-only authentication is faked.
    const session = await httpAuthProvider.signIn({
      email,
      password: payload.password,
      remember: true,
    }, signal);
    return { email, requiresVerification: false, ...session };
  },

  async getSession(signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET", signal });
    return normaliseUser(data, true);
  },

  async refreshSession() {
    const data = await apiRequest<Record<string, unknown>>(endpoints.refresh, { method: "POST", auth: false });
    const token = (data.access_token as string | undefined) ?? null;
    if (token) tokenStorage.set(token);
    const me = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET" });
    return normaliseUser(me, true);
  },

  async signOut() {
    try {
      await apiRequest<void>(endpoints.logout, { method: "POST", body: {} });
    } catch (error) {
      // Signing out locally must always succeed, even if the server is unreachable.
      if (!(error instanceof ApiError)) throw error;
    } finally {
      tokenStorage.clear();
    }
  },

  async verifyEmail(payload, signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.verifyEmail, {
      method: "POST",
      body: { token: payload.token, code: payload.code, email: payload.email?.trim().toLowerCase() },
      auth: false,
      signal,
    });
    return { verified: Boolean(data.verified ?? true), email: payload.email?.trim().toLowerCase() };
  },

  async resendVerification(email, signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.resendVerification, {
      method: "POST",
      body: { email: email.trim().toLowerCase() },
      auth: false,
      signal,
    });
    return { sent: Boolean(data.sent ?? true) };
  },

  /** Always resolves, so a caller cannot discover whether an address is registered. */
  async requestPasswordReset(email, signal) {
    await apiRequest<Record<string, unknown>>(endpoints.forgotPassword, {
      method: "POST",
      body: { email: email.trim().toLowerCase() },
      auth: false,
      signal,
    });
    return { accepted: true };
  },

  async resetPassword(payload, signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.resetPassword, {
      method: "POST",
      body: { token: payload.token, new_password: payload.password },
      auth: false,
      signal,
    });
    const reset = Boolean(data.reset ?? true);
    const accessToken = (data.access_token as string | undefined) ?? (data.accessToken as string | undefined);
    const rawUser = data.user as Record<string, unknown> | undefined;
    if (reset && accessToken && rawUser) {
      tokenStorage.set(accessToken);
      return { reset, user: normaliseUser(rawUser, true), accessToken };
    }
    const email = typeof data.email === "string" ? data.email : undefined;
    if (reset && email) {
      try {
        const session = await httpAuthProvider.signIn({ email, password: payload.password, remember: true }, signal);
        return { reset, ...session };
      } catch {
        // The password was changed successfully. If the API does not permit an
        // immediate session, the UI safely falls back to the sign-in screen.
      }
    }
    return { reset };
  },
};
