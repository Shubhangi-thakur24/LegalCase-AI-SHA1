import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { motion } from "framer-motion";
import { KeyRound, Mail } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { loginSchema, type LoginValues } from "@/validation/authSchemas";
import { EASE } from "@/components/ui/Motion";
import { FormField } from "../FormField";
import { PasswordField } from "../PasswordField";
import { AuthAlert } from "../AuthAlert";
import { AuthButton, AuthCheckbox } from "../AuthButton";
import { AuthSwitch } from "../AuthSwitch";

const FIELD = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } };
const AUTH_ROUTES = ["/login", "/register", "/forgot-password", "/reset-password"];

interface Feedback {
  title: string;
  detail: string;
  action?: { label: string; to: string };
}

export function LoginForm() {
  const { signIn, notice, dismissNotice, toAuthError, providerMode } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const state = location.state as { from?: string; email?: string } | null;
  const from = state?.from ?? null;
  const destination = from && !AUTH_ROUTES.some((route) => from.startsWith(route)) ? from : "/dashboard";
  const [feedback, setFeedback] = useState<Feedback | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    mode: "onTouched",
    defaultValues: { email: state?.email ?? "", password: "", remember: true },
  });

  const onSubmit = async (values: LoginValues) => {
    setFeedback(null);
    dismissNotice();
    try {
      await signIn(values);
      navigate(destination, { replace: true });
    } catch (error) {
      const payload = toAuthError(error, "We could not sign you in. Please try again.");
      switch (payload.code) {
        case "email_not_verified":
          setFeedback({
            title: "Sign in is not available for this account",
            detail: "The authentication service has not activated this account. Please contact your workspace administrator.",
          });
          return;
        case "account_locked":
          setFeedback({
            title: "Account temporarily locked",
            detail: payload.message,
            action: { label: "Reset your password", to: "/forgot-password" },
          });
          return;
        case "rate_limited":
          setFeedback({ title: "Too many attempts", detail: payload.message });
          return;
        case "service_unavailable":
        case "network_error":
          setFeedback({
            title: providerMode === "local" ? "Browser storage unavailable" : "Authentication service unavailable",
            detail: payload.message,
          });
          return;
        default:
          setFeedback({ title: "Sign in failed", detail: payload.message });
          if (payload.fieldErrors?.email) setError("email", { message: payload.fieldErrors.email });
          if (payload.fieldErrors?.password) setError("password", { message: payload.fieldErrors.password });
      }
    }
  };

  return (
    <div>
      <AuthAlert
        tone="warning"
        show={notice === "unreachable" && !feedback}
        title="The authentication service is not reachable right now."
      >
        Your details were not sent anywhere. Once the LegalCase API is connected at{" "}
        <code className="font-sans text-[12.5px] text-ink">VITE_API_BASE_URL</code>, sign-in will work without any change
        to this interface.
      </AuthAlert>

      <AuthAlert tone="warning" show={notice === "storage" && !feedback} title="Browser storage is unavailable.">
        Local secure mode keeps accounts in this browser's storage. Allow site data or leave private browsing, then
        reload the page.
      </AuthAlert>

      <AuthAlert tone="error" show={Boolean(feedback)} title={feedback?.title}>
        {feedback?.detail}
        {feedback?.action && (
          <span className="mt-2 block">
            <Link to={feedback.action.to} className="link-brass">
              {feedback.action.label}
            </Link>
          </span>
        )}
      </AuthAlert>

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-5">
        <motion.div
          variants={{ hidden: {}, show: { transition: { staggerChildren: 0.08, delayChildren: 0.15 } } }}
          initial="hidden"
          animate="show"
          className="space-y-5"
        >
          <motion.div variants={FIELD} transition={{ duration: 0.6, ease: EASE }}>
            <FormField
              label="E-mail address"
              type="email"
              autoComplete="email"
              inputMode="email"
              placeholder="name@firm.com"
              icon={<Mail className="h-4 w-4" aria-hidden />}
              error={errors.email?.message}
              required
              autoFocus={!state?.email}
              {...register("email")}
            />
          </motion.div>

          <motion.div variants={FIELD} transition={{ duration: 0.6, ease: EASE }}>
            <PasswordField
              label="Password"
              autoComplete="current-password"
              placeholder="Enter your password"
              icon={<KeyRound className="h-4 w-4" aria-hidden />}
              error={errors.password?.message}
              required
              autoFocus={Boolean(state?.email)}
              {...register("password")}
            />
          </motion.div>

          <motion.div
            variants={FIELD}
            transition={{ duration: 0.6, ease: EASE }}
            className="flex flex-wrap items-center justify-between gap-4"
          >
            <AuthCheckbox id="remember-me" label="Keep me signed in" {...register("remember")} />
            <Link to="/forgot-password" className="link-brass">
              Forgot your password?
            </Link>
          </motion.div>

          <motion.div variants={FIELD} transition={{ duration: 0.6, ease: EASE }}>
            <AuthButton fullWidth loading={isSubmitting}>
              Sign in
            </AuthButton>
            <p className="sr-only" aria-live="polite">
              {isSubmitting ? "Signing you in" : ""}
            </p>
          </motion.div>
        </motion.div>
      </form>

      <div className="mt-8">
        <AuthSwitch
          question="New to LegalCase AI?"
          explanation="Register to upload your own documents and start with an evidence-linked workspace."
          to="/register"
          actionLabel="Create an account"
          from={from}
        />
      </div>
    </div>
  );
}
