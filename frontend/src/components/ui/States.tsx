import { useEffect, useState, type ReactNode } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { CircleAlert, Inbox, RefreshCw, Unplug } from "lucide-react";
import { notConnectedError, type FailureKind, type UserFacingError } from "@/api/client";
import type { Resource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { EASE, EASE_IN, MOTION_DURATIONS } from "./Motion";
import { Button, ButtonLink } from "./Button";
import { AnimatedWorkingIcon, type WorkingIconVariant } from "./AnimatedWorkingIcon";
export { AnimatedWorkingIcon, WorkingIndicator, type WorkingIconVariant, type WorkingIconSize } from "./AnimatedWorkingIcon";

/* ------------------------------------------------------------ loading */

export function LoadingState({
  label = "Loading",
  detail,
  compact = false,
  variant = "service",
  className,
}: {
  label?: string;
  detail?: string;
  compact?: boolean;
  variant?: WorkingIconVariant;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const isSlow = seconds >= 3;

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex flex-col items-center justify-center text-center gap-3",
        compact ? "py-4" : "py-10",
        className
      )}
    >
      <AnimatedWorkingIcon variant={variant} size={compact ? "sm" : "md"} label={label} />
      <div className="max-w-md">
        <p className="font-serif text-[15px] italic text-ink">{label}…</p>
        {detail && <p className="mt-1 text-[12px] text-muted">{detail}</p>}
        {isSlow && (
          <motion.p
            aria-live="off"
            initial={reduce ? false : { opacity: 0, y: 3 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-2 inline-flex items-center gap-1.5 text-[11.5px] italic text-amber-800"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-brass animate-ping" aria-hidden />
            Service is processing ({seconds}s) · Still working on your request…
          </motion.p>
        )}
      </div>
      <div className="h-px w-28 overflow-hidden bg-line" aria-hidden>
        <motion.div
          className="h-full w-1/3 bg-brass"
          animate={reduce ? undefined : { x: ["-100%", "300%"] }}
          transition={{ duration: 1.4, ease: EASE, repeat: Infinity }}
        />
      </div>
    </div>
  );
}

/* -------------------------------------------------------------- empty */

export function EmptyState({
  title,
  description,
  action,
  icon,
  compact = false,
  className,
}: {
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
  compact?: boolean;
  className?: string;
}) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduce ? 0 : MOTION_DURATIONS.micro, ease: EASE }}
      className={cn("rounded-[6px] border border-dashed border-line bg-paper/60 text-center", compact ? "px-5 py-8" : "px-6 py-12", className)}
    >
      <span className="mx-auto grid h-9 w-9 place-items-center border border-line bg-paper text-brass" aria-hidden>
        {icon ?? <Inbox className="h-4 w-4" />}
      </span>
      <p className="mt-3 font-serif text-[1.3rem] text-ink">{title}</p>
      {description && <p className="mx-auto mt-1.5 max-w-md text-[13.5px] leading-relaxed text-muted">{description}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </motion.div>
  );
}

/* -------------------------------------------------------------- error */

const TONE: Record<FailureKind, { wrap: string; icon: string }> = {
  not_connected: { wrap: "border-brass/45 bg-ivory", icon: "border-brass/50 bg-paper text-walnut" },
  unauthorized: { wrap: "border-warning/40 bg-warning-soft", icon: "border-warning/40 bg-paper text-warning" },
  forbidden: { wrap: "border-warning/40 bg-warning-soft", icon: "border-warning/40 bg-paper text-warning" },
  rate_limited: { wrap: "border-warning/40 bg-warning-soft", icon: "border-warning/40 bg-paper text-warning" },
  timeout: { wrap: "border-warning/40 bg-warning-soft", icon: "border-warning/40 bg-paper text-warning" },
  network: { wrap: "border-danger/35 bg-danger-soft", icon: "border-danger/40 bg-paper text-danger" },
  server: { wrap: "border-danger/35 bg-danger-soft", icon: "border-danger/40 bg-paper text-danger" },
  processing: { wrap: "border-danger/35 bg-danger-soft", icon: "border-danger/40 bg-paper text-danger" },
  unknown: { wrap: "border-danger/35 bg-danger-soft", icon: "border-danger/40 bg-paper text-danger" },
  not_found: { wrap: "border-line bg-paper", icon: "border-line bg-ivory text-muted" },
  validation: { wrap: "border-line bg-paper", icon: "border-line bg-ivory text-muted" },
  cancelled: { wrap: "border-line bg-paper", icon: "border-line bg-ivory text-muted" },
};

