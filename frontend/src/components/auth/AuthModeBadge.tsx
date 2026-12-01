import { LockKeyhole } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/utils/cn";

/** Shown only when running in browser-only local mode without a backend service. */
export function AuthModeBadge({ className, compact = false }: { className?: string; compact?: boolean }) {
  const { providerMode } = useAuth();
  if (providerMode !== "local") return null;

  if (compact) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-[3px] border border-brass/45 bg-ivory px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-walnut",
          className
        )}
      >
        <LockKeyhole className="h-3 w-3" aria-hidden />
        Local secure mode
      </span>
    );
  }

  return (
    <div className={cn("flex items-start gap-3 rounded-[4px] border border-line bg-ivory px-4 py-3.5", className)}>
      <LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-walnut" aria-hidden />
      <p className="text-[12.5px] leading-relaxed text-muted">
        <span className="font-semibold text-ink">Local secure mode.</span> Accounts are created and checked on this
        device only. Passwords are salted and hashed with PBKDF2-SHA256 and never leave your browser.
      </p>
    </div>
  );
}
