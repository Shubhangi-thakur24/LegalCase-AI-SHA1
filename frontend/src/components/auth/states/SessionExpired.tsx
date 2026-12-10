import { Link, useLocation } from "react-router-dom";
import { Clock, KeyRound, ShieldCheck } from "lucide-react";
import { StateScreen } from "./StateScreen";

export function SessionExpired() {
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  return (
    <StateScreen
      eyebrow="Session ended"
      tone="warning"
      title="Your session has expired."
      description="Your secure session expired or was signed out. Sessions expire after 24 hours without activity. Sign in to continue; your saved workspace remains available."
      icon={<Clock className="h-6 w-6" aria-hidden />}
      primary={{ label: "Sign in again", to: "/login", state: from ? { from } : undefined }}
      secondary={{ label: "Back to home", to: "/" }}
    >
      <ul className="grid gap-3 border-t border-line pt-6 text-[13.5px] leading-relaxed text-muted sm:grid-cols-2">
        <li className="flex gap-3">
          <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-brass" aria-hidden />
          <span><span className="font-semibold text-ink">Sessions expire after inactivity.</span> Sign in again to securely restore access.</span>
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
        <Link to="/login" state={from ? { from } : undefined} className="link-brass">
          Sign in
        </Link>{" "}
        and you will return to your requested page.
      </p>
    </StateScreen>
  );
}
