import { useState, type FormEvent } from "react";
import { Eye, EyeOff, Lock, LogOut, ShieldCheck } from "lucide-react";
import { usePrivacyLock } from "@/hooks/usePrivacyLock";
import { useAuth } from "@/hooks/useAuth";
import { Button } from "@/components/ui/Button";

export function PrivacyLockModal() {
  const { enabled, isLocked, unlock } = usePrivacyLock();
  const { signOut, user } = useAuth();
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!enabled || !isLocked) {
    return null;
  }

  const handleUnlock = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!password.trim()) {
      setError("Please enter your protection password.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const ok = await unlock(password);
      if (!ok) {
        setError("Incorrect protection password. Please try again.");
      } else {
        setPassword("");
      }
    } catch {
      setError("Unable to verify password. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleSignOut = async () => {
    await signOut();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Privacy Lock"
      className="fixed inset-0 z-[9999] flex items-center justify-center bg-navy/95 backdrop-blur-xl p-4 text-ivory"
    >
      <div className="relative w-full max-w-md rounded-lg border border-brass/30 bg-paper p-6 sm:p-8 text-ink shadow-2xl">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-navy/10 text-brass">
          <Lock className="h-7 w-7 text-brass" aria-hidden />
        </div>

        <div className="mt-4 text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brass/10 px-2.5 py-0.5 text-[11px] font-semibold text-brass">
            <ShieldCheck className="h-3 w-3" />
            PROTECTED WORKSPACE
          </span>
          <h2 className="mt-2 font-serif text-2xl font-semibold text-ink">
            Workspace Locked
          </h2>
          <p className="mt-1.5 text-[13px] text-muted">
            Confidential case materials, documents, and client notes are securely masked. Enter your protection password to resume.
          </p>
        </div>

        <form onSubmit={handleUnlock} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="privacy-lock-pass"
              className="block text-[11px] font-semibold uppercase tracking-wider text-muted"
            >
              Protection Password
            </label>
            <div className="relative mt-1.5">
              <input
                id="privacy-lock-pass"
                type={showPassword ? "text" : "password"}
                autoFocus
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (error) setError(null);
                }}
                placeholder="Enter password…"
                className="w-full rounded-md border border-line bg-ivory px-3.5 py-2.5 pr-10 text-[14px] text-ink outline-none transition-colors focus:border-navy"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute inset-y-0 right-0 flex items-center pr-3 text-muted hover:text-ink"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {error && (
              <p className="mt-1.5 text-[12px] font-medium text-danger">{error}</p>
            )}
          </div>

          <Button
            type="submit"
            variant="primary"
            fullWidth
            loading={busy}
            className="!bg-navy !text-ivory hover:!bg-navy/90"
          >
            Unlock Workspace
          </Button>

          <div className="flex items-center justify-between pt-2 text-[12px] text-muted">
            <span>Signed in as <strong className="font-medium text-ink">{user?.email ?? "User"}</strong></span>
            <button
              type="button"
              onClick={handleSignOut}
              className="flex items-center gap-1 font-semibold text-danger hover:underline"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
