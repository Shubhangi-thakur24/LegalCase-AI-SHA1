import { LockKeyhole, Server } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/utils/cn";

/** Tells the visitor, plainly, where their account lives. */
export function AuthModeBadge({ className, compact = false }: { className?: string; compact?: boolean }) {
  const { providerMode } = useAuth();
  const local = providerMode === "local";

  if (compact) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 border px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.14em]",
          local ? "border-brass/45 bg-ivory text-walnut" : "border-navy/25 bg-paper text-navy",
          className
        )}
      >
        {local ? <LockKeyhole className="h-3 w-3" aria-hidden /> : <Server className="h-3 w-3" aria-hidden />}
        {local ? "Local secure mode" : "Connected to API"}
      </span>
    );
  }

  return (
    <div className={cn("flex items-start gap-3 rounded-[3px] border border-line bg-ivory px-4 py-3.5", className)}>
      {local ? (
        <LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-walnut" aria-hidden />
      ) : (
        <Server className="mt-0.5 h-4 w-4 shrink-0 text-navy" aria-hidden />
      )}
      <p className="text-[12.5px] leading-relaxed text-muted">
        {local ? (
          <>
            <span className="font-semibold text-ink">Local secure mode.</span> Accounts are created and checked on this
            device only. Passwords are salted and hashed with PBKDF2-SHA256 and never leave your browser. Connect the
            LegalCase API to move to shared accounts.
          </>
        ) : (
          <>
            <span className="font-semibold text-ink">Connected to the LegalCase API.</span> Sign-in uses short-lived
            access tokens renewed by a secure, httpOnly refresh cookie.
          </>
        )}
      </p>
    </div>
  );
}
