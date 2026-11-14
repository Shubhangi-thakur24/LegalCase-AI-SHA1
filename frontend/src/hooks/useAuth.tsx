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
import { ApiError, SESSION_EXPIRED_EVENT } from "@/services/apiClient";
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
import { tokenStorage } from "@/services/tokenStorage";
import type { AuthErrorPayload, AuthStatus, AuthUser } from "@/types/auth";

/** Page-level notices about the authentication backend itself. */
export type ServiceNotice = "none" | "unreachable" | "storage";

interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  notice: ServiceNotice;
  busy: boolean;
  /** True once the backend has been contacted at least once. */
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
  /** Removes every account kept on this device (local secure mode only). */
  wipeLocalData: () => Promise<void>;
  dismissNotice: () => void;
  toAuthError: (error: unknown, fallback?: string) => AuthErrorPayload;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function toAuthError(error: unknown, fallback = "Something went wrong. Please try again."): AuthErrorPayload {
  if (error instanceof ApiError) {
    const code =
      error.status === 401
        ? "invalid_credentials"
        : error.code === "unexpected_response" || error.code === "network_error"
          ? "service_unavailable"
          : (error.code as AuthErrorPayload["code"]);
    return { code, message: error.message || fallback, fieldErrors: error.fieldErrors, status: error.status };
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
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  /* Restore the session on first load: refresh cookie (HTTP) or device session (local). */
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
        else setNotice(authProviderMode === "local" ? "storage" : "unreachable");
      } finally {
        if (!cancelled) setInitialised(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  /* React to a session ending anywhere in the app (failed refresh, timer, other tab). */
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
    try {
      return await fn();
    } finally {
      if (mounted.current) setBusy(false);
    }
  }, []);

  const signIn = useCallback(
    async (payload: LoginPayload) => {
      const result = await run(() => authService.signIn(payload));
      if (!result.user?.id) {
        tokenStorage.clear();
        const failure: AuthErrorPayload = {
          code: "invalid_credentials",
          message: "Those details did not match an active account.",
          fieldErrors: {},
          status: 401,
        };
        throw failure;
      }
      setUser(result.user);
      setStatus("authenticated");
      setNotice("none");
      return result.user;
    },
    [run]
  );

  const signUp = useCallback(
    async (payload: RegisterPayload) => {
      const result = await run(() => authService.signUp(payload));
      if (!result.user?.id) {
        tokenStorage.clear();
        throw new ApiError("The account was created, but a session was not returned. Please sign in.", {
          status: 401,
          code: "invalid_credentials",
        });
      }
      setUser(result.user);
      setStatus("authenticated");
      setNotice("none");
      return result;
    },
    [run]
  );

  const signOut = useCallback(
    async (options?: { expired?: boolean }) => {
      await run(() => authService.signOut());
      setUser(null);
      setStatus(options?.expired ? "expired" : "unauthenticated");
    },
    [run]
  );

  const refreshSession = useCallback(async () => {
    const me = await authService.refreshSession();
    setUser(me);
    setStatus("authenticated");
  }, []);

  const verifyEmail = useCallback(
    (payload: { token?: string; code?: string; email?: string }) => run(() => authService.verifyEmail(payload)),
    [run]
  );

  const resendVerification = useCallback((email: string) => run(() => authService.resendVerification(email)), [run]);

  const requestPasswordReset = useCallback(
    (email: string) => run(() => authService.requestPasswordReset(email)),
    [run]
  );

  const resetPassword = useCallback(
    async (payload: { token: string; password: string }) => {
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
    },
    [run]
  );

  const wipeLocalData = useCallback(async () => {
    await run(async () => {
      await authService.wipeLocalData?.();
    });
    setUser(null);
    setStatus("unauthenticated");
  }, [run]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      notice,
      busy,
      initialised,
      providerMode: authProviderMode,
      signIn,
      signUp,
      signOut,
      refreshSession,
      verifyEmail,
      resendVerification,
      requestPasswordReset,
      resetPassword,
      wipeLocalData,
      dismissNotice: () => setNotice("none"),
      toAuthError,
    }),
    [
      status,
      user,
      notice,
      busy,
      initialised,
      signIn,
      signUp,
      signOut,
      refreshSession,
      verifyEmail,
      resendVerification,
      requestPasswordReset,
      resetPassword,
      wipeLocalData,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>.");
  return context;
}
