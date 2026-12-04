import React, { useState, useEffect, useRef, useCallback } from "react";
import { ChevronDown, Loader2, CheckCircle2, XCircle, type LucideIcon } from "lucide-react";
import { clsx } from "clsx";

export interface ReasoningStep {
  id: string;
  label: string;
  status: "pending" | "running" | "completed" | "failed";
  startedAt?: number;
  completedAt?: number;
  error?: string;
  details?: string;
}

export interface ReasoningStepsAccordionProps {
  steps: ReasoningStep[];
  isStreaming?: boolean;
  onToggle?: (expanded: boolean) => void;
  defaultExpanded?: boolean;
  className?: string;
}

const STATUS_ICONS: Record<ReasoningStep["status"], LucideIcon> = {
  pending: Loader2,
  running: Loader2,
  completed: CheckCircle2,
  failed: XCircle,
};

const STATUS_COLORS: Record<ReasoningStep["status"], string> = {
  pending: "text-slate-400 animate-spin motion-reduce:animate-none",
  running: "text-indigo-600 animate-spin motion-reduce:animate-none",
  completed: "text-emerald-600",
  failed: "text-red-600",
};

const STATUS_LABELS: Record<ReasoningStep["status"], string> = {
  pending: "Pending",
  running: "Running",
  completed: "Done",
  failed: "Failed",
};

