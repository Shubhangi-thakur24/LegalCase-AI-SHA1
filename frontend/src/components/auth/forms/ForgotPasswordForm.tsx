import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Mail } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { forgotPasswordSchema, type ForgotPasswordValues } from "@/validation/authSchemas";
import { FormField } from "../FormField";
import { AuthAlert } from "../AuthAlert";
import { AuthButton } from "../AuthButton";
import { DeliveryPreviewPanel } from "../DeliveryPreview";
import type { DeliveryPreview } from "@/services/authService";
import { EASE } from "@/components/ui/Motion";
import { motion } from "framer-motion";

const STEP = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } };

export function ForgotPasswordForm() {
  const { requestPasswordReset, toAuthError } = useAuth();
  const [sent, setSent] = useState<{ email: string; delivery?: DeliveryPreview } | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordValues>({
    resolver: zodResolver(forgotPasswordSchema),
    mode: "onTouched",
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: ForgotPasswordValues) => {
    setFormError(null);
    try {
      const result = await requestPasswordReset(values.email);
      setSent({ email: values.email.trim().toLowerCase(), delivery: result.delivery });
    } catch (error) {
      const payload = toAuthError(error, "We could not process that request. Please try again.");
      setFormError(payload.message);
    }
  };

  if (sent) {
    return (
      <div className="space-y-6">
        <AuthAlert
          tone="success"
          title={sent.delivery ? "Your reset link is ready." : "If that address is registered, a reset link is on its way."}
        >
          {sent.delivery ? (
            <>
              Use the link below to set a new password for{" "}
              <strong className="font-semibold text-ink">{sent.email}</strong>. It can be used once and expires in sixty
              minutes.
            </>
          ) : (
            <>
              We have sent instructions to <strong className="font-semibold text-ink">{sent.email}</strong>. For privacy
              reasons we do not confirm whether an address exists in our records. The link expires in sixty minutes.
            </>
          )}
        </AuthAlert>

        {sent.delivery ? (
          <DeliveryPreviewPanel delivery={sent.delivery} kind="reset" />
        ) : (
          <ol className="space-y-3 border-l border-line pl-5 text-[13.5px] leading-relaxed text-muted">
            <li>
              <span className="font-semibold text-ink">1.</span> Open the e-mail and select “Set a new password”.
            </li>
            <li>
              <span className="font-semibold text-ink">2.</span> Choose a password that meets all four requirements.
            </li>
            <li>
              <span className="font-semibold text-ink">3.</span> Sign in with your new password.
            </li>
          </ol>
        )}

        <div className="flex flex-col gap-3 sm:flex-row">
          {sent.delivery?.link ? (
            <Link to={sent.delivery.link} className="btn-primary flex-1">
              Set a new password
            </Link>
          ) : (
            <Link to="/reset-password" className="btn-primary flex-1">
              I have a reset link
            </Link>
          )}
          <Link to="/login" className="btn-secondary flex-1">
            Back to sign in
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <AuthAlert tone="error" show={Boolean(formError)} title="Request not sent">
        {formError}
      </AuthAlert>

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
        <motion.div
          variants={{ hidden: {}, show: { transition: { staggerChildren: 0.08, delayChildren: 0.1 } } }}
          initial="hidden"
          animate="show"
          className="space-y-5"
        >
          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <FormField
              label="E-mail address"
              type="email"
              autoComplete="email"
              inputMode="email"
              placeholder="name@firm.com"
              icon={<Mail className="h-4 w-4" aria-hidden />}
              hint="Use the address you registered with. We never display whether an address exists."
              error={errors.email?.message}
              required
              autoFocus={typeof window !== "undefined" && window.innerWidth >= 768}
              {...register("email")}
            />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <AuthButton fullWidth loading={isSubmitting}>
              Send reset link
            </AuthButton>
          </motion.div>
        </motion.div>
      </form>

      <p className="mt-7 text-center text-[13.5px] text-muted">
        Remembered it?{" "}
        <Link to="/login" className="link-brass">
          Back to sign in
        </Link>
      </p>
    </div>
  );
}
