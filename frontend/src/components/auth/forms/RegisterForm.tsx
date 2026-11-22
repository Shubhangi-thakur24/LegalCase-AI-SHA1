import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { UserRound, Mail, Lock, ChevronRight, Loader2, Eye, EyeOff, Check, Circle } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { registerSchema, type RegisterValues } from "@/validation/authSchemas";
import { AuthAlert } from "../AuthAlert";

type RoleOption = { value: string; label: string };

const ROLES: RoleOption[] = [
  { value: "lawyer", label: "Lawyer" },
  { value: "student", label: "Student" },
  { value: "advocate", label: "Advocate" },
];

interface RegisterFormProps {
  onLogin: () => void;
}

type PasswordStrength = {
  score: number;
  label: string;
  colorClass: string;
  checks: { label: string; passed: boolean }[];
};

function getPasswordStrength(password: string): PasswordStrength {
  const checks = [
    { label: "At least 8 characters", passed: password.length >= 8 },
    { label: "An uppercase letter", passed: /[A-Z]/.test(password) },
    { label: "A lowercase letter", passed: /[a-z]/.test(password) },
    { label: "A number", passed: /\d/.test(password) },
    { label: "A special character", passed: /[^A-Za-z0-9]/.test(password) },
  ];
  const score = checks.filter((check) => check.passed).length;
  const label =
    password.length === 0 ? "" :
    score <= 2 ? "Weak" :
    score <= 3 ? "Fair" :
    score === 4 ? "Good" : "Strong";
  const colorClass =
    score <= 2 ? "bg-red-500" :
    score === 3 ? "bg-amber-500" :
    score === 4 ? "bg-emerald-500" : "bg-green-600";

  return { score, label, colorClass, checks };
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="h-5 w-5" aria-hidden="true">
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 3.1 13.22l7.98 6.19C12.97 13.72 18.1 9.5 24 9.5Z" transform="translate(0 4)" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.76 7.18l7.73 6C44.42 38.05 46.98 31.9 46.98 24.55Z" />
      <path fill="#FBBC05" d="M10.08 28.59A14.4 14.4 0 0 1 9.3 24c0-1.59.27-3.13.76-4.59l-7.98-6.19A23.9 23.9 0 0 0 0 24c0 3.88.93 7.55 2.58 10.78l7.5-6.19Z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.9-5.8l-7.73-6c-2.14 1.45-4.88 2.3-8.17 2.3-5.9 0-11.03-3.98-12.84-9.34l-7.98 6.19C6.59 43.02 14.62 48 24 48Z" />
    </svg>
  );
}