export const ReasoningStepsAccordion: React.FC<ReasoningStepsAccordionProps> = ({
  steps,
  isStreaming = false,
  onToggle,
  defaultExpanded = false,
  className,
}) => {
  const [expanded, setExpanded] = useState(defaultExpanded);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const startTimeRef = useRef<number | null>(null);
  const intervalRef = useRef<number | null>(null);

  const completedCount = steps.filter((s) => s.status === "completed").length;
  const runningCount = steps.filter((s) => s.status === "running").length;
  const failedCount = steps.filter((s) => s.status === "failed").length;
  const totalCount = steps.length;

  useEffect(() => {
    if (isStreaming && steps.length > 0) {
      if (!startTimeRef.current) {
        startTimeRef.current = Date.now();
      }
      intervalRef.current = window.setInterval(() => {
        if (startTimeRef.current) {
          setElapsedSeconds(Math.floor((Date.now() - startTimeRef.current) / 1000));
        }
      }, 1000);
    } else {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
      if (!isStreaming && startTimeRef.current) {
        setElapsedSeconds(Math.floor((Date.now() - startTimeRef.current) / 1000));
      }
    }
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [isStreaming, steps]);

  const handleToggle = useCallback(() => {
    const next = !expanded;
    setExpanded(next);
    onToggle?.(next);
  }, [expanded, onToggle]);

  const formatDuration = (seconds: number) => {
    if (seconds < 60) return `${seconds}s`;
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}m ${secs}s`;
  };

  const headerText = `${totalCount} step${totalCount !== 1 ? "s" : ""} \u00b7 ${formatDuration(elapsedSeconds)}`;

  return (
    <div className={clsx("rounded-xl border border-slate-200 bg-white overflow-hidden", className)}>
      <button
        type="button"
        onClick={handleToggle}
        className={clsx(
          "w-full flex items-center justify-between gap-4 p-4 hover:bg-slate-50 transition-colors",
          expanded && "bg-slate-50"
        )}
        aria-expanded={expanded}
      >
        <div className="flex items-center gap-3">
          <ChevronDown
            className={clsx(
              "h-5 w-5 text-slate-500 transition-transform",
              expanded && "rotate-180"
            )}
            aria-hidden="true"
          />
          <span className="text-sm font-semibold text-slate-900">Research activity</span>
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-mono text-slate-600">
            {headerText}
          </span>
          {runningCount > 0 && (
            <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-medium text-indigo-700 animate-pulse">
              {runningCount} running
            </span>
          )}
          {failedCount > 0 && (
            <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700">
              {failedCount} failed
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-500">
          {completedCount > 0 && (
            <span className="flex items-center gap-1 text-emerald-600">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {completedCount} done
            </span>
          )}
        </div>
      </button>

      {expanded && (
        <div className="border-t border-slate-200 divide-y divide-slate-100 bg-slate-50/50">
          {steps.map((step, index) => {
            const Icon = STATUS_ICONS[step.status];
            const duration =
              step.startedAt && step.completedAt
                ? Math.floor((step.completedAt - step.startedAt) / 1000)
                : step.startedAt
                ? Math.floor((Date.now() - step.startedAt) / 1000)
                : null;

            return (
              <div
                key={step.id}
                className="flex items-start gap-3 px-4 py-3 transition-colors hover:bg-white"
              >
                <div className="flex-shrink-0 mt-0.5">
                  <Icon
                    className={clsx("h-5 w-5", STATUS_COLORS[step.status])}
                    aria-label={STATUS_LABELS[step.status]}
                  />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-slate-900">{step.label}</span>
                    {duration !== null && (
                      <span className="text-xs font-mono text-slate-500">
                        ({formatDuration(duration)})
                      </span>
                    )}
                    <span
                      className={clsx(
                        "rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase",
                        step.status === "pending" && "bg-slate-100 text-slate-500",
                        step.status === "running" && "bg-indigo-100 text-indigo-700",
                        step.status === "completed" && "bg-emerald-100 text-emerald-700",
                        step.status === "failed" && "bg-red-100 text-red-700"
                      )}
                    >
                      {STATUS_LABELS[step.status]}
                    </span>
                  </div>
                  {step.details && (
                    <p className="mt-1.5 text-sm text-slate-600">{step.details}</p>
                  )}
                  {step.error && (
                    <p className="mt-1.5 text-sm text-red-600 font-mono">{step.error}</p>
                  )}
                </div>
                <span className="flex-shrink-0 text-xs font-mono text-slate-400">#{index + 1}</span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export interface SSEStepEvent {
  type: "step_start" | "step_complete" | "step_error";
  stepId: string;
  label: string;
  timestamp: number;
  details?: string;
  error?: string;
}

export function useReasoningSteps(initialSteps: ReasoningStep[] = []) {
  const [steps, setSteps] = useState<ReasoningStep[]>(initialSteps);

  const handleEvent = useCallback((event: SSEStepEvent) => {
    setSteps((prev) => {
      const existingIndex = prev.findIndex((s) => s.id === event.stepId);
      const now = event.timestamp;

      switch (event.type) {
        case "step_start": {
          if (existingIndex >= 0) {
            const updated = [...prev];
            updated[existingIndex] = {
              ...updated[existingIndex],
              status: "running",
              startedAt: now,
            };
            return updated;
          }
          return [
            ...prev,
            {
              id: event.stepId,
              label: event.label,
              status: "running",
              startedAt: now,
              details: event.details,
            },
          ];
        }
        case "step_complete": {
          if (existingIndex >= 0) {
            const updated = [...prev];
            updated[existingIndex] = {
              ...updated[existingIndex],
              status: "completed",
              completedAt: now,
              details: event.details ?? updated[existingIndex].details,
            };
            return updated;
          }
          return [
            ...prev,
            {
              id: event.stepId,
              label: event.label,
              status: "completed",
              startedAt: now,
              completedAt: now,
              details: event.details,
            },
          ];
        }
        case "step_error": {
          if (existingIndex >= 0) {
            const updated = [...prev];
            updated[existingIndex] = {
              ...updated[existingIndex],
              status: "failed",
              completedAt: now,
              error: event.error,
            };
            return updated;
          }
          return [
            ...prev,
            {
              id: event.stepId,
              label: event.label,
              status: "failed",
              startedAt: now,
              completedAt: now,
              error: event.error,
            },
          ];
        }
        default:
          return prev;
      }
    });
  }, []);

  const reset = useCallback(() => {
    setSteps([]);
  }, []);

  const setStepsDirect = useCallback((newSteps: ReasoningStep[]) => {
    setSteps(newSteps);
  }, []);

  return { steps, handleEvent, reset, setSteps: setStepsDirect };
}
