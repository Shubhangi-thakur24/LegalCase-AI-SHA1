import { useCallback, useEffect, useMemo, useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, Clock, Play, RefreshCw, ShieldCheck, AlertOctagon } from "lucide-react";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/States";
import { WorkingIndicator } from "@/components/ui/States";
import { cn } from "@/utils/cn";
import { qaApi } from "@/api/qa";
import { legalSourcesApi } from "@/api/legalSources";
import type { QACheckResult, QARunResponse, QAStatus } from "@/api/types";

const STATUS_META: Record<QAStatus, { icon: typeof CheckCircle2; tone: string; label: string }> = {
  passed: { icon: CheckCircle2, tone: "text-emerald-600", label: "Passed" },
  failed: { icon: XCircle, tone: "text-rose-600", label: "Failed" },
  warning: { icon: AlertTriangle, tone: "text-amber-600", label: "Warning" },
  running: { icon: Clock, tone: "text-sky-600", label: "Running" },
  not_run: { icon: Clock, tone: "text-muted", label: "Not run" },
  not_configured: { icon: AlertTriangle, tone: "text-muted", label: "Not configured" },
  needs_review: { icon: AlertOctagon, tone: "text-amber-600", label: "Needs review" },
  blocked: { icon: XCircle, tone: "text-rose-600", label: "Blocked" },
  unknown: { icon: AlertTriangle, tone: "text-muted", label: "Unknown" },
};

function StatusBadge({ status }: { status: QAStatus }) {
  const meta = STATUS_META[status];
  const Icon = meta.icon;
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-[12px] font-medium", meta.tone)}>
      <Icon className="h-3.5 w-3.5" aria-hidden />
      {meta.label}
    </span>
  );
}

