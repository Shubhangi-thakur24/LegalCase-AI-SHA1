import type { AuthUser } from "@/types/auth";

export type AuthProviderMode = "http" | "local";

export interface LoginPayload {
  email: string;
  password: string;
  remember?: boolean;
}

export interface RegisterPayload {
  fullName: string;
  email: string;
  organisation?: string;
  phone?: string;
  phoneVerificationProof?: string;
  password: string;
}

/**
 * How a one-time code or link reached the user. `preview` means it is shown in
 * the interface because no mail transport exists (local secure mode). The HTTP
 * provider never returns a preview: the backend e-mails the user directly.
 */
export interface DeliveryPreview {
  channel: "preview";
  code?: string;
  link?: string;
  expiresAt: string;
}

export interface SignInResult {
  user: AuthUser;
  accessToken?: string;
  expiresAt?: string;
}

export interface SignUpResult {
  user?: AuthUser;
  accessToken?: string;
  email: string;
  requiresVerification: boolean;
}

export interface VerifyResult {
  verified: boolean;
  email?: string;
  alreadyVerified?: boolean;
}

export interface ResendResult {
  sent: boolean;
  alreadyVerified?: boolean;
  delivery?: DeliveryPreview;
}

export interface ResetRequestResult {
  accepted: true;
  delivery?: DeliveryPreview;
}

export interface SendOtpResult {
  accepted: boolean;
  delivery?: {
    channel: "sms" | "voice" | "preview";
    code?: string;
    expiresAt: string;
  };
}

export interface VerifyPhoneOtpResult {
  verified: boolean;
  phone: string;
}

export interface ResetResult {
  reset: boolean;
  user?: AuthUser;
  accessToken?: string;
  expiresAt?: string;
}

export interface ProfileUpdatePayload {
  full_name?: string;
  email?: string;
  professional_role?: string;
  platform_goal?: string;
  role_detail?: string;
  linkedin_url?: string;
}

/** Every authentication backend implements this contract. */
export interface AuthProvider {
  readonly mode: AuthProviderMode;
  signIn(payload: LoginPayload, signal?: AbortSignal): Promise<SignInResult>;
  signUp(payload: RegisterPayload, signal?: AbortSignal): Promise<SignUpResult>;
  getSession(signal?: AbortSignal): Promise<AuthUser>;
  refreshSession(signal?: AbortSignal): Promise<AuthUser>;
  signOut(): Promise<void>;
  verifyEmail(payload: { token?: string; code?: string; email?: string }, signal?: AbortSignal): Promise<VerifyResult>;
  resendVerification(email: string, signal?: AbortSignal): Promise<ResendResult>;
  sendEmailOtp(email: string, signal?: AbortSignal): Promise<SendOtpResult>;
  sendPhoneOtp(phone: string, signal?: AbortSignal): Promise<SendOtpResult>;
  verifyPhoneOtp(phone: string, otp: string, signal?: AbortSignal): Promise<VerifyPhoneOtpResult>;
  requestPasswordReset(email: string, signal?: AbortSignal): Promise<ResetRequestResult>;
  resetPassword(payload: { token: string; password: string }, signal?: AbortSignal): Promise<ResetResult>;
  updateProfile(payload: ProfileUpdatePayload): Promise<AuthUser>;
  /** Present only on providers that keep data on the device. */
  wipeLocalData?(): Promise<void>;
}
