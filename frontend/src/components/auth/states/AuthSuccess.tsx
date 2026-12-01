import { Link, useSearchParams } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { Check } from "lucide-react";
import { EASE } from "@/components/ui/Motion";
import { StateScreen } from "./StateScreen";

const COPY: Record<string, { title: string; description: string; primaryLabel: string; primaryTo: string }> = {
  verified: {
    title: "Your e-mail address is confirmed.",
    description:
      "Your LegalCase workspace is now active. Sign in to upload a document, trace evidence and explore legal research in English and Hindi.",
    primaryLabel: "Continue to sign in",
    primaryTo: "/login",
  },
  "password-reset": {
    title: "Your new password is ready to use.",
    description:
      "Every earlier session was signed out for safety. Sign in with the password you have just set to return to your workspace.",
    primaryLabel: "Continue to sign in",
    primaryTo: "/login",
  },
  "signed-in": {
    title: "You are signed in.",
    description:
      "Welcome to your legal intelligence workspace. Your documents, research and evidence trails are ready when you are.",
    primaryLabel: "Open workspace",
    primaryTo: "/workspace",
  },
};

export function AuthSuccess() {
  const [params] = useSearchParams();
  const type = params.get("type") ?? "signed-in";
  const copy = COPY[type] ?? COPY["signed-in"];
  const reduce = useReducedMotion();

  return (
    <StateScreen
      eyebrow="All set"
      tone="success"
      title={copy.title}
      description={copy.description}
      primary={{ label: copy.primaryLabel, to: copy.primaryTo }}
      secondary={{ label: "Back to home", to: "/" }}
    >
      <div className="flex items-center gap-4 border-t border-line pt-6">
        <motion.span
          initial={reduce ? false : { scale: 0.85, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ duration: 0.7, ease: EASE, delay: 0.15 }}
          className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-success/12 text-success"
          aria-hidden
        >
          <motion.span
            initial={reduce ? false : { pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.6, ease: EASE, delay: 0.3 }}
          >
            <Check className="h-5 w-5" strokeWidth={2.4} />
          </motion.span>
        </motion.span>
        <p className="text-[13.5px] leading-relaxed text-muted">
          {type === "signed-in" ? (
            <>
              Need to switch accounts?{" "}
              <Link to="/login" className="link-brass">
                Sign out and sign in again
              </Link>
              .
            </>
          ) : (
            <>
              Remembered something else?{" "}
              <Link to="/forgot-password" className="link-brass">
                Review your account recovery options
              </Link>
              .
            </>
          )}
        </p>
      </div>
    </StateScreen>
  );
}
