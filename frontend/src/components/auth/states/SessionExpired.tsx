import { Link } from "react-router-dom";
import { Clock, KeyRound, ShieldCheck } from "lucide-react";
import { StateScreen } from "./StateScreen";

export function SessionExpired() {
  return (
    <StateScreen
      eyebrow="Session ended"
      tone="warning"
      title="Your session has expired."
      description="For security, LegalCase keeps sign-in sessions short. Nothing you were working on has been deleted — your documents and saved research are exactly where you left them."
      icon={<Clock className="h-6 w-6" aria-hidden />}
      primary={{ label: "Sign in again", to: "/login" }}
      secondary={{ label: "Back to home", to: "/" }}
    >
      <ul className="grid gap-3 border-t border-line pt-6 text-[13.5px] leading-relaxed text-muted sm:grid-cols-2">
        <li className="flex gap-3">
          <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-brass" aria-hidden />
          <span>
            <span className="font-semibold text-ink">Access tokens are short-lived.</span> They are held in memory only and
            renewed quietly from a longer-lived sign-in session.
          </span>
        </li>
        <li className="flex gap-3">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brass" aria-hidden />
          <span>
            <span className="font-semibold text-ink">No silent data loss.</span> Drafts are stored with your workspace, not
            with the session.
          </span>
        </li>
      </ul>
      <p className="mt-5 text-[13px] text-muted">
        Prefer to keep working?{" "}
        <Link to="/login" className="link-brass">
          Sign in
        </Link>{" "}
        and you will return to this page.
      </p>
    </StateScreen>
  );
}
