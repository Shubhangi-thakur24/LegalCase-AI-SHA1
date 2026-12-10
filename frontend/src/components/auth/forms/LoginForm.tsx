import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { motion } from "framer-motion";
import {
  UserRound,
  Mail,
  Lock,
  ChevronRight,
  Loader2,
  Eye,
  EyeOff,
} from "lucide-react";

import { useAuth } from "@/hooks/useAuth";
import { authDestination } from "@/utils/authDestination";
import { loginSchema, type LoginValues } from "@/validation/authSchemas";
import { EASE } from "@/components/ui/Motion";
import { AuthAlert } from "../AuthAlert";

const AUTH_ROUTES = [
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
];

const FIELD_VARIANTS = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0 },
};

interface Feedback {
  title: string;
  detail: string;
  action?: {
    label: string;
    to: string;
  };
}

interface LoginFormProps {
  intended?: string | null;
}

interface LoginRouteState {
  from?: string;
  email?: string;
}

function GoogleMark() {
  return (
    <svg
      viewBox="0 0 48 48"
      className="h-5 w-5 shrink-0"
      role="img"
      aria-label="Google"
    >
      <path
        fill="#EA4335"
        d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 3.1 13.22l7.98 6.19C12.97 13.72 18.1 9.5 24 9.5Z"
        transform="translate(0 4)"
      />
      <path
        fill="#4285F4"
        d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.76 7.18l7.73 6C44.42 38.05 46.98 31.9 46.98 24.55Z"
      />
      <path
        fill="#FBBC05"
        d="M10.08 28.59A14.4 14.4 0 0 1 9.3 24c0-1.59.27-3.13.76-4.59l-7.98-6.19A23.9 23.9 0 0 0 0 24c0 3.88.93 7.55 2.58 10.78l7.5-6.19Z"
      />
      <path
        fill="#34A853"
        d="M24 48c6.48 0 11.93-2.13 15.9-5.8l-7.73-6c-2.14 1.45-4.88 2.3-8.17 2.3-5.9 0-11.03-3.98-12.84-9.34l-7.98 6.19C6.59 43.02 14.62 48 24 48Z"
      />
    </svg>
  );
}

