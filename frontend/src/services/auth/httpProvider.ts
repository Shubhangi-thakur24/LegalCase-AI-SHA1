import { ApiError, apiRequest, endpoints, readCookie, requestRefresh } from "../apiClient";
import type { AuthUser } from "@/types/auth";
import type {
  AuthProvider,
  DeliveryPreview,
  ProfileUpdatePayload,
  ResetRequestResult,
  SendOtpResult,
  SignUpResult,
  VerifyPhoneOtpResult,
} from "./types";
import { tokenStorage } from "../tokenStorage";

export function toAuthUser(raw: Record<string, unknown>): AuthUser {
  const roleStr = String(raw.role ?? "").trim().toUpperCase();
  const role: AuthUser["role"] =
    roleStr === "SUPER_ADMIN" || roleStr === "SUPERADMIN"
      ? "super_admin"
      : roleStr === "ADMIN"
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
    pendingEmail: (raw.pending_email as string | undefined) ?? undefined,
    fullName: String(raw.full_name ?? raw.fullName ?? ""),
    role,
    rawRole: roleStr,
    phone: (raw.phone as string | undefined) ?? undefined,
    organisation: (raw.organisation as string | undefined) ?? undefined,
    platformGoal: (raw.platform_goal as string | undefined) ?? (raw.platformGoal as string | undefined) ?? undefined,
    professionalRole: (raw.professional_role as string | undefined) ?? (raw.professionalRole as string | undefined) ?? undefined,
    roleDetail: (raw.role_detail as string | undefined) ?? (raw.roleDetail as string | undefined) ?? undefined,
    linkedinUrl: (raw.linkedin_url as string | undefined) ?? (raw.linkedinUrl as string | undefined) ?? undefined,
    permissions: Array.isArray(raw.permissions) ? (raw.permissions as string[]) : [],
    emailVerified: Boolean(raw.is_verified ?? raw.email_verified ?? raw.emailVerified),
    createdAt: (raw.created_at ?? raw.createdAt) ? String(raw.created_at ?? raw.createdAt) : undefined,
    avatarUrl: (raw.avatar_url as string | undefined) ?? (raw.avatarUrl as string | undefined) ?? undefined,
    isNewUser: Boolean(raw.is_new_user ?? raw.isNewUser),
    hasFirebaseLogin: Boolean(raw.has_firebase_login ?? raw.hasFirebaseLogin),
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

    return {
      user: data.id ? toAuthUser(data) : undefined,
      email: String(data.email ?? payload.email),
      requiresVerification: Boolean(data.requires_verification ?? true),
    };
  },

  async getSession(signal) {
    if (!tokenStorage.get()) {
      if (!readCookie("csrf_token")) {
        throw new ApiError("No active session", { status: 401, code: "invalid_credentials" });
      }
      return httpAuthProvider.refreshSession(signal);
    }
    const data = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET", signal });
    return toAuthUser(data);
  },

  async updateProfile(payload: ProfileUpdatePayload) {
    const data = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "PATCH", body: payload });
    return toAuthUser(data);
  },

  async refreshSession(signal?: AbortSignal) {
    const token = await requestRefresh(signal);
    if (!token) {
      throw new ApiError("Session expired", { status: 401, code: "invalid_credentials" });
    }
    const me = await apiRequest<Record<string, unknown>>(endpoints.me, { method: "GET", signal });
    return toAuthUser(me);
  },

  async signOut() {
    try {
      await apiRequest<void>(endpoints.logout, { method: "POST", body: {} });
    } catch (error) {
      // A revoked session is already signed out; transient failures must be visible.
      if (!(error instanceof ApiError) || error.status !== 401) throw error;
    }
    tokenStorage.clear();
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

  async sendEmailOtp(email, signal) {
    return apiRequest<SendOtpResult>(endpoints.sendEmailOtp, {
      method: "POST",
      body: { email },
      signal,
    });
  },

  async sendPhoneOtp(phone, signal) {
    return apiRequest<SendOtpResult>(endpoints.sendPhoneOtp, {
      method: "POST",
      body: { phone },
      signal,
    });
  },

  async verifyPhoneOtp(phone, otp, signal) {
    return apiRequest<VerifyPhoneOtpResult>(endpoints.verifyPhoneOtp, {
      method: "POST",
      body: { phone, otp },
      signal,
    });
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