export function RegisterForm({ onLogin }: RegisterFormProps) {
  const {
    signUp,
    providerMode,
    firebaseAvailable,
    signInWithProvider,
    status,
    user,
    toAuthError,
  } = useAuth();

  const navigate = useNavigate();
  const location = useLocation();
  const routeEmail =
    (location.state as { email?: string } | null)?.email ||
    new URLSearchParams(location.search).get("email") ||
    "";

  const [formError, setFormError] = useState<{ title: string; detail: string } | null>(null);
  const [socialError, setSocialError] = useState<string | null>(null);
  const [socialLoading, setSocialLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const {
    register,
    handleSubmit,
    setError,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    mode: "onTouched",
    defaultValues: {
      fullName: "",
      email: routeEmail,
      role: "lawyer",
      password: "",
      confirmPassword: "",
      acceptTerms: false as unknown as true,
    },
  });

  const password = watch("password");
  const values = watch();
  const passwordStrength = getPasswordStrength(password ?? "");

  useEffect(() => {
    if (status === "authenticated") {
      const nextDest = (!user?.platformGoal || user?.role === "member") ? "/onboarding" : "/dashboard";
      navigate(nextDest, { replace: true });
    }
  }, [status, user, navigate]);

  useEffect(() => {
    if (routeEmail) {
      setValue("email", routeEmail, { shouldValidate: true });
    }
  }, [routeEmail, setValue]);

  const handleGoogleSignIn = async () => {
    setFormError(null);
    setSocialError(null);
    setSocialLoading(true);

    try {
      const authUser = await signInWithProvider("google", { mode: "register" });
      const nextDest = (!authUser.platformGoal || authUser.role === "member") ? "/onboarding" : "/dashboard";
      navigate(nextDest, { replace: true });
    } catch (error) {
      const payload = toAuthError(error, "Google sign-in could not be completed. Please try again.");
      if (payload.code === "email_already_registered" || (error as any)?.status === 409) {
        setFormError({
          title: "Email already registered",
          detail: "This Google account is already registered. Please sign in instead.",
        });
        setSocialError("This Google account is already registered. Please sign in instead.");
      } else {
        setSocialError(payload.message);
      }
    } finally {
      setSocialLoading(false);
    }
  };

  const onSubmit = async (data: RegisterValues) => {
    setFormError(null);
    setSocialError(null);

    try {
      await signUp({
        fullName: data.fullName.trim(),
        email: data.email.trim(),
        password: data.password,
      });
    } catch (error) {
      const payload = toAuthError(error, "We could not create your account. Please try again.");
      if (payload.code === "email_already_registered" || (error as any)?.status === 409) {
        setFormError({
          title: "Email already registered",
          detail: `The email address "${data.email}" is already registered. Please sign in instead.`,
        });
        setError("email", { message: "This email address is already registered." });
        return;
      }

      setFormError({ title: "Registration failed", detail: payload.message });
    }
  };

  const fullNameField = register("fullName");
  const emailField = register("email");
  const passwordField = register("password");
  const confirmPasswordField = register("confirmPassword");

  return (
    <section className="mx-auto w-full max-w-xl rounded-[6px] border border-line bg-paper p-5 shadow-paper sm:p-8">
      <header className="mb-6">
        <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">Create your account</p>
        <h2 className="mt-2 font-serif text-2xl font-semibold leading-tight text-ink sm:text-3xl">Join LegalCase AI</h2>
        <p className="mt-2 text-sm leading-6 text-muted">Create an account to organize documents and explore evidence-backed legal research.</p>
      </header>

      {(firebaseAvailable || providerMode === "firebase") && (
        <>
          <button
            type="button"
            onClick={handleGoogleSignIn}
            disabled={socialLoading || isSubmitting}
            className="flex min-h-11 w-full items-center justify-center gap-3 rounded-[4px] border border-line bg-paper px-4 py-2.5 text-sm font-medium text-ink transition hover:border-brass/60 hover:bg-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {socialLoading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <GoogleMark />}
            Continue with Google
          </button>
          {socialError && (
            <AuthAlert tone="error" show title="Google sign-in failed" id="register-social-error">
              {socialError}
              <div className="mt-2 flex items-center gap-3">
                <Link to="/login" className="text-sm font-semibold text-courtroom underline underline-offset-4 hover:text-courtroom-deep">
                  Sign In instead
                </Link>
                <button type="button" onClick={() => setSocialError(null)} className="text-sm font-semibold underline underline-offset-4 text-muted hover:text-ink">
                  Dismiss
                </button>
              </div>
            </AuthAlert>
          )}
          <div className="my-5 flex items-center gap-3 text-[11px] font-medium uppercase tracking-[0.15em] text-muted">
            <span className="h-px flex-1 bg-line-soft" />
            <span>or register with email</span>
            <span className="h-px flex-1 bg-line-soft" />
          </div>
        </>
      )}

      <AuthAlert tone="error" show={Boolean(formError)} title={formError?.title}>
        {formError?.detail}
        {formError?.title === "Email already registered" && (
          <span className="mt-2 block">
            <Link to="/login" className="font-semibold underline underline-offset-4 text-courtroom">
              Click here to sign in with this email
            </Link>
          </span>
        )}
      </AuthAlert>

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <div>
          <label htmlFor="register-full-name" className="mb-1.5 block text-sm font-medium text-ink">Full name</label>
          <div className="relative">
            <UserRound className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              id="register-full-name"
              autoComplete="name"
              placeholder="Enter your full name"
              aria-invalid={Boolean(errors.fullName)}
              aria-describedby={errors.fullName ? "register-full-name-error" : undefined}
              className="min-h-11 w-full rounded-[4px] border border-line bg-paper py-2.5 pl-10 pr-3 text-sm text-ink outline-none transition placeholder:text-muted/60 focus:border-courtroom focus:ring-2 focus:ring-brass/25 aria-[invalid=true]:border-danger"
              {...fullNameField}
            />
          </div>
          {errors.fullName && <p id="register-full-name-error" className="mt-1 text-xs text-danger">{errors.fullName.message}</p>}
        </div>

        <div>
          <label htmlFor="register-email" className="mb-1.5 block text-sm font-medium text-ink">Email address</label>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              id="register-email"
              type="email"
              autoComplete="email"
              inputMode="email"
              placeholder="you@example.com"
              aria-invalid={Boolean(errors.email)}
              aria-describedby={errors.email ? "register-email-error" : undefined}
              className="min-h-11 w-full rounded-[4px] border border-line bg-paper py-2.5 pl-10 pr-3 text-sm text-ink outline-none transition placeholder:text-muted/60 focus:border-courtroom focus:ring-2 focus:ring-brass/25 aria-[invalid=true]:border-danger"
              {...emailField}
            />
          </div>
          {errors.email && <p id="register-email-error" className="mt-1 text-xs text-danger">{errors.email.message}</p>}
        </div>

        <div>
          <label htmlFor="register-password" className="mb-1.5 block text-sm font-medium text-ink">Create a password</label>
          <div className="relative">
            <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              id="register-password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Create a strong password"
              aria-invalid={Boolean(errors.password)}
              aria-describedby={errors.password ? "register-password-error" : undefined}
              className="min-h-11 w-full rounded-[4px] border border-line bg-paper py-2.5 pl-10 pr-11 text-sm text-ink outline-none transition placeholder:text-muted/60 focus:border-courtroom focus:ring-2 focus:ring-brass/25 aria-[invalid=true]:border-danger"
              {...passwordField}
            />
            <button type="button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? "Hide password" : "Show password"} className="absolute right-3 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40">
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {errors.password && <p id="register-password-error" className="mt-1 text-xs text-danger">{errors.password.message}</p>}
          {password.length > 0 && (
            <div className="mt-3 space-y-2" aria-live="polite">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted">Password strength</span>
                <span className={`text-xs font-semibold ${
                  passwordStrength.score <= 2 ? "text-danger" :
                  passwordStrength.score === 3 ? "text-warning" : "text-success"
                }`}>{passwordStrength.label}</span>
              </div>
              <div className="grid grid-cols-5 gap-1" role="img" aria-label={`Password strength: ${passwordStrength.label}`}>
                {Array.from({ length: 5 }, (_, index) => (
                  <span
                    key={index}
                    className={`h-1.5 rounded-full ${
                      index < passwordStrength.score ? passwordStrength.colorClass : "bg-line-soft"
                    }`}
                  />
                ))}
              </div>
              <ul className="grid grid-cols-1 gap-1 text-xs text-muted sm:grid-cols-2">
                {passwordStrength.checks.map((check) => (
                  <li key={check.label} className={`flex items-center gap-1.5 ${check.passed ? "text-success" : "text-muted"}`}>
                    {check.passed ? <Check className="h-3 w-3 shrink-0" aria-hidden /> : <Circle className="h-3 w-3 shrink-0" aria-hidden />}
                    {check.label}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div>
          <label htmlFor="register-confirm-password" className="mb-1.5 block text-sm font-medium text-ink">Confirm password</label>
          <div className="relative">
            <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              id="register-confirm-password"
              type={showConfirmPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Re-enter your password"
              aria-invalid={Boolean(errors.confirmPassword)}
              aria-describedby={errors.confirmPassword ? "register-confirm-password-error" : undefined}
              className="min-h-11 w-full rounded-[4px] border border-line bg-paper py-2.5 pl-10 pr-11 text-sm text-ink outline-none transition placeholder:text-muted/60 focus:border-courtroom focus:ring-2 focus:ring-brass/25 aria-[invalid=true]:border-danger"
              {...confirmPasswordField}
            />
            <button type="button" onClick={() => setShowConfirmPassword((value) => !value)} aria-label={showConfirmPassword ? "Hide confirm password" : "Show confirm password"} className="absolute right-3 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40">
              {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {errors.confirmPassword && <p id="register-confirm-password-error" className="mt-1 text-xs text-danger">{errors.confirmPassword.message}</p>}
          {values.confirmPassword && values.confirmPassword === password && !errors.confirmPassword && (
            <p className="mt-1 text-xs text-success">Passwords match.</p>
          )}
        </div>

        <div>
          <label htmlFor="register-role" className="mb-1.5 block text-sm font-medium text-ink">Your role</label>
          <select
            id="register-role"
            {...register("role")}
            className="min-h-11 w-full rounded-[4px] border border-line bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-courtroom focus:ring-2 focus:ring-brass/25"
          >
            <option value="">Select your role</option>
            {ROLES.map((role) => <option key={role.value} value={role.value}>{role.label}</option>)}
          </select>
          {errors.role && <p className="mt-1 text-xs text-danger">{errors.role.message}</p>}
        </div>

        <div>
          <div className="flex items-start gap-2.5">
            <input
              id="accept-terms"
              type="checkbox"
              aria-invalid={Boolean(errors.acceptTerms)}
              aria-describedby={errors.acceptTerms ? "accept-terms-error" : undefined}
              className="mt-1 h-4 w-4 shrink-0 rounded border-line accent-courtroom focus:ring-brass/30"
              {...register("acceptTerms")}
            />
            <label htmlFor="accept-terms" className="text-sm leading-6 text-ink">
              I agree to the{" "}
              <Link to="/terms" className="font-semibold text-courtroom underline underline-offset-4 hover:text-courtroom-deep">Terms of Service</Link>
              {" "}and{" "}
              <Link to="/privacy" className="font-semibold text-courtroom underline underline-offset-4 hover:text-courtroom-deep">Privacy Policy</Link>.
            </label>
          </div>
          {errors.acceptTerms && <p id="accept-terms-error" className="mt-1 text-xs text-danger">{errors.acceptTerms.message}</p>}
        </div>

        <button
          type="submit"
          disabled={isSubmitting || socialLoading}
          aria-busy={isSubmitting || undefined}
          className="flex min-h-11 w-full items-center justify-center gap-2 rounded-[4px] bg-courtroom px-4 py-2.5 text-sm font-medium text-white transition hover:bg-courtroom-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/40 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting ? (
            <><Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Creating account…</>
          ) : (
            <>Create account <ChevronRight className="h-4 w-4" aria-hidden /></>
          )}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        Already have an account?{" "}
        <Link
          to="/login"
          onClick={(event) => {
            event.preventDefault();
            onLogin();
          }}
          className="font-semibold text-courtroom underline-offset-4 hover:underline hover:text-courtroom-deep"
        >
          Log in
        </Link>
      </p>
    </section>
  );
}