export function ErrorState({
  error,
  onRetry,
  compact = false,
  extra,
  className,
}: {
  error: UserFacingError;
  onRetry?: () => void;
  compact?: boolean;
  extra?: ReactNode;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const notConnected = error.kind === "not_connected";
  const tone = TONE[error.kind];
  const Icon = notConnected ? Unplug : CircleAlert;
  return (
    <motion.div
      role={notConnected ? "status" : "alert"}
      initial={reduce ? false : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduce ? 0 : MOTION_DURATIONS.micro, ease: EASE }}
      className={cn("rounded-[4px] border", compact ? "p-4" : "p-5 sm:p-6", tone.wrap, className)}
    >
      <div className="flex gap-4">
        <span className={cn("grid h-10 w-10 shrink-0 place-items-center border", tone.icon)} aria-hidden>
          <Icon className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-serif text-[1.2rem] leading-snug text-ink">{error.title}</p>
          {error.detail && <p className="mt-1.5 text-[13.5px] leading-relaxed text-muted">{error.detail}</p>}
          {notConnected && (
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">
              Try again from a connected LegalCase workspace, or return to the previous page.
            </p>
          )}
          {(onRetry && error.retryable) || error.kind === "unauthorized" || extra ? (
            <div className="mt-4 flex flex-wrap gap-3">
              {onRetry && error.retryable && (
                <Button size="sm" variant="secondary" onClick={onRetry} leadingIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden />}>
                  Try again
                </Button>
              )}
              {error.kind === "unauthorized" && (
                <ButtonLink size="sm" to="/login">
                  Sign in
                </ButtonLink>
              )}
              {extra}
            </div>
          ) : null}
        </div>
      </div>
    </motion.div>
  );
}

export function NotConnectedState({ compact = false, className }: { compact?: boolean; className?: string }) {
  return <ErrorState error={notConnectedError()} compact={compact} className={className} />;
}

/** One-line "coming from API" marker for secondary sections when the service is absent. */
export function PendingApi({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p role="status" className={cn("border-l-2 border-brass/50 py-1 pl-3 text-[12.5px] leading-relaxed text-muted", className)}>
      {children} <span className="font-semibold text-walnut">Waiting for the case service.</span>
    </p>
  );
}

/* ------------------------------------------------------------- notice */

export function InlineNotice({
  tone = "info",
  children,
  className,
  action,
}: {
  tone?: "info" | "warning" | "ai" | "success";
  children: ReactNode;
  className?: string;
  action?: ReactNode;
}) {
  const border = { info: "border-line", warning: "border-warning/60", ai: "border-indigo-ai/50", success: "border-success/60" }[tone];
  return (
    <div className={cn("flex flex-wrap items-center justify-between gap-3 border-l-2 py-1 pl-4 text-[13px] leading-relaxed text-muted", border, className)}>
      <div>{children}</div>
      {action}
    </div>
  );
}

/* ----------------------------------------------------------- boundary */

interface BoundaryProps<T> {
  resource: Resource<T> & { reload: () => void };
  children: (data: T) => ReactNode;
  loadingLabel?: string;
  loadingDetail?: string;
  loadingVariant?: WorkingIconVariant;
  loading?: ReactNode;
  isEmpty?: (data: T) => boolean;
  empty?: ReactNode;
  idle?: ReactNode;
  notFound?: ReactNode;
  forbidden?: ReactNode;
  unauthorized?: ReactNode;
  notConnected?: ReactNode;
  compact?: boolean;
}

/** Renders the right state for a resource so pages never re-implement it. */
export function ResourceBoundary<T>({
  resource,
  children,
  loadingLabel,
  loadingDetail,
  loadingVariant,
  loading,
  isEmpty,
  empty,
  idle,
  notFound,
  forbidden,
  unauthorized,
  notConnected,
  compact,
}: BoundaryProps<T>) {
  const reduce = useReducedMotion();
  let stateKey = "ready";
  let content: ReactNode;

  if (resource.status === "idle") {
    stateKey = "idle";
    content = idle ?? null;
  } else if (resource.status === "loading" && resource.data === undefined) {
    stateKey = "loading";
    content = loading ?? <LoadingState label={loadingLabel} detail={loadingDetail} variant={loadingVariant} compact={compact} />;
  } else if (resource.status === "error") {
    stateKey = `error-${resource.error.kind}`;
    if (resource.error.kind === "not_found" && notFound) content = notFound;
    else if (resource.error.kind === "forbidden" && forbidden) content = forbidden;
    else if (resource.error.kind === "unauthorized" && unauthorized) content = unauthorized;
    else if (resource.error.kind === "not_connected" && notConnected) content = notConnected;
    else content = <ErrorState error={resource.error} onRetry={resource.reload} compact={compact} />;
  } else {
    const data = resource.data as T;
    if (isEmpty?.(data)) {
      stateKey = "empty";
      content = empty ?? <EmptyState compact={compact} title="Nothing here yet" />;
    } else {
      content = children(data);
    }
  }

  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={stateKey}
        initial={reduce ? false : { opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={reduce ? undefined : { opacity: 0, transition: { duration: 0.14, ease: EASE_IN } }}
        transition={{ duration: reduce ? 0 : MOTION_DURATIONS.micro, ease: EASE }}
      >
        {content}
      </motion.div>
    </AnimatePresence>
  );
}
