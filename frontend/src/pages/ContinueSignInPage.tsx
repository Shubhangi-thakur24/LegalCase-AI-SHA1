import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, LogOut, MailCheck, Phone, ShieldCheck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { initialsOf } from "@/utils/format";
import { Wordmark } from "@/components/Navbar";

export default function ContinueSignInPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, signOut, busy } = useAuth();
  const [actionError, setActionError] = useState("");
  const avatarSrc = useAvatarSrc(user?.avatarUrl);

  if (!user) return <Navigate to="/login" replace />;

  const needsOnboarding = !user.platformGoal || !user.professionalRole || !user.roleDetail;
  const intended = (location.state as { from?: string } | null)?.from;
  const nextPath = needsOnboarding ? "/onboarding" : intended || "/dashboard";

  const handleContinue = () => {
    navigate(nextPath, { replace: true });
  };

  const handleSwitchAccount = async () => {
    setActionError("");
    try {
      await signOut();
      navigate("/login", { replace: true, state: { from: (location.state as { from?: string } | null)?.from || "/dashboard" } });
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Sign out failed. Check your connection and try again.");
    }
  };

  return (
    <div className="min-h-screen bg-ivory text-ink flex flex-col justify-between">
      <header className="border-b border-line bg-paper/80 backdrop-blur-md px-6 py-4">
        <div className="mx-auto flex max-w-3xl items-center justify-between">
          <Wordmark to="/" />
          <span className="text-[11px] font-semibold tracking-[0.18em] uppercase text-muted">
            Google Account Selected
          </span>
        </div>
      </header>

      <main className="mx-auto w-full max-w-xl flex-1 px-4 py-10 sm:px-6 flex items-center">
        <section
          aria-labelledby="continue-heading"
          className="w-full rounded-[6px] border border-line bg-paper p-6 shadow-paper sm:p-8 space-y-6"
        >
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-muted">
              Confirm &amp; Continue
            </p>
            <h1 id="continue-heading" className="mt-2 font-serif text-2xl font-semibold text-ink sm:text-3xl">
              Continue as {user.fullName || user.email}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              Review your selected Google account and security status before entering your workspace.
            </p>
          </div>

          {/* Selected Account Card */}
          <div className="flex items-center gap-4 rounded-lg border border-line bg-ivory p-4">
            {avatarSrc ? (
              <img
                src={avatarSrc}
                alt={user.fullName || "User avatar"}
                width={52}
                height={52}
                className="h-13 w-13 shrink-0 rounded-full border border-line object-cover"
              />
            ) : (
              <div className="grid h-13 w-13 shrink-0 place-items-center rounded-full border border-line bg-navy font-serif text-[17px] font-semibold text-ivory">
                {initialsOf(user.fullName || user.email)}
              </div>
            )}
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="truncate text-[15px] font-semibold text-ink">
                  {user.fullName || "LegalCase User"}
                </p>
                {user.rawRole && (
                  <span className="inline-flex items-center gap-1 rounded border border-brass/50 bg-paper px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wider text-navy">
                    <ShieldCheck className="h-3 w-3 text-brass" aria-hidden />
                    {user.rawRole}
                  </span>
                )}
              </div>
              <p className="truncate text-[13px] text-muted">{user.email}</p>
            </div>
            {user.emailVerified && (
              <CheckCircle2 className="h-5 w-5 shrink-0 text-success" aria-label="Verified email" />
            )}
          </div>

          {actionError && <p role="alert" className="rounded border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger">{actionError}</p>}

          {/* Verification Status */}
          <div className="space-y-2.5 rounded-lg border border-line bg-ivory/60 p-4 text-[13px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">
              Account Verification &amp; Security
            </p>
            <div className="flex flex-wrap items-center justify-between gap-2 py-1">
              <span className="flex items-center gap-2 text-ink">
                <MailCheck className="h-4 w-4 text-muted" aria-hidden />
                Email: <strong>{user.emailVerified ? "Verified" : "Pending verification"}</strong>
              </span>
              {!user.emailVerified && (
                <Link
                  to={`/verify-account?email=${encodeURIComponent(user.email)}`}
                  className="text-[12.5px] font-medium text-courtroom underline hover:text-courtroom-deep"
                >
                  Verify email code
                </Link>
              )}
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 py-1 border-t border-line/60">
              <span className="flex items-center gap-2 text-ink">
                <Phone className="h-4 w-4 text-muted" aria-hidden />
                Phone: <strong>{user.phone ? user.phone : "Not verified"}</strong>
              </span>
              <Link
                to="/verify-otp"
                className="text-[12.5px] font-medium text-courtroom underline hover:text-courtroom-deep"
              >
                {user.phone ? "Update phone" : "Verify phone OTP"}
              </Link>
            </div>
          </div>

          <p className="text-[12px] leading-relaxed text-muted">
            By continuing, you acknowledge our{" "}
            <Link to="/terms" className="font-medium text-courtroom underline hover:text-courtroom-deep">
              Terms of Service
            </Link>{" "}
            and{" "}
            <Link to="/privacy" className="font-medium text-courtroom underline hover:text-courtroom-deep">
              Privacy Policy
            </Link>
            .
          </p>

          <div className="flex flex-col-reverse gap-3 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
            <button
              type="button"
              onClick={() => void handleSwitchAccount()}
              disabled={busy}
              className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[4px] border border-line bg-paper px-4 py-2 text-[13px] font-medium text-ink transition hover:bg-ivory disabled:opacity-60"
            >
              <LogOut className="h-4 w-4" aria-hidden />
              Use another account
            </button>

            <button
              type="button"
              onClick={handleContinue}
              className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[4px] bg-navy px-5 py-2.5 text-[13.5px] font-semibold text-ivory shadow-xs transition hover:bg-navy/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass/50"
            >
              <span>{needsOnboarding ? "Continue to Setup" : "Continue to Dashboard"}</span>
              <ArrowRight className="h-4 w-4" aria-hidden />
            </button>
          </div>
        </section>
      </main>

      <footer className="border-t border-line py-4 text-center text-[11.5px] text-muted">
        LegalCase AI &middot; Bilingual Legal Intelligence Platform
      </footer>
    </div>
  );
}
