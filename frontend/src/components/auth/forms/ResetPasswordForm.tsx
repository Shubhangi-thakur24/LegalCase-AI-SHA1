import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { KeyRound, ShieldAlert } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { resetPasswordSchema, type ResetPasswordValues } from "@/validation/authSchemas";
import { PasswordField } from "../PasswordField";
import { PasswordStrength } from "../PasswordStrength";
import { AuthAlert } from "../AuthAlert";
import { AuthButton } from "../AuthButton";
import { EASE } from "@/components/ui/Motion";
import { motion } from "framer-motion";

const STEP = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } };

export function ResetPasswordForm() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get("token") ?? "";
  const { resetPassword, toAuthError, providerMode } = useAuth();
  const [done, setDone] = useState(false);
  const [formError, setFormError] = useState<{ title: string; detail: string } | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordValues>({
    resolver: zodResolver(resetPasswordSchema),
    mode: "onTouched",
    defaultValues: { password: "", confirmPassword: "" },
  });

  const password = watch("password");
  const confirm = watch("confirmPassword");

  useEffect(() => {
    if (!token) {
      setFormError({
        title: "This reset link is incomplete",
        detail:
          "The link is missing its security token. Please open the most recent e-mail we sent you and select the button inside it.",
      });
    }
  }, [token]);

  const onSubmit = async (values: ResetPasswordValues) => {
    setFormError(null);
    try {
      const result = await resetPassword({ token, password: values.password });
      if (result.user) {
        navigate("/dashboard", { replace: true });
      } else {
        setDone(result.reset);
      }
    } catch (error) {
      const payload = toAuthError(error, "We could not update your password. Please try again.");

      if (payload.code === "weak_password" || payload.fieldErrors?.password || payload.fieldErrors?.new_password) {
        setError("password", { type: "server", message: "Weak password. Choose a stronger one." }, { shouldFocus: true });
        return;
      }

      const expired = payload.code === "token_expired";
      const invalid =
        payload.code === "invalid_token" || payload.status === 400 || payload.status === 403 || payload.status === 404;
      setFormError({
        title: expired ? "This reset link has expired" : invalid ? "This reset link is not valid" : "Password not updated",
        detail: expired
          ? "Reset links stay valid for sixty minutes. Request a fresh link and set your new password within that window."
          : invalid
            ? "The link may already have been used, or it was copied incompletely. Request a fresh link and open it directly."
            : payload.message,
      });
    }
  };

  if (done) {
    return (
      <div className="space-y-6">
        <AuthAlert tone="success" title="Your password has been updated.">
          All previous sessions were signed out for safety. Sign in with your new password to continue.
        </AuthAlert>
        <Link to="/login" className="btn-primary w-full">
          Continue to sign in
        </Link>
      </div>
    );
  }

  return (
    <div>
      <AuthAlert tone="warning" show={Boolean(formError)} title={formError?.title}>
        {formError?.detail}
        <span className="mt-2 flex flex-wrap items-center gap-4">
          <Link to="/forgot-password" className="link-brass">
            Request a new link
          </Link>
          <Link to="/login" className="link-brass">
            Back to sign in
          </Link>
        </span>
      </AuthAlert>

      {!formError && (
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
          <input type="hidden" name="token" value={token} readOnly />

          <motion.div
            variants={{ hidden: {}, show: { transition: { staggerChildren: 0.08, delayChildren: 0.1 } } }}
            initial="hidden"
            animate="show"
            className="space-y-5"
          >
            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }} className="auth-panel p-4">
              <p className="flex items-start gap-3 text-[13px] leading-relaxed text-ink/85">
                <ShieldAlert className="mt-px h-4 w-4 shrink-0 text-walnut" aria-hidden />
                <span>
                  You are setting a new password for a verified reset request.{" "}
                  {providerMode === "local"
                    ? "The link is checked once on this device and then discarded."
                    : "The token is sent to the API once and is then discarded."}
                </span>
              </p>
            </motion.div>

            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
              <PasswordField
                label="New password"
                autoComplete="new-password"
                placeholder="At least 10 characters"
                icon={<KeyRound className="h-4 w-4" aria-hidden />}
                error={errors.password?.message}
                required
                autoFocus={typeof window !== "undefined" && window.innerWidth >= 768}
                {...register("password")}
              />
              <PasswordStrength value={password ?? ""} forceWeak={errors.password?.type === "server"} />
            </motion.div>

            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
              <PasswordField
                label="Confirm new password"
                autoComplete="new-password"
                placeholder="Re-enter your new password"
                icon={<KeyRound className="h-4 w-4" aria-hidden />}
                error={errors.confirmPassword?.message}
                valid={confirm?.length > 0 && confirm === password}
                required
                {...register("confirmPassword")}
              />
            </motion.div>

            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
              <AuthButton fullWidth loading={isSubmitting} disabled={!token}>
                Set new password
              </AuthButton>
            </motion.div>
          </motion.div>
        </form>
      )}
    </div>
  );
}
