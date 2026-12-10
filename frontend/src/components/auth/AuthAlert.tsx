import { AnimatePresence, motion } from "framer-motion";
import { CircleAlert, CircleCheck, Info, TriangleAlert } from "lucide-react";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";

type Tone = "error" | "success" | "info" | "warning";

const TONES: Record<Tone, { wrap: string; icon: string; title: string; Icon: typeof Info }> = {
  error: {
    wrap: "border-danger/35 bg-danger-soft",
    icon: "text-danger",
    title: "text-danger",
    Icon: CircleAlert,
  },
  success: {
    wrap: "border-success/35 bg-success-soft",
    icon: "text-success",
    title: "text-success",
    Icon: CircleCheck,
  },
  info: {
    wrap: "border-navy/25 bg-indigo-soft",
    icon: "text-indigo-ai",
    title: "text-indigo-ai",
    Icon: Info,
  },
  warning: {
    wrap: "border-warning/35 bg-warning-soft",
    icon: "text-warning",
    title: "text-warning",
    Icon: TriangleAlert,
  },
};

export interface AuthAlertProps {
  tone?: Tone;
  title?: string;
  children?: React.ReactNode;
  /** Optional actions rendered underneath the message. */
  action?: React.ReactNode;
  className?: string;
  id?: string;
  /** Set false to keep the alert mounted but visually hidden. */
  show?: boolean;
}

/** Inline feedback banner used for submit results and page-level notices. */
export function AuthAlert({
  tone = "error",
  title,
  children,
  action,
  className,
  id,
  show = true,
}: AuthAlertProps) {
  const t = TONES[tone];
  return (
    <AnimatePresence initial={false}>
      {show && (title || children) && (
        <motion.div
          id={id}
          role={tone === "error" ? "alert" : "status"}
          initial={{ opacity: 0, height: 0, marginTop: 0 }}
          animate={{ opacity: 1, height: "auto", marginTop: 20 }}
          exit={{ opacity: 0, height: 0, marginTop: 0 }}
          transition={{ duration: 0.45, ease: EASE }}
          className={cn("overflow-hidden", className)}
        >
          <div className={cn("flex gap-3 rounded-[3px] border px-4 py-3.5", t.wrap)}>
            <t.Icon className={cn("mt-px h-4 w-4 shrink-0", t.icon)} aria-hidden />
            <div className="min-w-0 flex-1">
              {title && <p className={cn("text-[13.5px] font-bold tracking-[0.01em]", t.title)}>{title}</p>}
              {children && (
                <div className={cn("break-words text-[13.5px] leading-relaxed text-ink/85 [overflow-wrap:anywhere]", title && "mt-1")}>{children}</div>
              )}
              {action && <div className="mt-2.5">{action}</div>}
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
