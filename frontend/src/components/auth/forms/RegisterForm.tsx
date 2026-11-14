import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Building2, KeyRound, Mail, UserRound } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { registerSchema, type RegisterValues } from "@/validation/authSchemas";
import { FormField } from "../FormField";
import { PasswordField } from "../PasswordField";
import { PasswordStrength } from "../PasswordStrength";
import { AuthAlert } from "../AuthAlert";
import { AuthButton, AuthCheckbox } from "../AuthButton";
import { AuthSwitch } from "../AuthSwitch";
import { EASE } from "@/components/ui/Motion";
import { motion } from "framer-motion";
import { Controller, get } from "react-hook-form";

const STEP = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } };

export function RegisterForm() {
  const { signUp, toAuthError } = useAuth();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<{ title: string; detail: string } | null>(null);

  const {
    register,
    control,
    handleSubmit,
    setError,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    mode: "onTouched",
    defaultValues: { fullName: "", email: "", organisation: "", password: "", confirmPassword: "", acceptTerms: false as unknown as true },
  });

  const password = watch("password");
  const values = watch();

  const onSubmit = async (data: RegisterValues) => {
    setFormError(null);
    try {
      await signUp({
        fullName: data.fullName,
        email: data.email,
        organisation: data.organisation || undefined,
        password: data.password,
      });
      navigate("/dashboard", { replace: true });
    } catch (error) {
      const payload = toAuthError(error, "We could not create your account. Please try again.");
      if (payload.code === "email_already_registered") {
        setFormError({
          title: "That e-mail address is already registered",
          detail: "You can sign in instead, or reset your password if you have forgotten it.",
        });
        setError("email", { message: "This e-mail address is already registered." });
        return;
      }
      setFormError({
        title: payload.code === "service_unavailable" ? "Authentication service unavailable" : "Registration failed",
        detail: payload.message,
      });
      for (const [field, message] of Object.entries(payload.fieldErrors ?? {})) {
        if (field === "full_name") setError("fullName", { message });
        else if (field === "password") setError("password", { message });
        else if (field === "email") setError("email", { message });
      }
    }
  };

  return (
    <div>
      <AuthAlert tone="error" show={Boolean(formError)} title={formError?.title}>
        {formError?.detail}
        {formError?.title === "That e-mail address is already registered" && (
          <span className="mt-2 flex flex-wrap gap-4">
            <Link to="/login" className="link-brass">
              Sign in
            </Link>
            <Link to="/forgot-password" className="link-brass">
              Reset password
            </Link>
          </span>
        )}
      </AuthAlert>

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
        <motion.div
          variants={{ hidden: {}, show: { transition: { staggerChildren: 0.07, delayChildren: 0.12 } } }}
          initial="hidden"
          animate="show"
          className="space-y-5"
        >
          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <FormField
              label="Full name"
              autoComplete="name"
              placeholder="Enter your full name"
              icon={<UserRound className="h-4 w-4" aria-hidden />}
              error={errors.fullName?.message}
              valid={!errors.fullName && get(values, "fullName")?.length > 1}
              required
              autoFocus
              {...register("fullName")}
            />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <FormField
              label="E-mail address"
              type="email"
              autoComplete="email"
              placeholder="name@firm.com"
              icon={<Mail className="h-4 w-4" aria-hidden />}
              error={errors.email?.message}
              required
              {...register("email")}
            />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <FormField
              label="Organisation, chamber or institution"
              optionalLabel="Optional"
              autoComplete="organization"
              placeholder="Law firm, chambers, research institution or university"
              icon={<Building2 className="h-4 w-4" aria-hidden />}
              error={errors.organisation?.message}
              {...register("organisation")}
            />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <PasswordField
              label="Create a password"
              autoComplete="new-password"
              placeholder="At least 10 characters"
              icon={<KeyRound className="h-4 w-4" aria-hidden />}
              error={errors.password?.message}
              aria-describedby="password-strength"
              required
              {...register("password")}
            />
            <PasswordStrength value={password ?? ""} />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <PasswordField
              label="Confirm password"
              autoComplete="new-password"
              placeholder="Re-enter your password"
              icon={<KeyRound className="h-4 w-4" aria-hidden />}
              error={errors.confirmPassword?.message}
              valid={values.confirmPassword?.length > 0 && values.confirmPassword === password}
              required
              {...register("confirmPassword")}
            />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <Controller
              control={control}
              name="acceptTerms"
              render={({ field }) => (
                <AuthCheckbox
                  id="accept-terms"
                  label={
                    <>
                      I agree to the <span className="font-semibold text-ink underline decoration-brass/60 underline-offset-2">Terms of Use</span> and the{" "}
                      <span className="font-semibold text-ink underline decoration-brass/60 underline-offset-2">Privacy Policy</span>, and I
                      understand that LegalCase AI does not provide legal advice.
                    </>
                  }
                  checked={Boolean(field.value)}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  error={errors.acceptTerms?.message}
                  name={field.name}
                />
              )}
            />
          </motion.div>

          <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
            <AuthButton fullWidth loading={isSubmitting}>
              Create account
            </AuthButton>
          </motion.div>
        </motion.div>
      </form>

      <div className="mt-8">
        <AuthSwitch
          question="Already have an account?"
          explanation="Sign in to return to your documents, research and evidence trails."
          to="/login"
          actionLabel="Sign in instead"
          variant="secondary"
          secondary={[{ label: "Forgot your password?", to: "/forgot-password" }]}
        />
      </div>
    </div>
  );
}
