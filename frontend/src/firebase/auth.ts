import {
  GoogleAuthProvider,
  OAuthProvider,
  signInWithPopup,
  signInWithRedirect,
  getRedirectResult,
  signOut as firebaseSignOut,
  type UserCredential,
} from "firebase/auth";

import { getAuthInstance } from "./config";

export interface FirebaseSignInResult {
  firebaseUid: string;
  idToken: string;
  email: string | null;
  provider: string;
}

/**
 * Sign in with Google via popup. Falls back to redirect if popup is blocked.
 */
export async function signInWithGoogle(): Promise<FirebaseSignInResult> {
  const auth = getAuthInstance();
  if (!auth) throw new Error("Firebase is not configured");
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account consent" });

  try {
    const result = await signInWithPopup(auth, provider);
    return await mapFirebaseResult(result);
  } catch (error: any) {
    if (error.code === "auth/popup-blocked") {
      await signInWithRedirect(auth, provider);
      throw new Error("POPUP_BLOCKED_REDIRECT");
    }
    throw error;
  }
}

/**
 * Sign in with Apple via popup.
 */
export async function signInWithApple(): Promise<FirebaseSignInResult> {
  const auth = getAuthInstance();
  if (!auth) throw new Error("Firebase is not configured");
  const provider = new OAuthProvider("apple.com");
  provider.setCustomParameters({
    scope: "name email",
  });

  try {
    const result = await signInWithPopup(auth, provider);
    return await mapFirebaseResult(result);
  } catch (error: any) {
    if (error.code === "auth/popup-blocked") {
      await signInWithRedirect(auth, provider);
      throw new Error("POPUP_BLOCKED_REDIRECT");
    }
    throw error;
  }
}

/**
 * Handle a redirect-based sign-in result (called on page load after redirect).
 */
export async function handleRedirectResult(): Promise<FirebaseSignInResult | null> {
  const auth = getAuthInstance();
  if (!auth) return null;
  try {
    const result = await getRedirectResult(auth);
    if (!result) return null;
    return await mapFirebaseResult(result);
  } catch (error: any) {
    if (error.code === "auth/no-redirect-result") return null;
    throw error;
  }
}

/**
 * Sign out of Firebase.
 */
export async function signOutFirebase(): Promise<void> {
  const auth = getAuthInstance();
  if (!auth) return;
  await firebaseSignOut(auth);
}

async function mapFirebaseResult(result: UserCredential): Promise<FirebaseSignInResult> {
  const user = result.user;
  if (!user) {
    throw new Error("Firebase sign-in returned no user");
  }

  const idToken = await user.getIdToken();
  const provider = result.user.providerData?.[0]?.providerId ?? "unknown";

  return {
    firebaseUid: user.uid,
    idToken,
    email: user.email ?? null,
    provider,
  };
}

