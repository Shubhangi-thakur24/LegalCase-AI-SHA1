import { useState, type FormEvent } from "react";
import { CheckCircle2, Lock, Shield, ShieldAlert, KeyRound, Unlock } from "lucide-react";
import { usePrivacyLock } from "@/hooks/usePrivacyLock";
import { Button } from "@/components/ui/Button";

export function PrivacyProtectionSettings() {
  const { enabled, lock, enable, disable, changePassword } = usePrivacyLock();
  const [mode, setMode] = useState<"idle" | "enable" | "change" | "disable">("idle");
  const [pass1, setPass1] = useState("");
  const [pass2, setPass2] = useState("");
  const [currentPass, setCurrentPass] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const resetForm = () => {
    setMode("idle");
    setPass1("");
    setPass2("");
    setCurrentPass("");
    setError(null);
  };

  const handleEnable = async (e: FormEvent) => {
    e.preventDefault();
    if (pass1.length < 4) {
      setError("Protection password must be at least 4 characters long.");
      return;
    }
    if (pass1 !== pass2) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await enable(pass1);
      setSuccess("Protection password enabled successfully.");
      resetForm();
    } catch (err) {
      setError((err as Error)?.message || "Failed to enable protection password.");
    } finally {
      setBusy(false);
    }
  };

  const handleChange = async (e: FormEvent) => {
    e.preventDefault();
    if (!currentPass) {
      setError("Please enter your current protection password.");
      return;
    }
    if (pass1.length < 4) {
      setError("New password must be at least 4 characters long.");
      return;
    }
    if (pass1 !== pass2) {
      setError("New passwords do not match.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await changePassword(currentPass, pass1);
      setSuccess("Protection password updated successfully.");
      resetForm();
    } catch (err) {
      setError((err as Error)?.message || "Failed to update protection password.");
    } finally {
      setBusy(false);
    }
  };

  const handleDisable = async (e: FormEvent) => {
    e.preventDefault();
    if (!currentPass) {
      setError("Please enter your current protection password to disable.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await disable(currentPass);
      setSuccess("Protection password has been disabled.");
      resetForm();
    } catch (err) {
      setError((err as Error)?.message || "Failed to disable protection password.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rounded border border-line bg-ivory p-5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded border border-line bg-paper text-navy">
            <Lock className="h-4 w-4" aria-hidden />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-[14px] font-semibold text-ink">
                Workspace Protection Password
              </h3>
              {enabled ? (
                <span className="inline-flex items-center gap-1 rounded bg-success/15 px-2 py-0.5 text-[11px] font-semibold text-success">
                  <CheckCircle2 className="h-3 w-3" />
                  Active & Protected
                </span>
              ) : (
                <span className="inline-flex items-center rounded bg-line px-2 py-0.5 text-[11px] font-medium text-muted">
                  Disabled
                </span>
              )}
            </div>
            <p className="mt-1 text-[12.5px] leading-relaxed text-muted">
              {enabled
                ? "Your cases, evidence files, and notes are secured behind a local privacy lock."
                : "Optionally require a privacy password to view case workspaces, documents, notes, and AI chats."}
            </p>
          </div>
        </div>

        {mode === "idle" && (
          <div className="flex items-center gap-2 shrink-0">
            {enabled ? (
              <>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={lock}
                  leadingIcon={<Lock className="h-3.5 w-3.5" />}
                  className="!bg-navy !text-ivory"
                >
                  Lock Now
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    resetForm();
                    setMode("change");
                  }}
                  leadingIcon={<KeyRound className="h-3.5 w-3.5" />}
                >
                  Change
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    resetForm();
                    setMode("disable");
                  }}
                  className="!text-danger hover:!bg-danger/10"
                >
                  Disable
                </Button>
              </>
            ) : (
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  resetForm();
                  setMode("enable");
                }}
                leadingIcon={<Shield className="h-3.5 w-3.5" />}
                className="!bg-navy !text-ivory"
              >
                Enable Password
              </Button>
            )}
          </div>
        )}
      </div>

      {success && (
        <div className="flex items-center gap-2 rounded border border-success/30 bg-success/10 px-3 py-2 text-[12.5px] font-medium text-success">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded border border-danger/30 bg-danger/10 px-3 py-2 text-[12.5px] font-medium text-danger">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Mode: Enable */}
      {mode === "enable" && (
        <form onSubmit={handleEnable} className="space-y-3 border-t border-line pt-4">
          <p className="text-[12.5px] font-medium text-ink">Set a Protection Password</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-[11px] font-semibold uppercase text-muted">
                New Password
              </label>
              <input
                type="password"
                required
                autoFocus
                value={pass1}
                onChange={(e) => setPass1(e.target.value)}
                placeholder="At least 4 characters…"
                className="mt-1 w-full rounded border border-line bg-paper px-3 py-1.5 text-[13px] text-ink outline-none focus:border-navy"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase text-muted">
                Confirm Password
              </label>
              <input
                type="password"
                required
                value={pass2}
                onChange={(e) => setPass2(e.target.value)}
                placeholder="Confirm password…"
                className="mt-1 w-full rounded border border-line bg-paper px-3 py-1.5 text-[13px] text-ink outline-none focus:border-navy"
              />
            </div>
          </div>
          <div className="flex items-center gap-2 pt-1">
            <Button type="submit" variant="primary" size="sm" loading={busy} className="!bg-navy !text-ivory">
              Save & Enable Protection
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={resetForm}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {/* Mode: Change */}
      {mode === "change" && (
        <form onSubmit={handleChange} className="space-y-3 border-t border-line pt-4">
          <p className="text-[12.5px] font-medium text-ink">Change Protection Password</p>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase text-muted">
                Current Password
              </label>
              <input
                type="password"
                required
                autoFocus
                value={currentPass}
                onChange={(e) => setCurrentPass(e.target.value)}
                placeholder="Current password…"
                className="mt-1 w-full rounded border border-line bg-paper px-3 py-1.5 text-[13px] text-ink outline-none focus:border-navy"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase text-muted">
                New Password
              </label>
              <input
                type="password"
                required
                value={pass1}
                onChange={(e) => setPass1(e.target.value)}
                placeholder="New password…"
                className="mt-1 w-full rounded border border-line bg-paper px-3 py-1.5 text-[13px] text-ink outline-none focus:border-navy"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase text-muted">
                Confirm New Password
              </label>
              <input
                type="password"
                required
                value={pass2}
                onChange={(e) => setPass2(e.target.value)}
                placeholder="Confirm new password…"
                className="mt-1 w-full rounded border border-line bg-paper px-3 py-1.5 text-[13px] text-ink outline-none focus:border-navy"
              />
            </div>
          </div>
          <div className="flex items-center gap-2 pt-1">
            <Button type="submit" variant="primary" size="sm" loading={busy} className="!bg-navy !text-ivory">
              Update Password
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={resetForm}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {/* Mode: Disable */}
      {mode === "disable" && (
        <form onSubmit={handleDisable} className="space-y-3 border-t border-line pt-4">
          <p className="text-[12.5px] font-medium text-danger">Disable Protection Password</p>
          <p className="text-[12px] text-muted">
            Enter your current protection password to turn off the privacy lock.
          </p>
          <div className="max-w-xs">
            <input
              type="password"
              required
              autoFocus
              value={currentPass}
              onChange={(e) => setCurrentPass(e.target.value)}
              placeholder="Enter current password…"
              className="mt-1 w-full rounded border border-line bg-paper px-3 py-1.5 text-[13px] text-ink outline-none focus:border-navy"
            />
          </div>
          <div className="flex items-center gap-2 pt-1">
            <Button type="submit" variant="destructive" size="sm" loading={busy} leadingIcon={<Unlock className="h-3.5 w-3.5" />}>
              Yes, Disable Protection
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={resetForm}>
              Cancel
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
