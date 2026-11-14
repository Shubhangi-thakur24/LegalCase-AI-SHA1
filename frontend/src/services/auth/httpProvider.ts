import { ApiError, apiRequest, endpoints } from "../apiClient";
import type { AuthUser } from "@/types/auth";
import type { AuthProvider, SignUpResult, ResetRequestResult, DeliveryPreview } from "./types";
import { tokenStorage } from "../tokenStorage";

export function toAuthUser(raw: Record<string, unknown>): AuthUser {
  const roleStr = String(raw.role ?? "").trim().toUpperCase();
  const role: AuthUser["role"] =
    roleStr === "ADMIN" || roleStr === "SUPERADMIN"
      ? "admin"
      : roleStr === "REVIEWER"
        ? "reviewer"
        : roleStr === "ADVOCATE"
          ? "advocate"
          : roleStr === "RESEARCHER"
            ? "researcher"
            : roleStr === "COUNSEL"
              ? "counsel"
              : roleStr === "INDIVIDUAL"
                ? "individual"
                : "member";
  return {
    id: String(raw.id ?? ""),
    email: String(raw.email ?? ""),
    fullName: String(raw.full_name ?? raw.fullName ?? ""),
    role,
    rawRole: roleStr,
    phone: (raw.phone as string | undefined) ?? undefined,
    organisation: (raw.organisation as string | undefined) ?? undefined,
    platformGoal: (raw.platform_goal as string | undefined) ?? (raw.platformGoal as string | undefined) ?? undefined,
    permissions: Array.isArray(raw.permissions) ? (raw.permissions as string[]) : [],
    emailVerified: Boolean(raw.is_verified ?? raw.email_verified ?? raw.emailVerified),
    createdAt: (raw.created_at ?? raw.createdAt) ? String(raw.created_at ?? raw.createdAt) : undefined,
    avatarUrl: (raw.avatar_url as string | undefined) ?? (raw.avatarUrl as string | undefined) ?? undefined,
  };
}

export const httpAuthProvider: AuthProvider = {
  mode: "http",

  async signIn(payload, signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.login, {
      method: "POST",
      body: { email: payload.email, password: payload.password },
      auth: false,
      signal,
    });
    const accessToken = (data.access_token as string | undefined) ?? "";
    if (accessToken) tokenStorage.set(accessToken);

    let rawUser = data.user as Record<string, unknown> | undefined;
    if (!rawUser || !rawUser.id) {
      try {
        rawUser = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET", signal });
      } catch {
        rawUser = data;
      }
    }
    return { user: toAuthUser(rawUser), accessToken };
  },

  async signUp(payload, signal): Promise<SignUpResult> {
    const data = await apiRequest<Record<string, unknown>>(endpoints.register, {
      method: "POST",
      body: {
        email: payload.email,
        password: payload.password,
        full_name: payload.fullName,
        organisation: payload.organisation,
        phone: payload.phone,
        phone_verification_proof: payload.phoneVerificationProof,
      },
      auth: false,
      signal,
    });

    let user = toAuthUser(data);
    let accessToken = (data.access_token as string | undefined);

    if (!accessToken) {
      try {
        const loginRes = await httpAuthProvider.signIn({
          email: payload.email,
          password: payload.password,
        }, signal);
        user = loginRes.user;
        accessToken = loginRes.accessToken;
      } catch {
        // Fallback: registration succeeded, user can proceed to verify or sign in
      }
    }

    return { user, email: String(data.email ?? payload.email), requiresVerification: false, accessToken };
  },

  async getSession(signal) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET", signal });
    return toAuthUser(data);
  },

  async refreshSession() {
    const data = await apiRequest<Record<string, unknown>>(endpoints.refresh, {
      method: "POST",
      auth: false,
    });
    const token = (data.access_token as string | undefined);
    if (token) tokenStorage.set(token);
    const me = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET" });
    return toAuthUser(me);
  },

  async signOut() {
    try {
      await apiRequest<void>(endpoints.logout, { method: "POST", body: {} });
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
    } finally {
      tokenStorage.clear();
    }
  },

  async verifyEmail(payload, signal) {
    return apiRequest<{ verified: boolean; email?: string }>(endpoints.verifyEmail, {
      method: "POST",
      body: payload,
      signal,
    });
  },

  async resendVerification(email, signal) {
    return apiRequest<{ sent: boolean; delivery?: DeliveryPreview; alreadyVerified?: boolean }>(
      endpoints.resendVerification,
      {
        method: "POST",
        body: { email },
        signal,
      }
    );
  },

  async requestPasswordReset(email, signal): Promise<ResetRequestResult> {
    const data = await apiRequest<{ accepted: true; delivery?: { channel: string; code?: string; link?: string; expiresAt: string } }>(
      endpoints.forgotPassword,
      { method: "POST", body: { email }, signal },
    );
    return {
      accepted: true,
      ...(data.delivery ? { delivery: data.delivery as DeliveryPreview } : undefined),
    };
  },

  async resetPassword(payload, signal) {
    const data = await apiRequest<Record<string, unknown>>(
      endpoints.resetPassword,
      { method: "POST", body: { token: payload.token, new_password: payload.password }, signal },
    );
    const accessToken = (data.access_token as string | undefined);
    if (accessToken) tokenStorage.set(accessToken);

    const rawUser = data.user ? (data.user as Record<string, unknown>) : undefined;
    return {
      reset: Boolean(data.reset),
      user: rawUser ? toAuthUser(rawUser) : undefined,
      accessToken,
    };
  },
};