export default function QADashboardPage() {
  const [data, setData] = useState<QARunResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sources, setSources] = useState<any[]>([]);
  const [sourcesLoading, setSourcesLoading] = useState(true);

  const fetchStatus = useCallback(async () => {
    try {
      setError(null);
      const res = await qaApi.getStatus();
      setData(res);
      try {
        const srcRes = await legalSourcesApi.list();
        setSources(srcRes.sources || []);
      } catch {
        setSources([]);
      }
    } catch (e: any) {
      setError(e?.message ?? "Failed to load QA status");
    } finally {
      setLoading(false);
      setSourcesLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchStatus();
  }, [fetchStatus]);

  const runAll = useCallback(async () => {
    setRunning(true);
    try {
      const res = await qaApi.run();
      setData(res);
    } catch (e: any) {
      setError(e?.message ?? "Failed to run QA checks");
    } finally {
      setRunning(false);
    }
  }, []);

  const rerun = useCallback(async (checkId: string) => {
    try {
      const res = await qaApi.rerunCheck(checkId);
      setData(res);
    } catch (e: any) {
      setError(e?.message ?? "Failed to rerun check");
    }
  }, []);

  const grouped = useMemo(() => {
    const groups: Record<string, QACheckResult[]> = {};
    for (const check of data?.checks ?? []) {
      groups[check.category] = groups[check.category] || [];
      groups[check.category].push(check);
    }
    return groups;
  }, [data]);

  const summary = data?.summary;

  if (loading) {
    return (
      <ContentContainer>
        <PageHeader eyebrow="QA" title="Pre-deployment QA" description="Quality gates and release readiness" />
        <LoadingState label="Loading QA status" />
      </ContentContainer>
    );
  }

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="QA"
        title="Pre-deployment QA dashboard"
        description="Evaluate application readiness before deployment. Failed mandatory checks block release."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => void fetchStatus()} disabled={running}>
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </Button>
            <Button variant="primary" size="sm" onClick={() => void runAll()} disabled={running} loading={running}>
              <Play className="h-3.5 w-3.5" /> {running ? "Running..." : "Run all checks"}
            </Button>
          </div>
        }
      />

      {error && (
        <div className="mt-4 rounded border border-rose-200 bg-rose-50 p-3 text-[13px] text-rose-700">{error}</div>
      )}

      {summary && (
        <div className="mt-6 grid gap-4 md:grid-cols-4">
          <div className="border border-line bg-paper p-4">
            <div className="flex items-center justify-between">
              <p className="text-[12px] uppercase tracking-wide text-muted">Release readiness</p>
              <ShieldCheck className={cn("h-4 w-4", summary.releaseReady ? "text-emerald-600" : "text-rose-600")} />
            </div>
            <p className="mt-2 font-serif text-[1.4rem] text-ink">{summary.releaseReady ? "PASS" : "BLOCKED"}</p>
            {data?.releaseGateReason && <p className="mt-1 text-[12px] text-muted">{data.releaseGateReason}</p>}
          </div>
          <div className="border border-line bg-paper p-4">
            <p className="text-[12px] uppercase tracking-wide text-muted">Passed / Failed</p>
            <p className="mt-2 text-[1.4rem] text-ink">{summary.passed} / {summary.failed}</p>
            <p className="mt-1 text-[12px] text-muted">Total {summary.totalChecks} checks</p>
          </div>
          <div className="border border-line bg-paper p-4">
            <p className="text-[12px] uppercase tracking-wide text-muted">Mandatory failed</p>
            <p className={cn("mt-2 text-[1.4rem]", summary.mandatoryFailed > 0 ? "text-rose-600" : "text-ink")}>{summary.mandatoryFailed}</p>
            <p className="mt-1 text-[12px] text-muted">Must pass for release</p>
          </div>
          <div className="border border-line bg-paper p-4">
            <p className="text-[12px] uppercase tracking-wide text-muted">Needs review / Not configured</p>
            <p className="mt-2 text-[1.4rem] text-ink">{summary.needsReview} / {summary.notConfigured}</p>
            <p className="mt-1 text-[12px] text-muted">Require attention</p>
          </div>
        </div>
      )}

      <div className="mt-8 space-y-6">
        {Object.entries(grouped).map(([category, checks]) => (
          <section key={category} className="border border-line bg-paper">
            <header className="border-b border-line px-5 py-3">
              <h2 className="font-serif text-[1.1rem] capitalize text-ink">{category.replace(/_/g, " ")}</h2>
            </header>
            <div className="divide-y divide-line">
              {checks.map((check) => (
                <div key={check.id} className="flex flex-col gap-2 px-5 py-4 md:flex-row md:items-start md:justify-between">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <p className="text-[14px] font-medium text-ink">{check.name}</p>
                      {check.mandatory && (
                        <span className="rounded-full bg-rose-50 px-2 py-0.5 text-[10px] uppercase tracking-wide text-rose-700">Mandatory</span>
                      )}
                    </div>
                    {check.message && <p className="mt-1 text-[13px] text-ink/80">{check.message}</p>}
                    {check.details && <p className="mt-1 whitespace-pre-wrap text-[12px] text-muted">{check.details}</p>}
                    {check.remediation && (
                      <p className="mt-2 text-[12px] text-amber-700"><span className="font-medium">Remediation:</span> {check.remediation}</p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-muted">
                      {check.timestamp && <span>Last run: {new Date(check.timestamp).toLocaleString()}</span>}
                      {typeof check.durationMs === "number" && <span>Duration: {check.durationMs}ms</span>}
                      {check.command && <span>Command: {check.command}</span>}
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={check.status} />
                    {check.canRerun && check.status !== "running" && (
                      <Button variant="ghost" size="sm" onClick={() => void rerun(check.id)}>
                        <RefreshCw className="h-3.5 w-3.5" /> Rerun
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
        ))}
      </div>
    <section className="mt-8">
      <h2 className="text-lg font-semibold mb-3">Legal Sources</h2>
      {sourcesLoading && <WorkingIndicator label="Loading sources" />}
      {!sourcesLoading && sources.length === 0 && <p className="text-sm text-muted">No sources registered.</p>}
      {!sourcesLoading && sources.length > 0 && (
        <ul className="space-y-2">
          {sources.map((src: any) => (
            <li key={src.sourceId} className="flex items-center justify-between border rounded p-3">
              <div>
                <span className="font-semibold text-[13px]">{src.displayName}</span>
                <span className="text-[11px] text-muted ml-2">{src.providerClass}</span>
              </div>
              <div className="flex items-center gap-3">
                <span className={cn("text-[11px] font-semibold", src.health && src.health.status === "HEALTHY" ? "text-emerald-700" : src.health && src.health.status === "NOT_CONFIGURED" ? "text-red-700" : "text-gray-600")}>
                  {src.health ? src.health.status : "UNKNOWN"}
                </span>
                <span className="text-[11px] text-muted">
                  {src.enabled ? "Enabled" : "Disabled"}
                </span>
                <span className="text-[11px] text-muted">
                  {src.permitsImport ? "Import OK" : "Link only"}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
    </ContentContainer>
  );
}