export function LoginForm({ intended }: LoginFormProps) {
  const {
    signIn,
    signInWithProvider,
    notice,
    dismissNotice,
    toAuthError,
  } = useAuth();

  const location = useLocation();
  const navigate = useNavigate();
  const routeState = (location.state as LoginRouteState | null) ?? null;

  const requestedDestination = routeState?.from ?? null;
  const safeDestination =
    requestedDestination &&
    !AUTH_ROUTES.some((route) => requestedDestination.startsWith(route))
      ? requestedDestination
      : "/dashboard";

  const destination = intended ?? safeDestination;

  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [socialLoading, setSocialLoading] = useState(false);
  const [socialError, setSocialError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [showRegisterPopup, setShowRegisterPopup] = useState(false);
  const [notFoundEmail, setNotFoundEmail] = useState("");

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    mode: "onTouched",
    defaultValues: {
      email: routeState?.email ?? "",
      password: "",
      remember: true,
    },
  });

  const onSubmit = async (values: LoginValues) => {
    setFeedback(null);
    setSocialError(null);
    dismissNotice();

    try {
      const signedInUser = await signIn(values);
      navigate(authDestination(signedInUser, destination), { replace: true });
    } catch (error) {
      const payload = toAuthError(
        error,
        "We could not sign you in. Please try again.",
      );

      switch (payload.code) {
        case "account_not_found":
          setNotFoundEmail(values.email);
          setShowRegisterPopup(true);
          setFeedback({
            title: "Account not found",
            detail: `No account was found with the email "${values.email}". Please register to create an account.`,
            action: {
              label: "Register an account",
              to: `/register?email=${encodeURIComponent(values.email)}`,
            },
          });
          break;
        case "email_not_verified":
          setFeedback({
            title: "Verify your email",
            detail: "Check your inbox or request a new verification code to activate your account.",
            action: { label: "Verify email", to: `/verify-account?email=${encodeURIComponent(values.email)}` },
          });
          break;

        case "account_locked":
          setFeedback({
            title: "Account temporarily locked",
            detail: payload.message,
            action: {
              label: "Reset your password",
              to: "/forgot-password",
            },
          });
          break;

        case "rate_limited":
          setFeedback({
            title: "Too many attempts",
            detail: payload.message,
          });
          break;

        case "service_unavailable":
        case "network_error":
          setFeedback({
            title: "Authentication service unavailable",
            detail: payload.message,
          });
          break;

        case "invalid_credentials":
          setFeedback({
            title: "Sign-in failed",
            detail:
              "We could not verify those details. Check your email and password, or create an account.",
            action: {
              label: "Create an account",
              to: "/register",
            },
          });
          break;

        default:
          setFeedback({
            title: "Sign-in failed",
            detail: payload.message,
          });

          if (payload.fieldErrors?.email) {
            setError("email", {
              type: "server",
              message: payload.fieldErrors.email,
            });
          }

          if (payload.fieldErrors?.password) {
            setError("password", {
              type: "server",
              message: payload.fieldErrors.password,
            });
          }
      }
    }
  };

  const handleGoogleSignIn = async () => {
    setFeedback(null);
    setSocialError(null);
    setSocialLoading(true);
    try {
      await signInWithProvider("google", { mode: "login" });
      navigate("/auth/continue", { replace: true, state: { from: destination } });
    } catch (error) {
      const payload = toAuthError(
        error,
        "Google sign-in could not be completed. Please try again.",
      );
      if (payload.code === "account_not_found" || (error as any)?.status === 404) {
        const email = payload.email || (error as any)?.data?.email || "";
        setNotFoundEmail(email);
        setShowRegisterPopup(true);
        setSocialError(payload.message || "No account found. Please register first.");
      } else {
        setSocialError(payload.message);
      }
    } finally {
      setSocialLoading(false);
    }
  };

  const emailField = register("email");
  const passwordField = register("password");
  const isBusy = isSubmitting || socialLoading;

  return (
    <div className="w-full">
      <AuthAlert tone="warning" show={notice === "unreachable"} title="We could not restore your saved session." action={<button type="button" onClick={() => window.location.reload()} className="font-semibold underline">Try again</button>}>
        We kept the saved session while the service was unreachable. Retry, or sign in again.
      </AuthAlert>
      <AuthAlert
        tone="error"
        show={Boolean(feedback)}
        title={feedback?.title}
      >
        {feedback?.detail}
        {feedback?.action && (
          <span className="mt-2 block">
            <Link
              to={feedback.action.to}
              className="font-semibold underline underline-offset-4"
            >
              {feedback.action.label}
            </Link>
          </span>
        )}
      </AuthAlert>

      <section
        aria-labelledby="login-heading"
        className="kd-login-card mx-auto w-full max-w-lg rounded-[6px] border border-line bg-paper p-5 shadow-paper sm:p-8"
      >
        <header className="mb-6">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
              Welcome back
            </p>
          </div>

          <h2
            id="login-heading"
            className="mt-2 font-serif text-2xl font-semibold leading-tight text-ink sm:text-3xl"
          >
            Login to your account
          </h2>

          <p className="mt-2 text-sm leading-6 text-muted">
            Continue your legal research journey.
          </p>

          <p className="mt-4 text-sm text-muted">
            Don&apos;t have an account?{" "}
            <Link
              to="/register"
              className="font-semibold text-courtroom underline-offset-4 hover:underline hover:text-courtroom-deep"
            >
              Sign up
            </Link>
          </p>
        </header>

        <div className="mb-5">
          <button
            type="button"
            onClick={handleGoogleSignIn}
            disabled={isBusy}
            aria-busy={socialLoading || undefined}
            className="flex min-h-11 w-full items-center justify-center gap-3 rounded-[4px] border border-line bg-paper px-4 py-2.5 text-sm font-medium text-ink transition hover:border-brass/60 hover:bg-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {socialLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <GoogleMark />
            )}
            <span>Continue with Google</span>
          </button>

          <p className="mt-1.5 text-center text-[11px] text-muted">
            Verified Google accounts are automatically provisioned.
          </p>

          {socialError && (
            <div className="mt-3">
              <AuthAlert
                tone="error"
                show
                title="Google sign-in failed"
                id="social-error"
              >
                {socialError}
                <button
                  type="button"
                  onClick={() => setSocialError(null)}
                  className="mt-2 block text-sm font-semibold underline underline-offset-4"
                >
                  Dismiss
                </button>
              </AuthAlert>
            </div>
          )}

          <div className="my-5 flex items-center gap-3 text-[11px] font-medium uppercase tracking-[0.15em] text-muted">
            <span className="h-px flex-1 bg-line-soft" aria-hidden="true" />
            <span>or continue with email</span>
            <span className="h-px flex-1 bg-line-soft" aria-hidden="true" />
          </div>
        </div>

        <form
          onSubmit={handleSubmit(onSubmit)}
          noValidate
          className="space-y-4"
        >
          <motion.div
            variants={{
              hidden: {},
              show: { transition: { staggerChildren: 0.06 } },
            }}
            initial="hidden"
            animate="show"
            className="space-y-4"
          >
            <motion.div
              variants={FIELD_VARIANTS}
              transition={{ duration: 0.35, ease: EASE }}
            >
              <label
                htmlFor="login-email"
                className="mb-1.5 block text-sm font-medium text-ink"
              >
                Email address
              </label>

              <div className="relative">
                <Mail
                  className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
                  aria-hidden="true"
                />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  inputMode="email"
                  placeholder="you@example.com"
                  autoFocus={!routeState?.email && typeof window !== "undefined" && window.innerWidth >= 768}
                  aria-invalid={Boolean(errors.email)}
                  aria-describedby={
                    errors.email ? "login-email-error" : undefined
                  }
                  className="min-h-11 w-full rounded-[4px] border border-line bg-paper py-2.5 pl-10 pr-3 text-sm text-ink outline-none transition placeholder:text-muted/60 focus:border-courtroom focus:ring-2 focus:ring-brass/25 aria-[invalid=true]:border-danger"
                  {...emailField}
                />
              </div>

              {errors.email && (
                <p
                  id="login-email-error"
                  className="mt-1 text-xs text-danger"
                >
                  {errors.email.message}
                </p>
              )}
            </motion.div>

            <motion.div
              variants={FIELD_VARIANTS}
              transition={{ duration: 0.35, ease: EASE }}
            >
              <label
                htmlFor="login-password"
                className="mb-1.5 block text-sm font-medium text-ink"
              >
                Password
              </label>

              <div className="relative">
                <Lock
                  className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
                  aria-hidden="true"
                />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  autoFocus={Boolean(routeState?.email) && typeof window !== "undefined" && window.innerWidth >= 768}
                  aria-invalid={Boolean(errors.password)}
                  aria-describedby={
                    errors.password ? "login-password-error" : undefined
                  }
                  className="min-h-11 w-full rounded-[4px] border border-line bg-paper py-2.5 pl-10 pr-11 text-sm text-ink outline-none transition placeholder:text-muted/60 focus:border-courtroom focus:ring-2 focus:ring-brass/25 aria-[invalid=true]:border-danger"
                  {...passwordField}
                />

                <button
                  type="button"
                  onClick={() => setShowPassword((visible) => !visible)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  aria-pressed={showPassword}
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              </div>

              {errors.password && (
                <p
                  id="login-password-error"
                  className="mt-1 text-xs text-danger"
                >
                  {errors.password.message}
                </p>
              )}
            </motion.div>

            <motion.div
              variants={FIELD_VARIANTS}
              transition={{ duration: 0.35, ease: EASE }}
              className="flex flex-wrap items-center justify-between gap-3"
            >
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  {...register("remember")}
                  className="h-4 w-4 rounded border-line accent-courtroom focus:ring-brass/30"
                />
                Remember me
              </label>

              <Link
                to="/forgot-password"
                className="text-sm font-medium text-courtroom underline-offset-4 hover:underline hover:text-courtroom-deep"
              >
                Forgot password?
              </Link>
            </motion.div>

            <motion.div
              variants={FIELD_VARIANTS}
              transition={{ duration: 0.35, ease: EASE }}
            >
              <button
                type="submit"
                disabled={isBusy}
                aria-busy={isSubmitting || undefined}
                className="flex min-h-11 w-full items-center justify-center gap-2 rounded-[4px] bg-courtroom px-4 py-2.5 text-sm font-medium text-white transition hover:bg-courtroom-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isSubmitting ? (
                  <>
                    <Loader2
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                    Signing in…
                  </>
                ) : (
                  <>
                    Login
                    <ChevronRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </button>

              <p className="sr-only" aria-live="polite">
                {isSubmitting ? "Signing you in" : ""}
              </p>
            </motion.div>
          </motion.div>
        </form>
      </section>
      {/* Account Not Found Registration Prompt Modal */}
      {showRegisterPopup && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="not-found-modal-title"
          className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
        >
          <div className="lc-dialog w-full max-w-md rounded-[6px] border border-line bg-paper p-6 shadow-paper-lg">
            <div className="flex h-11 w-11 items-center justify-center rounded-full bg-copper-soft text-courtroom mb-4">
              <UserRound className="h-5 w-5" />
            </div>
            <h3 id="not-found-modal-title" className="font-serif text-xl font-bold text-ink">
              No Account Found
            </h3>
            <p className="mt-2 text-sm text-muted">
              {notFoundEmail
                ? `We could not find an account registered with "${notFoundEmail}".`
                : "No account was found with these details."}{" "}
              Would you like to register and create a new account now?
            </p>
            <div className="mt-6 flex flex-col-reverse sm:flex-row items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowRegisterPopup(false)}
                className="w-full sm:w-auto rounded-[4px] border border-line bg-paper px-4 py-2.5 text-sm font-medium text-ink hover:bg-ivory transition"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowRegisterPopup(false);
                  navigate(`/register?email=${encodeURIComponent(notFoundEmail)}`, {
                    state: { email: notFoundEmail },
                  });
                }}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-[4px] bg-courtroom px-4 py-2.5 text-sm font-medium text-white shadow-xs hover:bg-courtroom-deep transition"
              >
                Register Now
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
