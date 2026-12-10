import { useEffect, useRef, useState } from "react";
import { Download, FileJson, X } from "lucide-react";
import { analysisApi } from "@/api/analysis";
import { describeError, type UserFacingError } from "@/api/client";
import { ApiError } from "@/services/apiClient";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { ErrorState, InlineNotice } from "@/components/ui/States";
import { createAnalysisExportBlob } from "@/utils/caseExport";

type ExportState = "idle" | "loading" | "success";

export default function CaseExportPage() {
  const caseRecord = useCase();
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<ExportState>("idle");
  const [error, setError] = useState<UserFacingError | null>(null);
  const dialogRef = useRef<HTMLElement>(null);
  const prepareButtonRef = useRef<HTMLButtonElement>(null);
  const downloadButtonRef = useRef<HTMLButtonElement>(null);
  const dialogWasOpen = useRef(false);

  useEffect(() => {
    if (open) {
      downloadButtonRef.current?.focus();
      dialogWasOpen.current = true;
    } else if (dialogWasOpen.current) {
      prepareButtonRef.current?.focus();
      dialogWasOpen.current = false;
    }
  }, [open]);

  const exportAnalysis = async () => {
    setState("loading");
    setError(null);
    try {
      const report = await analysisApi.get(caseRecord.id);
      const blob = createAnalysisExportBlob(caseRecord, report);
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = `${caseRecord.id}-analysis.json`;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
      setState("success");
    } catch (cause) {
      setState("idle");
      setError(
        cause instanceof Error && !(cause instanceof ApiError)
          ? {
              kind: "unknown",
              title: "Export could not be prepared",
              detail: cause.message,
              retryable: true,
              fieldErrors: {},
            }
          : describeError(cause, "the case analysis export")
      );
    }
  };

  const closeDialog = () => {
    if (state === "loading") return;
    setOpen(false);
    setState("idle");
    setError(null);
  };

  return (
    <div>
      <PageHeader
        eyebrow="Case export"
        title="Export available case material."
        description="The application provides a case-scoped analysis report with source references. No general case archive or PDF export endpoint is available."
      />

      <section aria-labelledby="available-export" className="mt-7">
        <h2 id="available-export" className="font-serif text-[1.3rem] text-ink">Available export</h2>
        <div className="mt-4 flex items-start gap-4 border border-line bg-paper p-5">
          <FileJson className="mt-1 h-5 w-5 shrink-0 text-brass" aria-hidden />
          <div>
            <h3 className="text-[13.5px] font-semibold text-ink">Completed case analysis · JSON</h3>
            <p className="mt-1 text-[12.5px] leading-relaxed text-muted">
              Uses the existing authorized case-analysis report and includes its returned evidence and citation
              references. An export is only downloaded after the report is fetched and verified for this case.
            </p>
            <Button ref={prepareButtonRef} type="button" size="sm" className="mt-4" onClick={() => setOpen(true)}>
              Prepare export
            </Button>
          </div>
        </div>
      </section>

      {error && !open && <ErrorState error={error} onRetry={() => void exportAnalysis()} className="mt-5" />}
      {state === "success" && !open && (
        <InlineNotice tone="success" className="mt-5">The analysis JSON download was prepared by your browser.</InlineNotice>
      )}

      {open && (
        <div className="lc-backdrop fixed inset-0 z-[80] grid place-items-center bg-walnut-deep/45 px-4 py-6">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="export-dialog-title"
            aria-describedby="export-dialog-description"
            ref={dialogRef}
            tabIndex={-1}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                closeDialog();
                return;
              }
              if (event.key !== "Tab") return;
              const focusable = dialogRef.current?.querySelectorAll<HTMLElement>(
                'button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex="-1"])'
              );
              if (!focusable?.length) {
                event.preventDefault();
                dialogRef.current?.focus();
                return;
              }
              const first = focusable[0];
              const last = focusable[focusable.length - 1];
              if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
              } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
              }
            }}
            className="max-h-[calc(100dvh-3rem)] w-full max-w-lg overflow-y-auto border border-line bg-paper p-5 shadow-paper-lg outline-none sm:p-7"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="eyebrow">Export options</p>
                <h2 id="export-dialog-title" className="mt-2 font-serif text-[1.5rem] text-ink">Case analysis JSON</h2>
              </div>
              <Button type="button" variant="ghost" size="sm" iconOnly aria-label="Close export dialog" disabled={state === "loading"} onClick={closeDialog}>
                <X className="h-4 w-4" aria-hidden />
              </Button>
            </div>
            <p id="export-dialog-description" className="mt-3 text-[13px] leading-relaxed text-muted">
              The case record and latest analysis, including the citations and source references returned by the report
              service, will be downloaded as JSON.
            </p>
            {error && <ErrorState error={error} compact className="mt-4" onRetry={() => void exportAnalysis()} />}
            {state === "success" && (
              <InlineNotice tone="success" className="mt-4">The analysis JSON download was prepared by your browser.</InlineNotice>
            )}
            <div className="mt-6 flex flex-wrap justify-end gap-3">
              <Button type="button" variant="secondary" disabled={state === "loading"} onClick={closeDialog}>Close</Button>
              <Button ref={downloadButtonRef} type="button" loading={state === "loading"} onClick={() => void exportAnalysis()} leadingIcon={<Download className="h-3.5 w-3.5" aria-hidden />}>
                {state === "loading" ? "Fetching report…" : "Download JSON"}
              </Button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
