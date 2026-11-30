import { initializeApp, type FirebaseApp } from "firebase/app";
import {
  getAuth,
  type Auth,
  GoogleAuthProvider,
  OAuthProvider,
  signInWithPopup,
  type UserCredential,
} from "firebase/auth";

/** Client-safe Firebase configuration only. Admin credentials never live here. */
export interface FirebaseConfig {
  apiKey: string;
  authDomain: string;
  projectId: string;
  appId?: string;
  measurementId?: string;
}

export type FirebaseSignInProvider = "google.com" | "apple.com";

export interface FirebaseSignInResult {
  idToken: string;
  uid: string;
  email: string | null;
  displayName: string | null;
  provider: FirebaseSignInProvider;
}

export type FirebaseSignInErrorCode =
  | "not_configured"
  | "cancelled"
  | "popup_blocked"
  | "network_unavailable"
  | "provider_failure"
  | "unknown";

export interface FirebaseSignInError {
  code: FirebaseSignInErrorCode;
  message: string;
}

function readFirebaseConfig(): FirebaseConfig | null {
  const get = (key: string): string | undefined => {
    const env = (import.meta.env ?? {}) as Record<string, string | undefined>;
    if (env[key] === undefined && typeof process !== "undefined" && process.env) {
      const processValue = process.env[key];
      if (processValue !== undefined) return String(processValue).trim() || undefined;
    }
    const value = env[key];
    return value ? String(value).trim() : undefined;
  };

  const apiKey = get("VITE_FIREBASE_API_KEY");
  const authDomain = get("VITE_FIREBASE_AUTH_DOMAIN");
  const projectId = get("VITE_FIREBASE_PROJECT_ID");

  if (!apiKey || !authDomain || !projectId) return null;

  return {
    apiKey,
    authDomain,
    projectId,
    appId: get("VITE_FIREBASE_APP_ID"),
    measurementId: get("VITE_FIREBASE_MEASUREMENT_ID"),
  };
}

let app: FirebaseApp | null = null;
let authInstance: Auth | null = null;

function getFirebaseAuth(): Auth | null {
  if (authInstance) return authInstance;
  const config = readFirebaseConfig();
  if (!config) return null;
  try {
    app = initializeApp(config);
    authInstance = getAuth(app);
    return authInstance;
  } catch {
    return null;
  }
}

function isConfigured(): boolean {
  return readFirebaseConfig() !== null;
}

export function classifyError(error: unknown): FirebaseSignInError {
  const fallback: FirebaseSignInError = { code: "unknown", message: "Sign-in failed. Please try again." };

  const code = error && typeof error === "object" && "code" in error
    ? String((error as Record<string, unknown>).code)
    : error instanceof Error ? String((error as { code?: string }).code) : "";

  if (code === "auth/popup-blocked") {
    return { code: "popup_blocked", message: "A popup blocker prevented the sign-in window. Please allow popups for this site and try again." };
  }
  if (code === "auth/popup-closed-by-user" || code === "auth/cancelled-popup-request") {
    return { code: "cancelled", message: "Sign-in was cancelled. You can try again." };
  }
  if (code === "auth/network-request-failed") {
    return { code: "network_unavailable", message: "We could not reach the sign-in service. Please check your connection and try again." };
  }
  if (code === "auth/operation-not-allowed" || code === "auth/configuration-not-found") {
    return { code: "not_configured", message: "This sign-in method is not configured. Please use e-mail and password instead." };
  }
  if (code === "auth/invalid-verification-code" || code === "auth/invalid-verification-id" || code === "auth/missing-verification-code" || code === "auth/missing-verification-id") {
    return { code: "provider_failure", message: "The sign-in provider could not verify your identity. Please try again." };
  }
  if (code && code.includes("popup-blocked")) return { code: "popup_blocked", message: fallback.message };
  if (code && (code.includes("cancelled") || code.includes("closed-by-user"))) return { code: "cancelled", message: fallback.message };
  if (code && code.includes("network")) return { code: "network_unavailable", message: fallback.message };

  if (error instanceof Error) {
    return { ...fallback, message: error.message || fallback.message };
  }
  return fallback;
}

function buildProvider(provider: FirebaseSignInProvider): GoogleAuthProvider | OAuthProvider {
  if (provider === "google.com") {
    const google = new GoogleAuthProvider();
    google.addScope("email");
    google.addScope("profile");
    return google;
  }

  const apple = new OAuthProvider("apple.com");
  apple.addScope("email");
  apple.addScope("name");
  return apple;
}

export async function signInWithFirebase(provider: FirebaseSignInProvider): Promise<FirebaseSignInResult> {
  if (!isConfigured()) {
    throw classifyError({ code: "auth/configuration-not-found" });
  }

  const auth = getFirebaseAuth();
  if (!auth) {
    throw classifyError({ code: "auth/configuration-not-found" });
  }

  const firebaseProvider = buildProvider(provider);
  let credential: UserCredential;
  try {
    credential = await signInWithPopup(auth, firebaseProvider);
  } catch (error) {
    throw classifyError(error);
  }

  const user = credential.user;
  if (!user) {
    throw classifyError({ code: "auth/unknown-error", message: "No user returned by the sign-in provider." });
  }

  await user.getIdToken(true);
  const idToken = await user.getIdToken();

  return {
    idToken,
    uid: user.uid,
    email: user.email ?? null,
    displayName: user.displayName ?? null,
    provider,
  };
}

export { isConfigured };
