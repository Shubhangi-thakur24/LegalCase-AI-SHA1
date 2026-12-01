import { initializeApp, type FirebaseApp } from "firebase/app";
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
  storageBucket: string;
  messagingSenderId: string;
  appId: string;
  measurementId?: string;
}

let app: FirebaseApp | null = null;
let auth: Auth | null = null;
let initialized = false;

export function getFirebaseConfig(): FirebaseConfig | null {
  const raw = import.meta.env.VITE_FIREBASE_CONFIG;
  if (!raw) return null;
  try {
    const config = JSON.parse(raw) as FirebaseConfig;
    const required: (keyof FirebaseConfig)[] = [
      "apiKey", "authDomain", "projectId", "storageBucket", "messagingSenderId", "appId",
    ];
    for (const key of required) {
      if (!config[key]) return null;
    }
    return config;
  } catch {
    return null;
  }
}

export function isFirebaseConfigured(): boolean {
  return !!getFirebaseConfig();
}

export function initFirebase(): Auth | null {
  if (initialized && auth) return auth;
  const config = getFirebaseConfig();
  if (!config) { initialized = true; return null; }
  app = initializeApp(config);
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
