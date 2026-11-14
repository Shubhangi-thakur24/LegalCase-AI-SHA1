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
import {
  initFirebase,
  handleFirebaseRedirect,
  onFirebaseAuthStateChange,
  signInWithApple,
  signInWithGoogle,
  isFirebaseConfigured,
  getFirebaseAuth,
} from "@/services/firebase";

export type ServiceNotice = "none" | "unreachable" | "storage" | "firebase_unconfigured";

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
  updateProfile: (payload: { full_name?: string; role?: string; platform_goal?: string }) => Promise<AuthUser>;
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

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const me = await authService.getSession();
        if (cancelled) return;
        setUser(me);
        setStatus("authenticated");
        setNotice("none");
      } catch (error) {
        if (cancelled) return;
        const err = error as ApiError;
        const isAuthFailure = err?.status === 401 || err?.status === 403;
        tokenStorage.clear();
        setStatus("unauthenticated");
        if (isAuthFailure) setNotice("none");
        else if (authProviderMode === "firebase" && !isFirebaseConfigured()) setNotice("firebase_unconfigured");
        else setNotice(authProviderMode === "local" ? "storage" : "unreachable");
      } finally {
        if (!cancelled) setInitialised(true);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    (async () => {
      try { await handleFirebaseRedirect(); } catch { /* best-effort */ }
    })();
  }, []);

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
    setUser(result.user);
    setStatus("authenticated");
    setNotice("none");
    return result.user;
  }, [run]);

  const signUp = useCallback(async (payload: RegisterPayload) => {
    const result = await run(() => authService.signUp(payload));
    if (!result.user?.id) {
      tokenStorage.clear();
      throw new ApiError("The account was created, but a session was not returned. Please sign in.", { status: 401, code: "invalid_credentials" });
    }
    setUser(result.user);
    setStatus("authenticated");
    setNotice("none");
    return result;
  }, [run]);

  const signInWithProvider = useCallback(async (provider: "google" | "apple", options?: { mode?: "login" | "register" }): Promise<AuthUser> => {
    if (!isFirebaseConfigured()) {
      throw new ApiError("Firebase Authentication is not configured.", { status: 503, code: "service_unavailable" });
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
    setUser(authUser);
    setStatus("authenticated");
    setNotice("none");
    return authUser;
  }, []);

  const signOut = useCallback(async (options?: { expired?: boolean }) => {
    await run(() => authService.signOut());
    setUser(null);
    setStatus(options?.expired ? "expired" : "unauthenticated");
  }, [run]);

  const refreshSession = useCallback(async () => {
    const me = await authService.refreshSession();
    setUser(me);
    setStatus("authenticated");
  }, []);

  const verifyEmail = useCallback((payload: { token?: string; code?: string; email?: string }) => run(() => authService.verifyEmail(payload)), [run]);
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

  const updateProfile = useCallback(async (payload: { full_name?: string; role?: string; platform_goal?: string }) => {
    const data = await apiRequest<Record<string, unknown>>(endpoints.me, {
      method: "PATCH",
      body: payload,
    });
    const updatedUser = toAuthUser(data);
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
