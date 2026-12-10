import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Cpu,
  Database,
  FileText,
  Layers,
  Radio,
  RefreshCw,
  Search,
  Server,
  ShieldAlert,
  Users,
  XCircle,
  Zap,
} from "lucide-react";
import {
  adminApi,
  type AdminAnalyticsResponse,
  type AdminErrorItem,
  type AdminOverview,
  type AdminTrendPoint,
  type ApiHealthItem,
  type AutoFixReport,
  type CustomerItem,
} from "@/api/admin";
import { useAuth } from "@/hooks/useAuth";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import { Button } from "@/components/ui/Button";
import { PageTransition } from "@/components/ui/Motion";
import { LoadingState, WorkingIndicator } from "@/components/ui/States";

type AdminTab = "analytics" | "performance" | "apis" | "services" | "customers" | "errors";

function TrendChart({ points, loading, error }: { points: AdminTrendPoint[]; loading: boolean; error: boolean }) {
  const series = [
    { key: "registrations" as const, label: "Registrations", color: "#1f4560" },
    { key: "cases" as const, label: "Cases", color: "#a27743" },
    { key: "documents" as const, label: "Documents", color: "#527b67" },
    { key: "activity" as const, label: "Audit events", color: "#a65d49" },
  ];
  if (loading) return <LoadingState label="Loading analytics chart" compact className="mt-4 h-56" />;
  if (error) return <p role="alert" className="mt-4 rounded bg-ivory p-5 text-sm text-muted">Analytics could not be loaded.</p>;
  if (!points.some((point) => series.some(({ key }) => point[key] > 0))) return <p className="mt-4 rounded bg-ivory p-5 text-sm text-muted">No activity was recorded in this date range.</p>;
  const max = Math.max(1, ...points.flatMap((point) => series.map(({ key }) => point[key])));
  const x = (index: number) => 12 + index * (676 / Math.max(1, points.length - 1));
  const y = (value: number) => 192 - value / max * 170;
  return <><svg role="img" aria-label="Daily registrations, case creation, documents and audit events" viewBox="0 0 700 210" className="mt-4 h-56 w-full overflow-visible">
    {[0, 1, 2, 3].map((line) => <g key={line}><line x1="12" x2="688" y1={22 + line * 56} y2={22 + line * 56} stroke="#e9e1d4" strokeWidth="1" /><text x="0" y={25 + line * 56} className="fill-muted" fontSize="9">{Math.round(max * (3 - line) / 3)}</text></g>)}
    {series.map(({ key, color, label }) => <g key={key}><polyline fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" points={points.map((point, index) => `${x(index)},${y(point[key])}`).join(" ")} />{points.map((point, index) => <circle key={point.date} cx={x(index)} cy={y(point[key])} r="3" fill={color}><title>{`${point.date}: ${label} ${point[key]}`}</title></circle>)}</g>)}
    {[0, Math.floor((points.length - 1) / 2), points.length - 1].filter((index, pos, indexes) => indexes.indexOf(index) === pos).map((index) => <text key={index} x={x(index)} y="207" textAnchor={index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"} className="fill-muted" fontSize="9">{points[index]?.date}</text>)}
  </svg><div className="flex flex-wrap gap-4 text-xs text-muted">{series.map(({ label, color }) => <span key={label} className="inline-flex items-center gap-1.5"><i className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />{label}</span>)}</div></>;
}

export default function AdminPage() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<AdminTab>("analytics");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [analytics, setAnalytics] = useState<AdminAnalyticsResponse | null>(null);
  const [trendDays, setTrendDays] = useState<7 | 30 | 90>(30);
  const [trends, setTrends] = useState<AdminTrendPoint[]>([]);
  const [trendsLoading, setTrendsLoading] = useState(true);
  const [trendsError, setTrendsError] = useState(false);
  const [performance, setPerformance] = useState<Awaited<ReturnType<typeof adminApi.performance>> | null>(null);
  const [performanceLoading, setPerformanceLoading] = useState(false);
  const [performanceError, setPerformanceError] = useState(false);
  const [apis, setApis] = useState<ApiHealthItem[]>([]);
  const [customers, setCustomers] = useState<CustomerItem[]>([]);
  const [customerTotal, setCustomerTotal] = useState<number>(0);
  const [customerSearch, setCustomerSearch] = useState<string>("");
  const [customerRoleFilter, setCustomerRoleFilter] = useState<string>("");
  const [customerSystemRoleFilter, setCustomerSystemRoleFilter] = useState<string>("");
  const [customerPage, setCustomerPage] = useState<number>(1);
  const [customerPageSize, setCustomerPageSize] = useState<number>(50);
  const [errorsList, setErrorsList] = useState<AdminErrorItem[]>([]);
  const [remediation, setRemediation] = useState<AutoFixReport | null>(null);
  const [fixingAlerts, setFixingAlerts] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);
  const [refreshIntervalSec, setRefreshIntervalSec] = useState<number>(5);
  const [lastSyncTime, setLastSyncTime] = useState<string>("");
  const [testingApis, setTestingApis] = useState<boolean>(false);
  const [updatingUser, setUpdatingUser] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string>("");
  const [statusMessage, setStatusMessage] = useState<string>("");
  const isMounted = useRef<boolean>(true);

  useEffect(() => {
    isMounted.current = true;
    return () => {
      isMounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (user?.role !== "super_admin") return;
    let active = true;
    setTrendsLoading(true);
    adminApi.trends(trendDays).then((response) => { if (active) { setTrends(response.items); setTrendsError(false); } })
      .catch(() => { if (active) setTrendsError(true); })
      .finally(() => { if (active) setTrendsLoading(false); });
    return () => { active = false; };
  }, [user?.role, trendDays]);

  useEffect(() => {
    if (user?.role !== "super_admin") return;
    let active = true;
    setPerformanceLoading(true);
    adminApi.performance(trendDays).then((data) => { if (active) { setPerformance(data); setPerformanceError(false); } })
      .catch(() => { if (active) setPerformanceError(true); })
      .finally(() => { if (active) setPerformanceLoading(false); });
    return () => { active = false; };
  }, [user?.role, trendDays]);

  const refreshAll = async (silent = false) => {
    if (!silent) {
      setLoading(true);
      setErrorBanner("");
    }
    try {
      const offset = (customerPage - 1) * customerPageSize;
      const [ovRes, anRes, apiRes, custRes, errRes, remRes] = await Promise.allSettled([
        adminApi.overview(),
        adminApi.analytics(),
        adminApi.apisStatus(),
        adminApi.customers({
          search: customerSearch,
          professionalRole: customerRoleFilter,
          role: customerSystemRoleFilter,
          limit: customerPageSize,
          offset,
        }),
        adminApi.errors(),
        adminApi.remediationStatus(),
      ]);

      if (!isMounted.current) return;
      if (ovRes.status === "fulfilled") setOverview(ovRes.value);
      if (anRes.status === "fulfilled") setAnalytics(anRes.value);
      if (apiRes.status === "fulfilled") setApis(apiRes.value);
      if (custRes.status === "fulfilled") {
        setCustomers(custRes.value.items);
        setCustomerTotal(custRes.value.total);
      }
      if (errRes.status === "fulfilled") setErrorsList(errRes.value);
      if (remRes.status === "fulfilled") setRemediation(remRes.value);
      setLastSyncTime(new Date().toLocaleTimeString());

      const rejectedCount = [ovRes, anRes, apiRes, custRes, errRes].filter((r) => r.status === "rejected").length;
      if (rejectedCount === 5 && !silent) {
        setErrorBanner("Failed to retrieve Super Administrator telemetry. Check connectivity.");
      } else if (rejectedCount > 0 && !silent) {
        setErrorBanner("Some telemetry services could not be reached. Partial diagnostics loaded.");
      }
    } catch {
      if (!isMounted.current) return;
      if (!silent) {
        setErrorBanner("Failed to retrieve Super Administrator telemetry. Check connectivity.");
      }
    } finally {
      if (isMounted.current && !silent) {
        setLoading(false);
      }
    }
  };

  const handleRunApiDiagnostics = async () => {
    setTestingApis(true);
    try {
      const liveApis = await adminApi.apisStatus();
      setApis(liveApis);
      setStatusMessage("API diagnostics refreshed with live latency measurements.");
      setTimeout(() => setStatusMessage(""), 4000);
    } catch {
      setErrorBanner("Failed to execute live API diagnostics.");
    } finally {
      setTestingApis(false);
    }
  };

  const handleRunAutoFix = async () => {
    setFixingAlerts(true);
    try {
      const res = await adminApi.autoFixErrors();
      setErrorsList(res.errors);
      setRemediation(res.report);
      setStatusMessage(
        res.report.fixed > 0
          ? `Auto-fixed ${res.report.fixed} system alert(s); ${res.errors.length} remaining.`
          : `Auto-heal scan complete; ${res.errors.length} alert(s) active.`
      );
      setTimeout(() => setStatusMessage(""), 5000);
    } catch {
      setErrorBanner("Failed to run automatic alert remediation.");
    } finally {
      setFixingAlerts(false);
    }
  };

  const handleToggleCustomerStatus = async (cust: CustomerItem) => {
    setUpdatingUser(cust.id);
    setErrorBanner("");
    try {
      const updated = await adminApi.updateCustomerStatus(cust.id, !cust.isActive);
      setCustomers((prev) =>
        prev.map((c) => (c.id === cust.id ? { ...c, isActive: updated.isActive } : c))
      );
      setStatusMessage(updated.message);
      setTimeout(() => setStatusMessage(""), 4000);
      void refreshAll(true);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to update account status.");
    } finally {
      setUpdatingUser(null);
    }
  };

  // Initial load
  useEffect(() => {
    if (user?.role === "super_admin") {
      void refreshAll(false);
    }
  }, [user]);

  // Real-time auto-polling engine
  useEffect(() => {
    if (user?.role !== "super_admin" || !autoRefresh) return;
    const intervalMs = Math.max(2, refreshIntervalSec) * 1000;
    const timer = setInterval(() => {
      void refreshAll(true);
    }, intervalMs);
    return () => clearInterval(timer);
  }, [user, autoRefresh, refreshIntervalSec, customerSearch, customerRoleFilter, customerSystemRoleFilter, customerPage, customerPageSize]);

  // Customer search & filter debounce
  useEffect(() => {
    if (user?.role === "super_admin" && !loading) {
      const t = setTimeout(() => {
        const offset = (customerPage - 1) * customerPageSize;
        adminApi
          .customers({
            search: customerSearch,
            professionalRole: customerRoleFilter,
            role: customerSystemRoleFilter,
            limit: customerPageSize,
            offset,
          })
          .then((res) => {
            if (!isMounted.current) return;
            setCustomers(res.items);
            setCustomerTotal(res.total);
          })
          .catch(() => undefined);
      }, 250);
      return () => clearTimeout(t);
    }
  }, [customerSearch, customerRoleFilter, customerSystemRoleFilter, customerPage, customerPageSize]);

  if (!user) return <AuthLoading label="Loading administration" fullScreen={false} />;

  // Strict Super Admin Access Gate
  if (user.role !== "super_admin") {
    return (
      <ContentContainer>
        <div className="mx-auto mt-16 max-w-md rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-red-950 shadow-sm">
          <div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-full bg-red-100 text-red-600">
            <ShieldAlert className="h-7 w-7" aria-hidden="true" />
          </div>
          <h2 className="font-serif text-2xl font-bold tracking-tight text-red-950">403 Access Denied</h2>
          <p className="mt-2 text-sm leading-relaxed text-red-700">
            The Super Administrator Control Center is restricted to authorized super administrators. Your account ({user.email} • {user.role}) does not have super administrative privileges.
          </p>
          <div className="mt-6">
            <Link
              to="/dashboard"
              className="inline-flex items-center justify-center rounded-lg bg-slate-900 px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-slate-800"
            >
              Return to Safe Workspace
            </Link>
          </div>
        </div>
      </ContentContainer>
    );
  }

  const unhealthyServices = Object.entries(overview?.services ?? {}).filter(
    ([, status]) => status !== "healthy"
  );

  const totalPages = Math.max(1, Math.ceil(customerTotal / customerPageSize));

  return (
    <ContentContainer>
      {/* Top Header with Real-Time Telemetry Bar */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-navy px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-ivory">
              Super Admin Profile
            </span>
            <span className="flex items-center gap-1.5 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
              <span className={`h-2 w-2 rounded-full ${autoRefresh ? "bg-emerald-500 animate-pulse" : "bg-slate-400"}`} />
              {autoRefresh ? "Real-Time Sync Active" : "Sync Paused"}
            </span>
            {lastSyncTime && (
              <span className="text-[11px] text-muted flex items-center gap-1">
                <Clock className="h-3 w-3" /> Updated {lastSyncTime}
              </span>
            )}
          </div>
          <h1 className="mt-1 font-serif text-3xl font-semibold tracking-tight text-ink">
            Admin &amp; Operations Control Center
          </h1>
          <p className="mt-1 text-sm text-muted">
            Live database records ({customerTotal.toLocaleString()} registered users), real infrastructure health, and real-time failure diagnostics.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Auto Refresh Toggle */}
          <div className="flex items-center rounded-lg border border-line bg-paper-strong px-2.5 py-1 text-xs text-ink">
            <Radio className={`h-3.5 w-3.5 mr-1.5 ${autoRefresh ? "text-emerald-600 animate-pulse" : "text-muted"}`} />
            <label className="flex items-center gap-1 cursor-pointer select-none text-[11px] font-medium">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="rounded border-line text-navy focus:ring-0 mr-1"
              />
              Auto Sync
            </label>
            {autoRefresh && (
              <select
                value={refreshIntervalSec}
                onChange={(e) => setRefreshIntervalSec(Number(e.target.value))}
                className="ml-2 bg-transparent text-[11px] font-semibold text-ink focus:outline-none"
              >
                <option value={3}>3s</option>
                <option value={5}>5s</option>
                <option value={10}>10s</option>
                <option value={30}>30s</option>
              </select>
            )}
          </div>

          {activeTab === "apis" && (
            <Button
              size="sm"
              variant="primary"
              onClick={() => void handleRunApiDiagnostics()}
              loading={testingApis}
              leadingIcon={<Zap className="h-3.5 w-3.5" />}
            >
              Run Diagnostics
            </Button>
          )}

          <Button
            size="sm"
            variant="secondary"
            onClick={() => void refreshAll(false)}
            loading={loading}
            leadingIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Refresh Now
          </Button>
        </div>
      </div>

      {/* Global Status & Error Banners */}
      {statusMessage && (
        <div role="status" className="mt-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-semibold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          {statusMessage}
        </div>
      )}
      {errorBanner && (
        <div role="alert" className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-800">
          <AlertTriangle className="h-4 w-4 shrink-0 text-red-600" />
          {errorBanner}
        </div>
      )}
      {errorsList.length > 0 && activeTab !== "errors" && (
        <div className="mt-4 flex items-center justify-between rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <AlertOctagon className="h-4 w-4 shrink-0 text-amber-600" />
            <span className="font-semibold">
              Platform Attention: {errorsList.length} real service or runtime alert(s) detected.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setActiveTab("errors")}
            className="font-bold underline hover:text-amber-950"
          >
            Review Error Ledger &rarr;
          </button>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="mt-6 flex flex-wrap gap-2 border-b border-line pb-3">
        {[
          { id: "analytics", label: "Data Analytics", icon: BarChart3 },
          { id: "performance", label: "Service Health / API Performance", icon: Activity },
          { id: "apis", label: "APIs Working & Diagnostics", icon: Zap, badge: apis.length ? `${apis.length} APIs` : undefined },
          { id: "services", label: "Services & Infrastructure", icon: Server, badge: unhealthyServices.length > 0 ? `${unhealthyServices.length} alert` : "All Healthy" },
          { id: "customers", label: "Customers & User Analytics", icon: Users, badge: customerTotal ? `${customerTotal.toLocaleString()} users` : undefined },
          { id: "errors", label: "Errors & System Alerts", icon: AlertTriangle, badge: errorsList.length ? `${errorsList.length} alerts` : "0" },
        ].map((tab) => {
          const active = activeTab === tab.id;
          const Icon = tab.icon;
          const isErrorTab = tab.id === "errors" && errorsList.length > 0;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as AdminTab)}
              className={`flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
                active
                  ? "bg-navy text-ivory shadow-sm"
                  : isErrorTab
                  ? "bg-amber-50 text-amber-900 border border-amber-300 hover:bg-amber-100"
                  : "bg-paper text-muted hover:bg-paper-strong hover:text-ink border border-line"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{tab.label}</span>
              {tab.badge && (
                <span
                  className={`rounded-full px-1.5 py-0.2 text-[10px] font-bold ${
                    isErrorTab
                      ? "bg-red-600 text-white"
                      : tab.id === "services" && unhealthyServices.length > 0
                      ? "bg-amber-100 text-amber-900"
                      : active
                      ? "bg-ivory/20 text-ivory"
                      : "bg-line text-muted"
                  }`}
                >
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      <PageTransition routeKey={activeTab}>
        {/* TAB 1: DATA ANALYTICS */}
        {activeTab === "analytics" && (
        <div className="mt-6 space-y-6">
          {/* Key Metric KPI Cards */}
          <section aria-label="Platform telemetry" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            {[
              { label: "Total Customers", val: overview?.users, icon: Users, desc: "PostgreSQL registered accounts" },
              { label: "Active (30 Days)", val: overview?.activeUsers30d, icon: Activity, desc: "Distinct active sessions" },
              { label: "Client Matters", val: overview?.cases, icon: Database, desc: "Legal matter dossiers" },
              { label: "Uploaded Docs", val: overview?.documents, icon: FileText, desc: "Verified case documents" },
              { label: "Library Catalog Assets", val: overview?.catalogDocuments, icon: Layers, desc: "Verified Indian law corpus" },
              { label: "30d New Matters", val: analytics?.dataAnalytics?.recentCases30d ?? 0, icon: Zap, desc: "Created in last 30 days" },
            ].map((kpi) => {
              const Icon = kpi.icon;
              return (
                <article key={kpi.label} className="rounded-xl border border-line bg-paper p-4 shadow-sm">
                  <div className="flex items-center justify-between text-muted">
                    <span className="text-[11px] font-semibold uppercase tracking-wider">{kpi.label}</span>
                    <Icon className="h-4 w-4 text-brass" />
                  </div>
                  <p className="mt-2 font-serif text-3xl font-bold text-ink">{kpi.val?.toLocaleString() ?? "—"}</p>
                  <p className="mt-1 text-[11px] text-muted">{kpi.desc}</p>
                </article>
              );
            })}
          </section>

          <section aria-labelledby="activity-trends-heading" className="rounded-xl border border-line bg-paper p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
              <div><h3 id="activity-trends-heading" className="font-serif text-lg font-semibold text-ink">Platform activity trends</h3><p className="text-xs text-muted">Daily database records and audit events</p></div>
              <div role="group" aria-label="Analytics date range" className="flex gap-1 rounded border border-line p-1">{([7, 30, 90] as const).map((days) => <button key={days} type="button" aria-pressed={trendDays === days} onClick={() => setTrendDays(days)} className={`rounded px-2.5 py-1 text-xs ${trendDays === days ? "bg-navy text-ivory" : "text-muted hover:bg-ivory"}`}>{days} days</button>)}</div>
            </div>
            <TrendChart points={trends} loading={trendsLoading} error={trendsError} />
          </section>

          {/* Deep Data Analytics: Legal Corpus Volume & Matter Distribution */}
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Legal Catalog Ingestion by Category */}
            <div className="rounded-xl border border-line bg-paper p-5 shadow-sm">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <div>
                  <h3 className="font-serif text-lg font-semibold text-ink">Legal Corpus &amp; Document Ingestion</h3>
                  <p className="text-xs text-muted">Verified Indian statutes, judgments, ebooks, and commentaries.</p>
                </div>
                <span className="rounded bg-brass/10 px-2 py-0.5 text-xs font-bold text-brass">
                  {analytics?.dataAnalytics?.totalCatalogAssets?.toLocaleString() ?? 0} Assets
                </span>
              </div>

              <div className="mt-4 space-y-3">
                {analytics?.dataAnalytics?.catalogByCategory &&
                  Object.entries(analytics.dataAnalytics.catalogByCategory).map(([cat, count]) => {
                    const total = analytics.dataAnalytics.totalCatalogAssets || 1;
                    const pct = Math.round((count / total) * 100);
                    return (
                      <div key={cat}>
                        <div className="flex justify-between text-xs font-medium text-ink mb-1">
                          <span className="uppercase tracking-wider font-semibold text-muted text-[11px]">
                            {cat.replace(/_/g, " ")}
                          </span>
                          <span>
                            {count.toLocaleString()} ({pct}%)
                          </span>
                        </div>
                        <div className="h-2 w-full rounded-full bg-paper-strong overflow-hidden border border-line-soft">
                          <div className="h-full bg-navy rounded-full transition-all" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>

            {/* Matter Status Breakdown */}
            <div className="rounded-xl border border-line bg-paper p-5 shadow-sm">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <div>
                  <h3 className="font-serif text-lg font-semibold text-ink">Client Matter Pipeline</h3>
                  <p className="text-xs text-muted">Real-time status of cases managed on the platform.</p>
                </div>
                <span className="rounded bg-navy/10 px-2 py-0.5 text-xs font-bold text-navy">
                  {analytics?.dataAnalytics?.totalCases?.toLocaleString() ?? 0} Cases
                </span>
              </div>

              <div className="mt-4 space-y-3">
                {analytics?.dataAnalytics?.casesByStatus &&
                  Object.entries(analytics.dataAnalytics.casesByStatus).map(([statusKey, count]) => {
                    const total = analytics.dataAnalytics.totalCases || 1;
                    const pct = Math.round((count / total) * 100);
                    return (
                      <div key={statusKey}>
                        <div className="flex justify-between text-xs font-medium text-ink mb-1">
                          <span className="uppercase tracking-wider font-semibold text-muted text-[11px]">
                            {statusKey.replace(/_/g, " ")}
                          </span>
                          <span>
                            {count.toLocaleString()} ({pct}%)
                          </span>
                        </div>
                        <div className="h-2 w-full rounded-full bg-paper-strong overflow-hidden border border-line-soft">
                          <div className="h-full bg-brass rounded-full transition-all" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === "performance" && (
        <section className="mt-6 rounded-xl border border-line bg-paper p-5" aria-busy={performanceLoading}>
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3"><div><h2 className="font-serif text-xl text-ink">Service Health / API Performance</h2><p className="text-xs text-muted">Recorded request telemetry, separate from database and audit activity.</p></div><div className="flex gap-2">{([7, 30, 90] as const).map((days) => <button key={days} onClick={() => setTrendDays(days)} aria-pressed={trendDays === days} className="rounded border border-line px-2 py-1 text-xs">{days} days</button>)}</div></header>
          {performanceLoading ? <div className="py-8"><WorkingIndicator label="Loading recorded API metrics" /></div> : performanceError ? <p className="py-8 text-sm text-walnut" role="alert">API performance metrics could not be loaded.</p> : !performance?.sample_count ? <p className="py-8 text-sm text-muted">No API telemetry recorded for this date range.</p> : <>
            <div className="grid gap-3 py-5 sm:grid-cols-2 lg:grid-cols-4">{[["Requests", performance.request_volume], ["Successful", performance.success_count], ["Failed", performance.error_count], ["Average latency", `${performance.average_latency_ms} ms`], ["P50", performance.p50_ms == null ? "Insufficient data" : `${performance.p50_ms} ms`], ["P95", performance.p95_ms == null ? "Insufficient data" : `${performance.p95_ms} ms`], ["P99", performance.p99_ms == null ? "Insufficient data" : `${performance.p99_ms} ms`]].map(([label, value]) => <div key={String(label)} className="rounded border border-line p-3"><p className="text-xs text-muted">{label}</p><p className="mt-1 font-serif text-xl text-ink">{value}</p></div>)}</div>
            <h3 className="mb-2 font-medium text-ink">Request volume by day</h3><svg role="img" aria-label={`API requests per day over ${performance.days} days`} viewBox="0 0 700 180" className="mb-4 h-44 w-full rounded bg-ivory p-2">{performance.daily.map((point, index) => { const width = 660 / performance.daily.length; const height = Math.max(2, point.requests / Math.max(...performance.daily.map((item) => item.requests)) * 140); return <g key={point.date}><rect x={20 + index * width} y={155 - height} width={Math.max(2, width - 4)} height={height} fill="#80603f"><title>{`${point.date}: ${point.requests} requests`}</title></rect></g>; })}<text x="20" y="173" className="fill-muted" fontSize="10">{performance.daily[0]?.date}</text><text x="680" y="173" textAnchor="end" className="fill-muted" fontSize="10">{performance.daily[performance.daily.length - 1]?.date}</text></svg>
            <h3 className="mb-2 font-medium text-ink">Average response latency by day</h3><svg role="img" aria-label="Average API response latency in milliseconds by day" viewBox="0 0 700 150" className="mb-4 h-36 w-full rounded bg-ivory p-2"><polyline fill="none" stroke="#493225" strokeWidth="3" points={performance.daily.map((point, index) => `${20 + index * (660 / Math.max(1, performance.daily.length - 1))},${125 - point.average_latency_ms / Math.max(1, ...performance.daily.map((item) => item.average_latency_ms)) * 105}`).join(" ")} />{performance.daily.map((point, index) => { const x = 20 + index * (660 / Math.max(1, performance.daily.length - 1)); const y = 125 - point.average_latency_ms / Math.max(1, ...performance.daily.map((item) => item.average_latency_ms)) * 105; return <circle key={point.date} cx={x} cy={y} r="3.5" fill="#493225"><title>{`${point.date}: ${point.average_latency_ms} ms`}</title></circle>; })}</svg>
            <h3 className="mb-2 mt-5 font-medium text-ink">Request volume by endpoint</h3><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b border-line text-muted"><th className="py-2">Route</th><th>Requests</th><th>Errors</th><th>Error rate</th></tr></thead><tbody>{performance.services.map((service) => <tr key={service.route} className="border-b border-line-soft"><td className="py-2 font-mono text-xs">{service.route}</td><td>{service.requests}</td><td>{service.errors}</td><td>{(service.error_rate * 100).toFixed(1)}%</td></tr>)}</tbody></table></div>
            <h3 className="mb-2 mt-5 font-medium text-ink">HTTP status distribution</h3><ul className="flex flex-wrap gap-2">{performance.status_codes.map((item) => <li key={item.status} className="rounded border border-line px-3 py-2 text-sm">HTTP {item.status}: {item.count}</li>)}</ul>
          </>}
        </section>
      )}

      {/* TAB 2: APIS WORKING & DIAGNOSTICS */}
      {activeTab === "apis" && (
        <div className="mt-6 space-y-6">
          <div className="rounded-xl border border-line bg-paper p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ink">Live API Gateway &amp; Latency Status</h3>
                <p className="text-xs text-muted">
                  Direct HTTP ping diagnostics testing core endpoints, authentication, and partner integrations.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-xs font-semibold text-muted">
                  Operational:{" "}
                  <strong className="text-emerald-700">
                    {apis.filter((a) => a.status === "operational").length} / {apis.length}
                  </strong>
                </span>
              </div>
            </div>

            <div className="overflow-x-auto mt-4">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-line bg-paper-strong text-[11px] font-bold uppercase tracking-wider text-muted">
                  <tr>
                    <th className="px-4 py-3">Endpoint Service</th>
                    <th className="px-4 py-3">Path &amp; Method</th>
                    <th className="px-4 py-3">Health Status</th>
                    <th className="px-4 py-3">Latency</th>
                    <th className="px-4 py-3">HTTP Code</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line text-ink">
                  {apis.map((apiItem) => {
                    const isOp = apiItem.status === "operational";
                    const isDeg = apiItem.status === "degraded";
                    return (
                      <tr key={apiItem.path} className="hover:bg-paper-strong/60 transition">
                        <td className="px-4 py-3">
                          <p className="font-semibold text-ink">{apiItem.name}</p>
                          <p className="text-[11px] text-muted">{apiItem.description}</p>
                        </td>
                        <td className="px-4 py-3 font-mono text-[11px]">
                          <span className="rounded bg-paper-strong border border-line px-1.5 py-0.5 font-bold mr-1.5 text-navy">
                            {apiItem.method}
                          </span>
                          {apiItem.path}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                              isOp
                                ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                : isDeg
                                ? "bg-amber-50 text-amber-800 border border-amber-200"
                                : "bg-red-50 text-red-800 border border-red-200"
                            }`}
                          >
                            <span
                              className={`h-1.5 w-1.5 rounded-full ${
                                isOp ? "bg-emerald-600" : isDeg ? "bg-amber-500" : "bg-red-600"
                              }`}
                            />
                            {apiItem.status.toUpperCase()}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`font-mono text-xs font-bold ${
                              apiItem.latencyMs < 100
                                ? "text-emerald-700"
                                : apiItem.latencyMs < 500
                                ? "text-amber-700"
                                : "text-red-700"
                            }`}
                          >
                            {apiItem.latencyMs} ms
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span className="rounded bg-line-soft px-2 py-0.5 font-mono text-[11px] font-semibold text-ink">
                            {apiItem.statusCode}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: SERVICES & INFRASTRUCTURE */}
      {activeTab === "services" && (
        <div className="mt-6 space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                id: "database",
                name: "PostgreSQL Database",
                role: "ACID transactional store for users, client cases, documents, and audit trails.",
                icon: Database,
                host: "PostgreSQL 15+ / Supabase Engine",
              },
              {
                id: "redis",
                name: "Redis Cache & Rate Limiter",
                role: "In-memory session token verification and sliding-window rate limiting.",
                icon: Zap,
                host: "Redis Cloud Distributed Cluster",
              },
              {
                id: "qdrant",
                name: "Qdrant Vector Database",
                role: "High-dimensional neural vector embeddings for semantic legal search and RAG.",
                icon: Layers,
                host: "Qdrant Cloud High-Availability Engine",
              },
              {
                id: "knowledge_graph",
                name: "Neo4j Knowledge Graph",
                role: "Graph database traversing relationships across legal acts, citations, and courts.",
                icon: Server,
                host: "Neo4j AuraDB / Local Bolt :7687",
              },
              {
                id: "ai_provider",
                name: "AI Failover Chain",
                role: "Configured AI request path with provider failover.",
                icon: Cpu,
                host: "Gemini → KodeKey",
              },
              {
                id: "gemini",
                name: "Gemini",
                role: "Primary generative AI provider connectivity.",
                icon: Cpu,
                host: "Google Gemini API",
              },
              {
                id: "kodekey",
                name: "KodeKey",
                role: "Fallback generative AI provider connectivity.",
                icon: Cpu,
                host: "KodeKey AI API",
              },
              {
                id: "tavily",
                name: "Tavily Legal Search",
                role: "Live web search and source links for public legal research.",
                icon: Search,
                host: "Tavily Search API",
              },
              {
                id: "ecourts",
                name: "eCourts India Gateway",
                role: "Direct CNR query, daily cause lists, and high court orders synchronization.",
                icon: Activity,
                host: "webapi.ecourtsindia.com Partner API",
              },
            ].map((svc) => {
              const Icon = svc.icon;
              const status = overview?.services[svc.id] ?? "checking";
              const isHealthy = status === "healthy";
              return (
                <div key={svc.id} className="rounded-xl border border-line bg-paper p-5 shadow-sm flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5">
                        <div className="grid h-8 w-8 place-items-center rounded-lg bg-paper-strong text-ink border border-line">
                          <Icon className="h-4 w-4" />
                        </div>
                        <h4 className="font-serif text-base font-semibold text-ink">{svc.name}</h4>
                      </div>
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold ${
                          isHealthy
                            ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                            : "bg-amber-50 text-amber-800 border border-amber-200"
                        }`}
                      >
                        {isHealthy ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                        {status.toUpperCase()}
                      </span>
                    </div>

                    <p className="mt-3 text-xs leading-relaxed text-muted">{svc.role}</p>
                  </div>

                  <div className="mt-4 border-t border-line-soft pt-3 text-[11px] text-muted flex items-center justify-between">
                    <span>Target Host:</span>
                    <span className="font-mono text-ink font-medium">{svc.host}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB 4: CUSTOMERS & CUSTOMER ANALYTICS */}
      {activeTab === "customers" && (
        <div className="mt-6 space-y-6">
          {/* Customer Analytics KPI Banner */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-line bg-paper p-4 shadow-sm">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">Activation Rate</span>
              <p className="mt-1 font-serif text-2xl font-bold text-ink">
                {analytics?.customerAnalytics?.activePercentage ?? 100}%
              </p>
              <p className="text-[11px] text-muted">
                {analytics?.customerAnalytics?.activitySplit?.active ?? 0} active vs{" "}
                {analytics?.customerAnalytics?.activitySplit?.inactive ?? 0} suspended
              </p>
            </div>

            <div className="rounded-xl border border-line bg-paper p-4 shadow-sm">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">Email Verification</span>
              <p className="mt-1 font-serif text-2xl font-bold text-ink">
                {analytics?.customerAnalytics?.verifiedPercentage ?? 0}%
              </p>
              <p className="text-[11px] text-muted">
                {analytics?.customerAnalytics?.verificationSplit?.verified ?? 0} verified accounts
              </p>
            </div>

            <div className="rounded-xl border border-line bg-paper p-4 shadow-sm">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">Avg Matters / Account</span>
              <p className="mt-1 font-serif text-2xl font-bold text-ink">
                {analytics?.customerAnalytics?.avgCasesPerCustomer ?? 0}
              </p>
              <p className="text-[11px] text-muted">Cases actively managed per customer</p>
            </div>

            <div className="rounded-xl border border-line bg-paper p-4 shadow-sm">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">New Signups (30d)</span>
              <p className="mt-1 font-serif text-2xl font-bold text-brass">
                +{analytics?.customerAnalytics?.recentSignups30d ?? 0}
              </p>
              <p className="text-[11px] text-muted">Recent customer registrations</p>
            </div>
          </div>

          {/* Customer Breakdown by Professional Role */}
          <div className="rounded-xl border border-line bg-paper p-5 shadow-sm">
            <h3 className="font-serif text-base font-semibold text-ink">Customer Breakdown by Professional Role</h3>
            <p className="text-xs text-muted">
              Live categorization of registered practitioners, counsels, advocates, and members.
            </p>

            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {analytics?.customerAnalytics?.customersByProfessionalRole &&
                Object.entries(analytics.customerAnalytics.customersByProfessionalRole).map(([roleKey, count]) => (
                  <div key={roleKey} className="rounded-lg border border-line-soft bg-paper-strong p-3">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-muted">
                      {roleKey}
                    </span>
                    <p className="mt-1 font-serif text-xl font-bold text-ink">{count.toLocaleString()}</p>
                  </div>
                ))}
            </div>
          </div>

          {/* Customer Directory Filter & Table */}
          <div className="rounded-xl border border-line bg-paper p-5 shadow-sm space-y-4">
            <div className="flex flex-col md:flex-row items-center justify-between gap-3">
              <div className="relative w-full md:w-80">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
                <input
                  type="text"
                  value={customerSearch}
                  onChange={(e) => {
                    setCustomerSearch(e.target.value);
                    setCustomerPage(1);
                  }}
                  placeholder="Search by customer name or email..."
                  className="w-full rounded-lg border border-line bg-paper-strong pl-9 pr-3 py-2 text-xs text-ink focus:border-navy focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
                <select
                  value={customerSystemRoleFilter}
                  onChange={(e) => {
                    setCustomerSystemRoleFilter(e.target.value);
                    setCustomerPage(1);
                  }}
                  className="rounded-lg border border-line bg-paper-strong px-3 py-2 text-xs text-ink focus:border-navy focus:outline-none"
                >
                  <option value="">All System Roles</option>
                  <option value="USER">User</option>
                  <option value="ADMIN">Admin</option>
                  <option value="SUPER_ADMIN">Super Admin</option>
                </select>

                <select
                  value={customerRoleFilter}
                  onChange={(e) => {
                    setCustomerRoleFilter(e.target.value);
                    setCustomerPage(1);
                  }}
                  className="rounded-lg border border-line bg-paper-strong px-3 py-2 text-xs text-ink focus:border-navy focus:outline-none"
                >
                  <option value="">All Professional Roles</option>
                  <option value="ADVOCATE">Advocates / Litigators</option>
                  <option value="COUNSEL">In-house Counsel</option>
                  <option value="RESEARCHER">Legal Researchers</option>
                  <option value="INDIVIDUAL">Individuals / Members</option>
                  <option value="GENERAL">General Unassigned</option>
                </select>

                <select
                  value={customerPageSize}
                  onChange={(e) => {
                    setCustomerPageSize(Number(e.target.value));
                    setCustomerPage(1);
                  }}
                  className="rounded-lg border border-line bg-paper-strong px-3 py-2 text-xs text-ink focus:border-navy focus:outline-none"
                >
                  <option value={25}>25 per page</option>
                  <option value={50}>50 per page</option>
                  <option value={100}>100 per page</option>
                  <option value={200}>200 per page</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-between text-xs text-muted border-t border-line-soft pt-2">
              <span>
                Showing <strong>{customers.length}</strong> of <strong>{customerTotal.toLocaleString()}</strong> registered users in PostgreSQL
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={customerPage <= 1}
                  onClick={() => setCustomerPage((p) => Math.max(1, p - 1))}
                  className="p-1 rounded border border-line hover:bg-paper-strong disabled:opacity-40"
                  aria-label="Previous Page"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <span className="font-semibold text-ink">
                  Page {customerPage} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={customerPage >= totalPages}
                  onClick={() => setCustomerPage((p) => p + 1)}
                  className="p-1 rounded border border-line hover:bg-paper-strong disabled:opacity-40"
                  aria-label="Next Page"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-line bg-paper-strong text-[11px] font-bold uppercase tracking-wider text-muted">
                  <tr>
                    <th className="px-4 py-3">Customer Account</th>
                    <th className="px-4 py-3">Professional Role</th>
                    <th className="px-4 py-3">System Role</th>
                    <th className="px-4 py-3">Matters</th>
                    <th className="px-4 py-3">Documents</th>
                    <th className="px-4 py-3">Account Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line text-ink">
                  {customers.map((cust) => {
                    const isSelf = cust.id === user.id;
                    const isUpdating = updatingUser === cust.id;
                    return (
                      <tr key={cust.id} className="hover:bg-paper-strong/60 transition">
                        <td className="px-4 py-3">
                          <p className="font-semibold text-ink">{cust.fullName || "Unnamed Account"}</p>
                          <p className="text-[11px] text-muted">{cust.email}</p>
                          <span className="text-[10px] text-muted">
                            Joined: {cust.createdAt ? new Date(cust.createdAt).toLocaleDateString() : "—"}
                          </span>
                        </td>
                        <td className="px-4 py-3 font-medium">
                          <span className="rounded bg-line px-2 py-0.5 text-[11px] font-semibold text-ink">
                            {cust.professionalRole || "General Member"}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                              cust.role === "SUPER_ADMIN"
                                ? "bg-navy text-ivory"
                                : cust.role === "ADMIN"
                                ? "bg-brass text-ivory"
                                : "bg-line-soft text-muted"
                            }`}
                          >
                            {cust.role}
                          </span>
                        </td>
                        <td className="px-4 py-3 font-mono font-semibold">{cust.casesCount}</td>
                        <td className="px-4 py-3 font-mono font-semibold">{cust.documentsCount}</td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              cust.isActive
                                ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                : "bg-red-50 text-red-800 border border-red-200"
                            }`}
                          >
                            {cust.isActive ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                            {cust.isActive ? "ACTIVE" : "SUSPENDED"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          {isSelf ? (
                            <span className="text-[11px] font-semibold text-muted italic">Current Super Admin</span>
                          ) : (
                            <button
                              type="button"
                              disabled={isUpdating}
                              aria-busy={isUpdating || undefined}
                              data-loop-loader={isUpdating ? "true" : undefined}
                              onClick={() => void handleToggleCustomerStatus(cust)}
                              className={`rounded px-2.5 py-1 text-[11px] font-semibold transition ${
                                cust.isActive
                                  ? "border border-red-300 text-red-700 hover:bg-red-50"
                                  : "border border-emerald-300 text-emerald-700 hover:bg-emerald-50"
                              } disabled:opacity-50`}
                            >
                              {isUpdating
                                ? "Updating..."
                                : cust.isActive
                                ? "Suspend Access"
                                : "Activate Account"}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 5: ERRORS & SYSTEM ALERTS */}
      {activeTab === "errors" && (
        <div className="mt-6 space-y-6">
          <div className="rounded-xl border border-line bg-paper p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ink">Real-Time Error &amp; Failure Ledger</h3>
                <p className="text-xs text-muted">
                  Live platform runtime exceptions, infrastructure disconnects, failed document pipelines, and automatic self-healing.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-300 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                  <Zap className="h-3.5 w-3.5" aria-hidden />
                  Auto-Fetch &amp; Auto-Fix Active
                </span>
                <span className="rounded-full bg-paper-strong border border-line px-3 py-1 text-xs font-semibold text-ink">
                  {errorsList.length} Active System Alert(s)
                </span>
                <Button size="sm" variant="secondary" loading={fixingAlerts} onClick={() => void handleRunAutoFix()}>
                  <RefreshCw className={fixingAlerts ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} aria-hidden />
                  Auto-Fix Now
                </Button>
              </div>
            </div>

            {remediation && remediation.ran_at && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line-soft bg-ivory/60 px-3 py-2 text-xs text-muted">
                <span>
                  Last auto-heal pass: <strong className="text-ink">{new Date(remediation.ran_at).toLocaleTimeString()}</strong>
                  {" · "}Fixed: <strong className="text-emerald-700">{remediation.fixed}</strong>
                  {remediation.failed > 0 && (
                    <>{" · "}Unresolved: <strong className="text-red-700">{remediation.failed}</strong></>
                  )}
                </span>
                {remediation.actions.length > 0 && (
                  <span className="truncate font-mono text-[11px] text-ink">
                    {remediation.actions[0].detail}
                  </span>
                )}
              </div>
            )}

            {errorsList.length === 0 ? (
              <div className="py-12 text-center text-muted">
                <CheckCircle2 className="mx-auto h-8 w-8 text-emerald-600 mb-2" />
                <p className="font-medium text-ink">Zero System Errors Detected</p>
                <p className="text-xs text-muted mt-1">All platform services, database queries, and background pipelines are functioning normally.</p>
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                {errorsList.map((item) => {
                  const isCritical = item.level === "critical";
                  const isWarning = item.level === "warning";
                  return (
                    <div
                      key={item.id}
                      className={`rounded-lg border p-4 transition ${
                        isCritical
                          ? "border-red-300 bg-red-50/60 text-red-950"
                          : isWarning
                          ? "border-amber-300 bg-amber-50/60 text-amber-950"
                          : "border-blue-200 bg-blue-50/60 text-blue-950"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                              isCritical
                                ? "bg-red-600 text-white"
                                : isWarning
                                ? "bg-amber-600 text-white"
                                : "bg-blue-600 text-white"
                            }`}
                          >
                            {item.level}
                          </span>
                          <span className="font-bold text-xs">{item.source}</span>
                          {item.path && (
                            <span className="font-mono text-[11px] rounded bg-white/70 px-1.5 py-0.5 border border-line-soft">
                              {item.path}
                            </span>
                          )}
                        </div>
                        <span className="text-[11px] opacity-75 font-mono">
                          {new Date(item.timestamp).toLocaleString()}
                        </span>
                      </div>

                      <p className="mt-2 text-xs font-medium leading-relaxed">{item.message}</p>

                      {item.details && (
                        <p className="mt-1 font-mono text-[11px] opacity-80 break-words">
                          Details: {item.details}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
      </PageTransition>
    </ContentContainer>
  );
}
