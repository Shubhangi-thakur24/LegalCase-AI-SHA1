import { initializeApp, type FirebaseApp } from "firebase/app";
import { getAuth, type Auth } from "firebase/auth";

/**
 * Firebase client configuration for Google and Apple sign-in.
 * Values come from VITE_FIREBASE_* environment variables.
 * Only client-safe config goes here -- never Admin SDK credentials or private keys.
 */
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

/**
 * Initialize Firebase once. Safe to call multiple times -- returns the same instance.
 */
export function initFirebase(config: FirebaseConfig): { app: FirebaseApp; auth: Auth } {
  if (!app) {
    app = initializeApp(config);
  }
  if (!auth) {
    auth = getAuth(app);
  }
  return { app, auth };
}

/**
 * Lazily initialize Firebase from environment variables.
 * Returns null when Firebase is not configured.
 */
export function getFirebase(): { app: FirebaseApp; auth: Auth } | null {
  if (app && auth) return { app, auth };

  const apiKey = import.meta.env.VITE_FIREBASE_API_KEY;
  const projectId = import.meta.env.VITE_FIREBASE_PROJECT_ID;
  const appId = import.meta.env.VITE_FIREBASE_APP_ID;

  if (!apiKey || !projectId || !appId) return null;

  const config: FirebaseConfig = {
    apiKey,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN ?? "",
    projectId,
    storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET ?? "",
    messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID ?? "",
    appId,
    measurementId: import.meta.env.VITE_FIREBASE_MEASUREMENT_ID ?? undefined,
  };

  return initFirebase(config);
}

/**
 * Return the Firebase Auth instance, initializing from env if needed.
 * Returns null when Firebase is not configured.
 */
export function getAuthInstance(): Auth | null {
  const firebase = getFirebase();
  return firebase ? firebase.auth : null;
}

