import { getApp, getApps, initializeApp, type FirebaseApp } from "firebase/app";
import {
  getAuth,
  type Auth,
  GoogleAuthProvider,
  OAuthProvider,
  signInWithPopup,
  signInWithPhoneNumber,
  RecaptchaVerifier,
  getRedirectResult,
  onAuthStateChanged,
  signOut as firebaseSignOut,
} from "firebase/auth";

export interface FirebaseConfig {
  apiKey: string;
  authDomain: string;
  projectId: string;
  storageBucket?: string;
  messagingSenderId?: string;
  appId?: string;
  measurementId?: string;
}

let app: FirebaseApp | null = null;
let auth: Auth | null = null;
let initialized = false;
let runtimeConfig: FirebaseConfig | null = null;
const RUNTIME_CONFIG_CACHE_KEY = "legalcase.firebase_web_config";

function isValidFirebaseConfig(config: Partial<FirebaseConfig> | null | undefined): config is FirebaseConfig {
  return Boolean(
    config &&
      typeof config.apiKey === "string" && config.apiKey.trim() &&
      typeof config.authDomain === "string" && config.authDomain.trim() &&
      typeof config.projectId === "string" && config.projectId.trim()
  );
}

function readCachedFirebaseConfig(): FirebaseConfig | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(RUNTIME_CONFIG_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<FirebaseConfig>;
    return isValidFirebaseConfig(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function setRuntimeFirebaseConfig(config: FirebaseConfig | null): void {
  runtimeConfig = isValidFirebaseConfig(config) ? config : null;
  if (typeof window !== "undefined") {
    try {
      if (runtimeConfig) window.localStorage.setItem(RUNTIME_CONFIG_CACHE_KEY, JSON.stringify(runtimeConfig));
      else window.localStorage.removeItem(RUNTIME_CONFIG_CACHE_KEY);
    } catch {
      // Ignore storage quota or private-mode restrictions.
    }
  }
  if (!auth) initialized = false;
}

export function getFirebaseConfig(): FirebaseConfig | null {
  if (isValidFirebaseConfig(runtimeConfig)) return runtimeConfig;

  const env = (import.meta.env ?? {}) as Record<string, string | undefined>;
  const rawJson = (env.VITE_FIREBASE_CONFIG ?? "").trim();
  if (rawJson) {
    try {
      const unwrapped =
        (rawJson.startsWith("'") && rawJson.endsWith("'")) ||
        (rawJson.startsWith('"') && rawJson.endsWith('"'))
          ? rawJson.slice(1, -1).trim()
          : rawJson;
      const parsed = JSON.parse(unwrapped) as Partial<FirebaseConfig>;
      if (isValidFirebaseConfig(parsed)) return parsed;
    } catch {
      // Fall through to individual VITE_FIREBASE_* variables.
    }
  }

  const readEnv = (key: string): string => (env[key] ?? "").trim();
  const individual: FirebaseConfig = {
    apiKey: readEnv("VITE_FIREBASE_API_KEY"),
    authDomain: readEnv("VITE_FIREBASE_AUTH_DOMAIN"),
    projectId: readEnv("VITE_FIREBASE_PROJECT_ID"),
    storageBucket: readEnv("VITE_FIREBASE_STORAGE_BUCKET") || undefined,
    messagingSenderId: readEnv("VITE_FIREBASE_MESSAGING_SENDER_ID") || undefined,
    appId: readEnv("VITE_FIREBASE_APP_ID") || undefined,
    measurementId: readEnv("VITE_FIREBASE_MEASUREMENT_ID") || undefined,
  };
  if (isValidFirebaseConfig(individual)) return individual;

  return readCachedFirebaseConfig();
}

export function isFirebaseConfigured(): boolean {
  return !!getFirebaseConfig();
}

export function initFirebase(): Auth | null {
  if (initialized && auth) return auth;
  const config = getFirebaseConfig();
  if (!config) { initialized = true; return null; }
  app = getApps().length > 0 ? getApp() : initializeApp(config);
  auth = getAuth(app);
  initialized = true;
  return auth;
}

export function getFirebaseAuth(): Auth | null {
  return auth;
}

export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account consent" });
export const appleProvider = new OAuthProvider("apple.com");

export interface FirebaseUserInfo {
  uid: string;
  email: string | null;
  displayName: string | null;
  emailVerified: boolean;
  phoneNumber: string | null;
  photoURL: string | null;
}

export async function signInWithGoogle(): Promise<FirebaseUserInfo> {
  if (!auth) throw new Error("Firebase not initialized");
  googleProvider.setCustomParameters({ prompt: "select_account consent" });
  const result = await signInWithPopup(auth, googleProvider);
  return {
    uid: result.user.uid,
    email: result.user.email,
    displayName: result.user.displayName,
    emailVerified: result.user.emailVerified,
    phoneNumber: result.user.phoneNumber,
    photoURL: result.user.photoURL,
  };
}

export async function signInWithApple(): Promise<FirebaseUserInfo> {
  if (!auth) throw new Error("Firebase not initialized");
  const result = await signInWithPopup(auth, appleProvider);
  return {
    uid: result.user.uid,
    email: result.user.email,
    displayName: result.user.displayName,
    emailVerified: result.user.emailVerified,
    phoneNumber: result.user.phoneNumber,
    photoURL: result.user.photoURL,
  };
}

export async function handleFirebaseRedirect(): Promise<FirebaseUserInfo | null> {
  if (!auth) return null;
  try {
    const result = await getRedirectResult(auth);
    if (!result?.user) return null;
    return {
      uid: result.user.uid,
      email: result.user.email,
      displayName: result.user.displayName,
      emailVerified: result.user.emailVerified,
      phoneNumber: result.user.phoneNumber,
      photoURL: result.user.photoURL,
    };
  } catch {
    return null;
  }
}

export function onFirebaseAuthStateChange(
  callback: (user: FirebaseUserInfo | null) => void
): () => void {
  if (!auth) return () => {};
  return onAuthStateChanged(auth, (user) => {
    if (!user) { callback(null); return; }
    callback({
      uid: user.uid,
      email: user.email,
      displayName: user.displayName,
      emailVerified: user.emailVerified,
      phoneNumber: user.phoneNumber,
      photoURL: user.photoURL,
    });
  });
}

let confirmationResult: any = null;
let recaptchaVerifier: RecaptchaVerifier | null = null;

export function formatE164Phone(phone: string): string {
  const trimmed = phone.trim();
  if (trimmed.startsWith("+")) {
    return "+" + trimmed.slice(1).replace(/\D/g, "");
  }
  const digits = trimmed.replace(/\D/g, "");
  if (digits.length === 10) {
    return `+91${digits}`;
  }
  return `+${digits}`;
}

export async function sendPhoneOtp(phone: string, containerId: string): Promise<void> {
  if (!auth) throw new Error("Firebase not initialized");
  const formattedPhone = formatE164Phone(phone);

  if (recaptchaVerifier) {
    try {
      recaptchaVerifier.clear();
    } catch {
      // ignore clear error
    }
    recaptchaVerifier = null;
  }

  recaptchaVerifier = new RecaptchaVerifier(auth, containerId, {
    size: "invisible",
  });
  await recaptchaVerifier.render();

  try {
    confirmationResult = await signInWithPhoneNumber(auth, formattedPhone, recaptchaVerifier);
  } catch (error) {
    try {
      recaptchaVerifier.clear();
    } catch {
      // ignore clear error
    }
    recaptchaVerifier = null;
    throw error;
  }
}

export async function verifyPhoneOtp(code: string): Promise<string> {
  if (!confirmationResult) throw new Error("No pending phone verification. Please request an OTP first.");
  const result = await confirmationResult.confirm(code);
  const idToken = await result.user.getIdToken();
  return idToken;
}

export async function signOutFirebase(): Promise<void> {
  if (!auth) throw new Error("Firebase not initialized");
  await firebaseSignOut(auth);
}
