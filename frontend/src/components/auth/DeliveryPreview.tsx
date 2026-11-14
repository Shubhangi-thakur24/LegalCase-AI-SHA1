import { useState } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { Check, Copy, ExternalLink, MailOpen } from "lucide-react";
import type { DeliveryPreview } from "@/services/authService";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";

interface DeliveryPreviewPanelProps {
  delivery: DeliveryPreview;
  kind: "verification" | "reset";
  className?: string;
}

/**
 * Shows a one-time code or link that would normally be e-mailed.
 * Rendered only in local secure mode, and always labelled as such.
 */
export function DeliveryPreviewPanel({ delivery, kind, className }: DeliveryPreviewPanelProps) {
  const reduce = useReducedMotion();
  const [copied, setCopied] = useState<"code" | "link" | null>(null);
  const absoluteLink = delivery.link ? `${window.location.origin}${delivery.link}` : null;
  const validUntil = new Date(delivery.expiresAt).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });

  const copy = async (value: string, which: "code" | "link") => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(which);
      window.setTimeout(() => setCopied(null), 1800);
    } catch {
      setCopied(null);
    }
  };

  return (
    <motion.section
      aria-label="Local delivery preview"
      initial={reduce ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: EASE }}
      className={cn("rounded-[4px] border border-brass/45 bg-ivory p-5", className)}
    >
      <div className="flex items-start gap-3">
        <MailOpen className="mt-0.5 h-4 w-4 shrink-0 text-walnut" aria-hidden />
        <div>
          <p className="text-[10.5px] font-semibold uppercase tracking-[0.18em] text-brass">Local delivery preview</p>
          <p className="mt-1 text-[13px] leading-relaxed text-muted">
            No e-mail service is connected in local secure mode, so the{" "}
            {kind === "verification" ? "verification code" : "reset link"} that would have been e-mailed to you is
            shown here instead.
          </p>
        </div>
      </div>

      {delivery.code && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border border-line bg-paper px-4 py-3.5">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Verification code</p>
            <p
              className="mt-1 font-serif text-[2.1rem] leading-none tracking-[0.32em] text-ink"
              aria-label={`Verification code ${delivery.code.split("").join(" ")}`}
            >
              {delivery.code}
            </p>
          </div>
          <button
            type="button"
            onClick={() => copy(delivery.code as string, "code")}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-[3px] border border-line bg-paper px-3 py-2 text-[12px] font-semibold text-ink transition-colors duration-300 hover:border-brass hover:bg-ivory"
          >
            {copied === "code" ? <Check className="h-3.5 w-3.5 text-success" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
            {copied === "code" ? "Copied" : "Copy code"}
          </button>
        </div>
      )}

      {delivery.link && absoluteLink && (
        <div className="mt-4 border border-line bg-paper px-4 py-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">
            {kind === "verification" ? "Verification link" : "Password reset link"}
          </p>
          <p className="mt-1.5 break-all font-sans text-[12px] leading-relaxed text-ink/80">{absoluteLink}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link
              to={delivery.link}
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-[3px] bg-navy px-3.5 py-2 text-[12px] font-semibold text-ivory transition-colors duration-300 hover:bg-navy-deep"
            >
              <ExternalLink className="h-3.5 w-3.5" aria-hidden />
              Open link
            </Link>
            <button
              type="button"
              onClick={() => copy(absoluteLink, "link")}
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-[3px] border border-line bg-paper px-3 py-2 text-[12px] font-semibold text-ink transition-colors duration-300 hover:border-brass hover:bg-ivory"
            >
              {copied === "link" ? <Check className="h-3.5 w-3.5 text-success" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
              {copied === "link" ? "Copied" : "Copy link"}
            </button>
          </div>
        </div>
      )}

      <p className="mt-3 text-[11.5px] text-muted">Valid until {validUntil} · single use.</p>
    </motion.section>
  );
}
