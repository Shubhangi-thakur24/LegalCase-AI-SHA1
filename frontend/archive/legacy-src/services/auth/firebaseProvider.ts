import { ApiError } from "../apiClient";
import type { AuthUser } from "@/types/auth";
import type { AuthProvider } from "./types";
import {
  initFirebase,
  signInWithGoogle,
  signInWithApple,
  isFirebaseConfigured,
  signOutFirebase,
} from "../firebase";

interface FirebaseUserInfo {
  uid: string;
  email: string | null;
  displayName: string | null;
  emailVerified: boolean;
}

function normaliseFirebaseUser(firebaseUser: FirebaseUserInfo): AuthUser {
  return {
    id: firebaseUser.uid,
    email: firebaseUser.email ?? "",
    fullName: firebaseUser.displayName ?? firebaseUser.email ?? "User",
    role: "member",
    permissions: [],
    emailVerified: firebaseUser.emailVerified,
    createdAt: undefined,
  };
}

export const firebaseAuthProvider: AuthProvider = {
  mode: "firebase",

  async signIn(_payload, _signal) {
    throw new ApiError(
      "E-mail and password sign-in is not available in Firebase mode. Please sign in with Google or Apple instead.",
      { status: 400, code: "validation_error" }
    );
  },

  async signUp(_payload, _signal) {
    throw new ApiError(
      "Account creation is not available through Firebase. Please register with e-mail and password instead.",
      { status: 403, code: "email_already_registered" }
    );
  },

  async getSession(_signal) {
    if (!isFirebaseConfigured()) {
      throw new ApiError("Firebase Authentication is not configured.", { status: 503, code: "service_unavailable" });
    }
    initFirebase();
    return normaliseFirebaseUser({ uid: "", email: "", displayName: "", emailVerified: false });
  },

  async refreshSession() {
    if (!isFirebaseConfigured()) {
      throw new ApiError("Firebase Authentication is not configured.", { status: 503, code: "service_unavailable" });
    }
    initFirebase();
    return normaliseFirebaseUser({ uid: "", email: "", displayName: "", emailVerified: false });
  },

  async signOut() {
    try { await signOutFirebase(); } catch { /* Firebase sign-out must not block local sign-out */ }
  },

  async verifyEmail(_payload, _signal) {
    throw new ApiError(
      "E-mail verification is handled by Firebase. Verify your account with your identity provider.",
      { status: 400, code: "invalid_token" }
    );
  },

  async resendVerification(_email, _signal) {
    return { sent: false };
  },

  async requestPasswordReset(_email, _signal) {
    return { accepted: true };
  },

  async resetPassword(_payload, _signal) {
    throw new ApiError(
      "Password reset is handled by Firebase. Use your identity provider to reset your password.",
      { status: 400, code: "invalid_token" }
    );
  },
};

export { firebaseAuthProvider as authProvider };
export { initFirebase, signInWithApple, signInWithGoogle, isFirebaseConfigured };
