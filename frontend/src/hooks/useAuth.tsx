import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiError, SESSION_EXPIRED_EVENT, apiRequest, endpoints } from "@/services/apiClient";
import {
  authProviderMode,
  authService,
  type AuthProviderMode,
  type LoginPayload,
  type ProfileUpdatePayload,
  type RegisterPayload,
  type ResendResult,
  type ResetRequestResult,
  type ResetResult,
  type SignUpResult,
  type VerifyResult,
} from "@/services/authService";
import { toAuthUser } from "@/services/auth/httpProvider";
import { tokenStorage } from "@/services/tokenStorage";
import type { AuthErrorPayload, AuthStatus, AuthUser } from "@/types/auth";
import { isTransientSessionFailure } from "@/utils/entryExperience";
import {
  initFirebase,
  handleFirebaseRedirect,
  onFirebaseAuthStateChange,
  signInWithApple,
  signInWithGoogle,
  signOutFirebase,
  isFirebaseConfigured,
  getFirebaseAuth,
  setRuntimeFirebaseConfig,
  type FirebaseConfig,
} from "@/services/firebase";

export type ServiceNotice = "none" | "unreachable" | "storage" | "firebase_unconfigured";
const SESSION_RESTORE_TIMEOUT_MS = 2_000;

interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  notice: ServiceNotice;
  busy: boolean;
  initialised: boolean;
  providerMode: AuthProviderMode;
  signIn: (payload: LoginPayload) => Promise<AuthUser>;
  signUp: (payload: RegisterPayload) => Promise<SignUpResult>;
  signOut: (options?: { expired?: boolean }) => Promise<void>;
  refreshSession: () => Promise<void>;
  verifyEmail: (payload: { token?: string; code?: string; email?: string }) => Promise<VerifyResult>;
  resendVerification: (email: string) => Promise<ResendResult>;
  requestPasswordReset: (email: string) => Promise<ResetRequestResult>;
  resetPassword: (payload: { token: string; password: string }) => Promise<ResetResult>;
  wipeLocalData: () => Promise<void>;
  dismissNotice: () => void;
  toAuthError: (error: unknown, fallback?: string) => AuthErrorPayload;
  signInWithProvider: (provider: "google" | "apple", options?: { mode?: "login" | "register" }) => Promise<AuthUser>;
  updateProfile: (payload: ProfileUpdatePayload) => Promise<AuthUser>;
  firebaseAvailable: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function toAuthError(error: unknown, fallback = "Something went wrong. Please try again."): AuthErrorPayload {
  if (error instanceof ApiError) {
    const code =
      error.status === 401
        ? "invalid_credentials"
        : error.status === 404
          ? "account_not_found"
        : error.status === 409
          ? "email_already_registered"
        : error.code === "unexpected_response" || error.code === "network_error"
          ? "service_unavailable"
          : (error.code as AuthErrorPayload["code"]);
    const email = typeof error.data?.email === "string" ? (error.data.email as string) : undefined;
    return { code, message: error.message || fallback, fieldErrors: error.fieldErrors, status: error.status, email };
  }
  if (error && typeof error === "object" && "code" in error && "message" in error) {
    const raw = error as { code: unknown; message: unknown };
    const codeStr = String(raw.code ?? "");
    const firebaseMessages: Record<string, string> = {
      "auth/popup-closed-by-user": "Sign-in was cancelled before completing. Please try again.",
      "auth/cancelled-popup-request": "Another sign-in popup is already open.",
      "auth/popup-blocked": "Sign-in popup was blocked by your browser. Please allow popups for this site.",
      "auth/unauthorized-domain": "This domain is not authorized for Google Sign-In in Firebase.",
      "auth/network-request-failed": "Network error contacting Google Sign-In. Please check your connection.",
    };
    if (codeStr.startsWith("auth/")) {
      return {
        code: "unknown",
        message: firebaseMessages[codeStr] ?? fallback,
        fieldErrors: {},
        status: 0,
      };
    }
    return error as AuthErrorPayload;
  }
  return { code: "unknown", message: fallback, fieldErrors: {}, status: 0 };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("restoring");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [notice, setNotice] = useState<ServiceNotice>("none");
  const [busy, setBusy] = useState(false);
  const [initialised, setInitialised] = useState(false);
  const [firebaseAvailable, setFirebaseAvailable] = useState(() => isFirebaseConfigured());
  const mounted = useRef(true);
  const expiredWhileRestoring = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    let timeout: number | undefined;
    (async () => {
      try {
        const me = await Promise.race([
          authService.getSession(controller.signal),
          new Promise<never>((_, reject) => {
            timeout = window.setTimeout(() => {
              const error = Object.assign(new Error("Session check timed out."), { name: "TimeoutError" });
              controller.abort(error);
              reject(error);
            }, SESSION_RESTORE_TIMEOUT_MS);
          }),
        ]);
        if (cancelled) return;
        setUser(me);
        setStatus("authenticated");
        setNotice("none");
      } catch (error) {
        if (cancelled) return;
        const err = error as ApiError;
        const isAuthFailure = err?.status === 401 || err?.status === 403;
        
        // If it's a network glitch or server unavailable (500/503), do not abruptly clear credentials
        if (isTransientSessionFailure(err)) {
          setNotice("unreachable");
          // Keep whatever session state or mark unauthenticated without wiping storage immediately
          setStatus("unauthenticated");
        } else {
          tokenStorage.clear();
          setStatus(expiredWhileRestoring.current ? "expired" : "unauthenticated");
          if (isAuthFailure) setNotice("none");
          else setNotice(authProviderMode === "local" ? "storage" : "unreachable");
        }
      } finally {
        window.clearTimeout(timeout);
        if (!cancelled) setInitialised(true);
      }
    })();
    return () => { cancelled = true; window.clearTimeout(timeout); controller.abort(); };
  }, []);

  useEffect(() => {
    (async () => {
      try { await handleFirebaseRedirect(); } catch { /* best-effort */ }
    })();
  }, []);

  const refreshRuntimeFirebaseConfig = useCallback(async (maxAttempts = 3): Promise<"ready" | "unconfigured" | "unreachable"> => {
    if (isFirebaseConfigured()) {
      initFirebase();
      if (mounted.current) setFirebaseAvailable(true);
      return "ready";
    }
    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      try {
        const res = await apiRequest<{ configured?: boolean; config?: FirebaseConfig | null }>(
          endpoints.firebaseConfig,
          { auth: false },
        );
        if (!res?.configured || !res.config) return "unconfigured";
        setRuntimeFirebaseConfig(res.config);
        initFirebase();
        const configured = isFirebaseConfigured();
        if (mounted.current) setFirebaseAvailable(configured);
        return configured ? "ready" : "unconfigured";
      } catch (err) {
        const status = err instanceof ApiError ? err.status : 0;
        const transient = status === 0 || status === 502 || status === 503 || status === 504;
        if (!transient || attempt === maxAttempts - 1) return "unreachable";
        await new Promise((resolve) => setTimeout(resolve, attempt === 0 ? 1500 : 3000));
      }
    }
    return "unreachable";
  }, []);

  useEffect(() => {
    if (isFirebaseConfigured()) return;
    let cancelled = false;
    (async () => {
      const outcome = await refreshRuntimeFirebaseConfig(3);
      if (!cancelled && outcome === "ready" && mounted.current) {
        setFirebaseAvailable(true);
      }
    })();
    return () => { cancelled = true; };
  }, [refreshRuntimeFirebaseConfig]);

  useEffect(() => {
    const configured = isFirebaseConfigured();
    setFirebaseAvailable(configured);
    if (!configured) return;
    const auth = initFirebase();
    if (!auth) return;
    const unsub = onFirebaseAuthStateChange((firebaseUser) => {
      if (!mounted.current) return;
      // Backend JWT session in tokenStorage is the source of truth
      if (!firebaseUser && !tokenStorage.get() && status === "authenticated") {
        setUser(null);
        setStatus("unauthenticated");
      }
    });
    return () => unsub();
  }, [status]);

  useEffect(() => {
    const onExpired = () => {
      if (!mounted.current) return;
      expiredWhileRestoring.current = true;
      tokenStorage.clear();
      setUser(null);
      setStatus("expired");
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, []);

  const run = useCallback(async <T,>(fn: () => Promise<T>): Promise<T> => {
    setBusy(true);
    try { return await fn(); } finally { if (mounted.current) setBusy(false); }
  }, []);

  const signIn = useCallback(async (payload: LoginPayload) => {
    const result = await run(() => authService.signIn(payload));
    if (!result.user?.id) {
      tokenStorage.clear();
      throw { code: "invalid_credentials", message: "Those details did not match an active account.", fieldErrors: {}, status: 401 } as AuthErrorPayload;
    }
    expiredWhileRestoring.current = false;
    setUser(result.user);
    setStatus("authenticated");
    setNotice("none");
    return result.user;
  }, [run]);

  const signUp = useCallback(async (payload: RegisterPayload) => {
    const result = await run(() => authService.signUp(payload));
    if (result.requiresVerification) return result;
    if (!result.user?.id) {
      tokenStorage.clear();
      throw new ApiError("The account was created, but a session was not returned. Please sign in.", { status: 401, code: "invalid_credentials" });
    }
    expiredWhileRestoring.current = false;
    setUser(result.user);
    setStatus("authenticated");
    setNotice("none");
    return result;
  }, [run]);

  const signInWithProvider = useCallback(async (provider: "google" | "apple", options?: { mode?: "login" | "register" }): Promise<AuthUser> => {
    let configState: "ready" | "unconfigured" | "unreachable" = isFirebaseConfigured() ? "ready" : "unconfigured";
    if (configState !== "ready") {
      configState = await refreshRuntimeFirebaseConfig(2);
    }
    if (!isFirebaseConfigured()) {
      if (configState === "unreachable") {
        throw new ApiError(
          "The backend server is waking up or temporarily unreachable. Please wait a few seconds and try Google Sign-In again.",
          { status: 503, code: "network_error" },
        );
      }
      throw new ApiError(
        "Google sign-in is not set up for this site yet. You can continue with email instead.",
        { status: 503, code: "service_unavailable" },
      );
    }
    let auth = getFirebaseAuth();
    if (!auth) auth = initFirebase();
    if (!auth) throw new ApiError("Firebase not initialised.", { status: 503, code: "service_unavailable" });
    const result = provider === "google" ? await signInWithGoogle() : await signInWithApple();
    const firebaseUser = auth.currentUser;
    if (!firebaseUser) {
      throw new ApiError("Firebase user not available after sign-in.", { status: 503, code: "service_unavailable" });
    }
    const idToken = await firebaseUser.getIdToken();
    const data = await apiRequest<Record<string, unknown>>(endpoints.firebaseLogin, {
      method: "POST",
      body: { id_token: idToken, firebase_id_token: idToken, mode: options?.mode },
      auth: false,
    });
    const accessToken = (data.access_token as string | undefined) ?? (data.accessToken as string | undefined);
    if (accessToken) tokenStorage.set(accessToken);
    const rawUser = (data.user as Record<string, unknown> | undefined) ?? {};
    const authUser = toAuthUser({
      ...rawUser,
      id: rawUser.id ?? result.uid,
      email: rawUser.email ?? result.email ?? "",
      full_name: rawUser.full_name ?? rawUser.fullName ?? result.displayName ?? result.email ?? "User",
      phone: rawUser.phone ?? result.phoneNumber,
      avatar_url: rawUser.avatar_url ?? result.photoURL,
      is_verified: rawUser.is_verified ?? rawUser.email_verified ?? result.emailVerified,
    });
    authUser.isNewUser = Boolean(rawUser.is_new_user ?? rawUser.isNewUser);
    expiredWhileRestoring.current = false;
    setUser(authUser);
    setStatus("authenticated");
    setNotice("none");
    return authUser;
  }, [refreshRuntimeFirebaseConfig]);

  const signOut = useCallback(async (options?: { expired?: boolean }) => {
    await run(() => authService.signOut());
    await signOutFirebase().catch(() => {});
    setUser(null);
    setStatus(options?.expired ? "expired" : "unauthenticated");
  }, [run]);

  const refreshSession = useCallback(async () => {
    const me = await authService.refreshSession();
    expiredWhileRestoring.current = false;
    setUser(me);
    setStatus("authenticated");
  }, []);

  const verifyEmail = useCallback(async (payload: { token?: string; code?: string; email?: string }) => {
    const result = await run(() => authService.verifyEmail(payload));
    if (result.verified && user) setUser({ ...user, emailVerified: true });
    return result;
  }, [run, user]);
  const resendVerification = useCallback((email: string) => run(() => authService.resendVerification(email)), [run]);
  const requestPasswordReset = useCallback((email: string) => run(() => authService.requestPasswordReset(email)), [run]);

  const resetPassword = useCallback(async (payload: { token: string; password: string }) => {
    const result = await run(() => authService.resetPassword(payload));
    if (result.reset && result.user) {
      setUser(result.user);
      setStatus("authenticated");
      setNotice("none");
    } else if (result.reset) {
      setUser(null);
      setStatus("unauthenticated");
    }
    return result;
  }, [run]);

  const wipeLocalData = useCallback(async () => {
    await run(async () => { await authService.wipeLocalData?.(); });
    setUser(null);
    setStatus("unauthenticated");
  }, [run]);

  const updateProfile = useCallback(async (payload: ProfileUpdatePayload) => {
    const updatedUser = await authService.updateProfile(payload);
    setUser(updatedUser);
    return updatedUser;
  }, []);

  const value = useMemo<AuthContextValue>(() => ({
    status, user, notice, busy, initialised, providerMode: authProviderMode,
    signIn, signUp, signOut, refreshSession, verifyEmail, resendVerification,
    requestPasswordReset, resetPassword, wipeLocalData,
    dismissNotice: () => setNotice("none"), toAuthError,
    signInWithProvider, updateProfile, firebaseAvailable,
  }), [status, user, notice, busy, initialised, signIn, signUp, signOut, refreshSession, verifyEmail, resendVerification, requestPasswordReset, resetPassword, wipeLocalData, signInWithProvider, updateProfile, firebaseAvailable]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>.");
  return context;
}
