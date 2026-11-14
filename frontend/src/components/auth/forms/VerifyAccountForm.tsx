import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ClipboardEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import { Mail } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useCountdown } from "@/hooks/useCountdown";
import { emailSchema } from "@/validation/authSchemas";
import type { DeliveryPreview } from "@/services/authService";
import type { AuthErrorCode } from "@/types/auth";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";
import { FormField } from "../FormField";
import { AuthAlert } from "../AuthAlert";
import { AuthButton } from "../AuthButton";
import { DeliveryPreviewPanel } from "../DeliveryPreview";

const CODE_LENGTH = 6;
const emptyCode = () => Array<string>(CODE_LENGTH).fill("");
const STEP = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } };

interface Feedback {
  title: string;
  detail: string;
}

const ERROR_TITLES: Partial<Record<AuthErrorCode, string>> = {
  token_expired: "This code has expired",
  rate_limited: "Too many attempts",
  invalid_token: "That code is not correct",
  service_unavailable: "Verification is unavailable right now",
};

export function VerifyAccountForm() {
  const [params] = useSearchParams();
  const linkToken = params.get("token") ?? "";
  const presetEmail = params.get("email") ?? "";
  const presetCode = (params.get("code") ?? "").replace(/\D/g, "").slice(0, CODE_LENGTH);
  const { verifyEmail, resendVerification, toAuthError } = useAuth();
  const countdown = useCountdown(45);

  const [email, setEmail] = useState(presetEmail);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [digits, setDigits] = useState<string[]>(() => emptyCode().map((_, index) => presetCode[index] ?? ""));
  const [codeError, setCodeError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);
  const [verified, setVerified] = useState<{ email?: string; alreadyVerified?: boolean } | null>(null);
  const [resent, setResent] = useState<{ delivery?: DeliveryPreview; alreadyVerified?: boolean } | null>(null);
  const [feedback, setFeedback] = useState<Feedback | null>(null);

  const inputs = useRef<(HTMLInputElement | null)[]>([]);
  const emailRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (linkToken) return;
    if (!presetEmail) {
      emailRef.current?.focus();
      return;
    }
    const firstEmpty = digits.findIndex((digit) => !digit);
    inputs.current[firstEmpty === -1 ? CODE_LENGTH - 1 : firstEmpty]?.focus();
    // Run once on mount only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* ------------------------------------------------------------ helpers */

  const validEmail = (): string | null => {
    const parsed = emailSchema.safeParse(email);
    if (!parsed.success) {
      setEmailError(parsed.error.issues[0]?.message ?? "Please enter a valid e-mail address.");
      emailRef.current?.focus();
      return null;
    }
    setEmailError(null);
    return parsed.data;
  };

  const updateDigits = (next: string[]) => {
    setDigits(next);
    setCodeError(null);
  };

  const handleDigit = (index: number, raw: string) => {
    const clean = raw.replace(/\D/g, "");
    const next = [...digits];
    if (!clean) {
      next[index] = "";
      updateDigits(next);
      return;
    }
    clean.split("").forEach((char, offset) => {
      if (index + offset < CODE_LENGTH) next[index + offset] = char;
    });
    updateDigits(next);
    inputs.current[Math.min(index + clean.length, CODE_LENGTH - 1)]?.focus();
  };

  const handleKeyDown = (index: number, event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Backspace" && !digits[index] && index > 0) inputs.current[index - 1]?.focus();
    if (event.key === "ArrowLeft" && index > 0) inputs.current[index - 1]?.focus();
    if (event.key === "ArrowRight" && index < CODE_LENGTH - 1) inputs.current[index + 1]?.focus();
  };

  const handlePaste = (event: ClipboardEvent<HTMLInputElement>) => {
    event.preventDefault();
    const pasted = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, CODE_LENGTH).split("");
    if (!pasted.length) return;
    updateDigits(emptyCode().map((_, index) => pasted[index] ?? ""));
    inputs.current[Math.min(pasted.length, CODE_LENGTH - 1)]?.focus();
  };

  /* ------------------------------------------------------------ actions */

  const handleVerify = async (event: FormEvent) => {
    event.preventDefault();
    setFeedback(null);
    setResent(null);
    const cleanEmail = validEmail();
    if (!cleanEmail) return;

    const code = digits.join("");
    if (code.length !== CODE_LENGTH) {
      setCodeError("Enter all six digits of the code.");
      const firstEmpty = digits.findIndex((digit) => !digit);
      inputs.current[firstEmpty === -1 ? 0 : firstEmpty]?.focus();
      return;
    }

    setVerifying(true);
    try {
      const result = await verifyEmail({ code, email: cleanEmail });
      setVerified({ email: result.email ?? cleanEmail, alreadyVerified: result.alreadyVerified });
    } catch (error) {
      const payload = toAuthError(error, "We could not verify that code. Please try again.");
      setFeedback({ title: ERROR_TITLES[payload.code] ?? "Verification failed", detail: payload.message });
      if (payload.code === "invalid_token" || payload.code === "token_expired") {
        updateDigits(emptyCode());
        inputs.current[0]?.focus();
      }
    } finally {
      setVerifying(false);
    }
  };

  const handleLinkVerify = async () => {
    setFeedback(null);
    setVerifying(true);
    try {
      const result = await verifyEmail({ token: linkToken });
      setVerified({ email: result.email });
    } catch (error) {
      const payload = toAuthError(error, "That verification link is no longer valid.");
      setFeedback({ title: "This verification link is not valid", detail: payload.message });
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    setFeedback(null);
    setResent(null);
    const cleanEmail = validEmail();
    if (!cleanEmail) return;

    setResending(true);
    try {
      const result = await resendVerification(cleanEmail);
      setResent({ delivery: result.delivery, alreadyVerified: result.alreadyVerified });
      if (result.sent) {
        countdown.start(45);
        updateDigits(emptyCode());
        inputs.current[0]?.focus();
      }
    } catch (error) {
      const payload = toAuthError(error, "We could not send a new code. Please try again.");
      setFeedback({ title: "Could not send a new code", detail: payload.message });
    } finally {
      setResending(false);
    }
  };

  /* ------------------------------------------------------------ views */

  if (verified) {
    return (
      <div className="space-y-6">
        <AuthAlert
          tone="success"
          title={verified.alreadyVerified ? "This address was already verified." : "Your e-mail address is verified."}
        >
          Your workspace is ready. Sign in to start reading documents, tracing evidence and exploring the platform.
        </AuthAlert>
        <Link to="/login" state={verified.email ? { email: verified.email } : undefined} className="btn-primary w-full">
          Continue to sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <AuthAlert tone="error" show={Boolean(feedback)} title={feedback?.title}>
        {feedback?.detail}
        <span className="mt-2 flex flex-wrap items-center gap-4">
          <Link to="/login" className="link-brass">
            Back to sign in
          </Link>
          <Link to="/register" className="link-brass">
            Create a new account
          </Link>
        </span>
      </AuthAlert>

      <AuthAlert
        tone={resent?.alreadyVerified ? "info" : "success"}
        show={Boolean(resent)}
        title={resent?.alreadyVerified ? "This address is already verified." : "A new code has been issued."}
      >
        {resent?.alreadyVerified ? (
          <>
            You can sign in straight away.{" "}
            <Link to="/login" className="link-brass">
              Go to sign in
            </Link>
          </>
        ) : resent?.delivery ? (
          "Use the code shown below. Any earlier code no longer works."
        ) : (
          <>
            Check <strong className="font-semibold text-ink">{email}</strong>. The code is valid for 24 hours.
          </>
        )}
      </AuthAlert>

      {resent?.delivery && <DeliveryPreviewPanel delivery={resent.delivery} kind="verification" />}

      {linkToken ? (
        <div className="space-y-5">
          <p className="font-serif text-[16px] leading-relaxed text-ink/85">
            We found a verification token in this link. Select the button below to confirm your address.
          </p>
          <AuthButton type="button" fullWidth loading={verifying} onClick={handleLinkVerify}>
            Verify my e-mail address
          </AuthButton>
        </div>
      ) : (
        <form onSubmit={handleVerify} noValidate>
          <motion.div
            variants={{ hidden: {}, show: { transition: { staggerChildren: 0.08, delayChildren: 0.1 } } }}
            initial="hidden"
            animate="show"
            className="space-y-5"
          >
            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
              <FormField
                ref={emailRef}
                label="E-mail address"
                name="email"
                type="email"
                autoComplete="email"
                inputMode="email"
                placeholder="name@firm.com"
                icon={<Mail className="h-4 w-4" aria-hidden />}
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);
                  setEmailError(null);
                }}
                error={emailError ?? undefined}
                required
              />
            </motion.div>

            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
              <span id="code-label" className="field-label">
                Verification code
              </span>
              <div
                role="group"
                aria-labelledby="code-label"
                aria-describedby={codeError ? "code-error" : "code-hint"}
                onPaste={handlePaste}
                className="flex gap-2 sm:gap-2.5"
              >
                {digits.map((digit, index) => (
                  <motion.input
                    key={index}
                    ref={(element) => {
                      inputs.current[index] = element;
                    }}
                    value={digit}
                    onChange={(event) => handleDigit(index, event.target.value)}
                    onKeyDown={(event) => handleKeyDown(index, event)}
                    onFocus={(event) => event.currentTarget.select()}
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    aria-label={`Digit ${index + 1} of ${CODE_LENGTH}`}
                    maxLength={CODE_LENGTH}
                    aria-invalid={codeError ? true : undefined}
                    initial={false}
                    animate={{ borderColor: codeError ? "var(--color-danger)" : digit ? "var(--color-courtroom)" : "var(--color-line)" }}
                    transition={{ duration: 0.3, ease: EASE }}
                    className={cn(
                      "field-input h-14 flex-1 px-0 text-center font-serif text-[1.5rem] tracking-[0.05em] sm:h-16",
                      codeError && "border-danger"
                    )}
                  />
                ))}
              </div>
              {codeError ? (
                <p id="code-error" role="alert" className="field-error">
                  {codeError}
                </p>
              ) : (
                <p id="code-hint" className="field-hint">
                  Enter the six digits from your code. You can paste the whole code and it will fill automatically.
                </p>
              )}
            </motion.div>

            <motion.div variants={STEP} transition={{ duration: 0.6, ease: EASE }}>
              <AuthButton fullWidth loading={verifying}>
                Verify and continue
              </AuthButton>
            </motion.div>
          </motion.div>
        </form>
      )}

      {!linkToken && (
        <div className="border-t border-line pt-6">
          <p className="text-[13px] font-semibold text-ink">Did the code not arrive, or has it expired?</p>
          <p className="mt-1 text-[12.5px] leading-relaxed text-muted">
            We will issue a fresh code for the e-mail address entered above.
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <AuthButton
              type="button"
              variant="secondary"
              loading={resending}
              disabled={countdown.active}
              onClick={handleResend}
            >
              {countdown.active ? `Resend available in ${countdown.seconds}s` : "Send a new code"}
            </AuthButton>
            <Link to="/login" className="link-brass">
              Back to sign in
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
