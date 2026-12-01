import { useMemo, useState, type ComponentType } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  ChevronRight,
  Clock3,
  FileSearch,
  FileText,
  FolderOpen,
  Landmark,
  MessageSquareText,
  PenTool,
  Plus,
  Scale,
  Search,
} from "lucide-react";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { historyApi } from "@/api/history";
import { DOCUMENT_TYPE_LABELS, legalEditorApi } from "@/api/legalEditor";
import { fetchPersonalLibraryUploads, fetchSavedLibraryDocuments } from "@/api/library";
import { dataServiceConnected, documentUploadAvailable } from "@/api/client";
import { BRAND } from "@/content/brand";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useAuth } from "@/hooks/useAuth";
import { useResource } from "@/hooks/useResource";
import { resolveCaseSubroute } from "@/components/layout/navigation";
import { SERVICE_REGISTRY } from "@/components/layout/serviceRegistry";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { DashboardLoading } from "@/components/dashboard/DashboardLoading";
import { LegalNewsSection } from "@/components/dashboard/LegalNewsSection";
import { CaseStatus } from "@/components/legal/Badges";
import { ActivityList } from "@/components/legal/Lists";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, NotConnectedState, ResourceBoundary } from "@/components/ui/States";
import { cn } from "@/utils/cn";
import { formatRelative, titleCase } from "@/utils/format";
import { readRecentCaseChats, readRecentResearchSessions } from "@/utils/workspaceSnapshots";

const DOCUMENT_REFRESH_MS = 15_000;

type IntelligenceTab = "chats" | "research" | "library";

interface QuickAction {
  title: string;
  description: string;
  to: string;
  Icon: ComponentType<{ className?: string }>;
  accent?: boolean;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { activeCaseId, activeCase } = useActiveMatter();
  const [activeTab, setActiveTab] = useState<IntelligenceTab>("chats");

  const cases = useResource(
    (signal) => casesApi.list({ pageSize: 20, signal }),
    [],
    { enabled: dataServiceConnected, subject: "your cases" }
  );

  const recentDocs = useResource(
    (signal) => legalEditorApi.listRecentDocuments({ pageSize: 6, signal }),
    [],
    { enabled: dataServiceConnected && documentUploadAvailable, subject: "recently edited documents" }
  );

  const activity = useResource(
    (signal) => historyApi.list({ pageSize: 8, signal }),
    [],
    { enabled: dataServiceConnected, subject: "recent workspace activity" }
  );

  const allCaseDocs = useResource(
    (signal) => documentsApi.listAcrossCases({ pageSize: 25 }, signal),
    [],
    { enabled: dataServiceConnected && documentUploadAvailable, subject: "case documents", pollMs: DOCUMENT_REFRESH_MS }
  );

  const savedLibrary = useResource(
    async () => {
      const [savedResult, uploadsResult] = await Promise.allSettled([
        fetchSavedLibraryDocuments(),
        fetchPersonalLibraryUploads(),
      ]);
      if (savedResult.status === "rejected" && uploadsResult.status === "rejected") {
        throw uploadsResult.reason;
      }
      return {
        saved: savedResult.status === "fulfilled" ? savedResult.value : [],
        uploads: uploadsResult.status === "fulfilled" ? uploadsResult.value : [],
      };
    },
    [],
    { enabled: dataServiceConnected && documentUploadAvailable, subject: "saved legal resources" }
  );

  const caseItems = cases.data?.items ?? [];
  const attentionItems = useMemo(
    () => (allCaseDocs.data ?? []).filter((d) => d.status === "failed" || d.status === "needs_review"),
    [allCaseDocs.data]
  );
  const recentChats = useMemo(() => readRecentCaseChats(caseItems, 4), [caseItems]);
  const recentResearch = useMemo(
    () => readRecentResearchSessions(activeCaseId, caseItems, 5),
    [activeCaseId, caseItems]
  );

  const caseChatTo = resolveCaseSubroute(activeCaseId, caseItems, "chat");
  const caseAnalysisTo = resolveCaseSubroute(activeCaseId, caseItems, "analysis");
  const firstName = user?.fullName?.trim().split(/\s+/)[0];

  const quickActions: QuickAction[] = [
    {
      title: "Create New Case",
      description: "Open a new matter dossier with intake & AI field extraction.",
      to: "/cases/new",
      Icon: Plus,
      accent: true,
    },
    {
      title: "Open Case Chat",
      description: activeCase
        ? `Ask grounded questions on ${activeCase.title}.`
        : caseItems.length > 0
          ? "Interrogate case evidence with citations."
          : "Select a matter to begin grounded AI chat.",
      to: caseChatTo,
      Icon: MessageSquareText,
    },
    {
      title: "Start Legal Research",
      description: "Search statutes, judgments, and verified web authorities.",
      to: "/research",
      Icon: Search,
    },
    {
      title: "Open Legal Library",
      description: "Browse Open India Law, eCourts records, and saved reads.",
      to: "/library",
      Icon: BookOpen,
    },
    {
      title: "Create Legal Document",
      description: "Draft petitions, bail applications, notices, and contracts.",
      to: "/drafting",
      Icon: PenTool,
    },
    {
      title: "Start Courtroom Simulation",
      description: "Rehearse oral arguments before judicial & opposing agents.",
      to: "/courtroom",
      Icon: Landmark,
    },
  ];

  const shortcuts = [
    { ...SERVICE_REGISTRY.find((service) => service.id === "editor")!, label: "Legal Drafting", detail: "Editor & templates" },
    { ...SERVICE_REGISTRY.find((service) => service.id === "case_analysis")!, to: caseAnalysisTo, label: "Case Analysis", detail: "Issues, risk & precedents" },
    { ...SERVICE_REGISTRY.find((service) => service.id === "research")!, label: "Legal Research", detail: "AI & statutory lookup" },
    { ...SERVICE_REGISTRY.find((service) => service.id === "documents")!, label: "Document Management", detail: "All uploaded case files" },
  ];

  const initiallyLoading = dataServiceConnected && cases.status === "loading" && cases.data === undefined;

  const resourceCount =
    savedLibrary.status === "success"
      ? savedLibrary.data.saved.length + savedLibrary.data.uploads.length
      : 0;

  const emptyRecentDocs = (
    <EmptyState
      compact
      className="mt-4"
      icon={<PenTool className="h-4 w-4" />}
      title="No edited documents yet"
      description="Draft petitions, notices, affidavits, or contracts in the Legal Editor to resume them here."
      action={
        <ButtonLink to="/drafting" size="sm" variant="secondary">
          Create Legal Document
        </ButtonLink>
      }
    />
  );

  const emptyLibrary = (
    <EmptyState
      compact
      icon={<BookOpen className="h-4 w-4" />}
      title="No saved legal resources"
      description="Bookmark judgments, statutes, or upload reference papers in Legal Library."
      action={
        <ButtonLink to="/library" size="sm" variant="secondary">
          Open Legal Library
        </ButtonLink>
      }
    />
  );

  return (
    <ContentContainer wide className="py-7 sm:py-9 lg:py-10">
      {/* 1. Welcome Section */}
      <section aria-labelledby="workspace-welcome-heading" className="border-b border-line pb-7">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0 max-w-3xl">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.2em] text-brass">
                <Scale className="h-3.5 w-3.5" aria-hidden />
                {BRAND.fullName}
              </span>
              {user?.organisation && (
                <span className="rounded-[3px] border border-line bg-paper px-2 py-0.5 text-[11px] font-medium text-muted">
                  {user.organisation}
                </span>
              )}
              {activeCase && (
                <Link
                  to={`/cases/${activeCase.id}`}
                  className="inline-flex items-center gap-1.5 rounded-[3px] border border-brass/40 bg-paper px-2.5 py-0.5 text-[11px] font-semibold text-walnut transition-colors hover:border-brass hover:text-ink"
                >
                  Active matter: {activeCase.title}
                  <ChevronRight className="h-3 w-3" aria-hidden />
                </Link>
              )}
            </div>

            <h1 id="workspace-welcome-heading" className="display mt-3 text-[2rem] sm:text-[2.5rem]">
              {firstName ? `Welcome back, ${firstName}` : "Welcome back"}
            </h1>
            <p className="mt-2 font-serif text-[1.15rem] italic text-walnut">
              Your legal workspace is ready.
            </p>
            <p className="mt-2 max-w-2xl text-[14.5px] leading-relaxed text-muted">
              Organize matter dossiers, verify statutes and precedents, draft court-ready instruments, and test arguments in simulation from one unified workspace.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            <ButtonLink
              to="/cases/new"
              size="md"
              leadingIcon={<Plus className="h-4 w-4" aria-hidden />}
            >
              Create New Case
            </ButtonLink>
            <ButtonLink
              to="/drafting"
              size="md"
              variant="secondary"
              leadingIcon={<PenTool className="h-4 w-4" aria-hidden />}
            >
              Open Legal Editor
            </ButtonLink>
          </div>
        </div>

        {/* 2. Legal Intelligence Overview (Real Data Only) */}
        {dataServiceConnected && (
          <div
            aria-label="Legal intelligence overview"
            className="mt-7 grid grid-cols-2 divide-y divide-line-soft rounded-[6px] border border-line bg-paper shadow-paper sm:grid-cols-4 sm:divide-x sm:divide-y-0"
          >
            <Link to="/cases" className="group px-4 py-3.5 transition-colors hover:bg-ivory/60 sm:px-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">Total Cases</p>
              <p className="mt-1 font-serif text-[1.5rem] font-semibold tabular-nums text-ink group-hover:text-brass">
                {cases.status === "success" ? cases.data.total : "—"}
              </p>
            </Link>
            <Link to="/drafting" className="group px-4 py-3.5 transition-colors hover:bg-ivory/60 sm:px-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">Documents Created</p>
              <p className="mt-1 font-serif text-[1.5rem] font-semibold tabular-nums text-ink group-hover:text-brass">
                {recentDocs.status === "success" ? recentDocs.data.total : "—"}
              </p>
            </Link>
            <Link to="/research" className="group px-4 py-3.5 transition-colors hover:bg-ivory/60 sm:px-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">Research Sessions</p>
              <p className="mt-1 font-serif text-[1.5rem] font-semibold tabular-nums text-ink group-hover:text-brass">
                {recentResearch.length}
              </p>
            </Link>
            <Link to="/history" className="group px-4 py-3.5 transition-colors hover:bg-ivory/60 sm:px-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">Recent Activity</p>
              <p className="mt-1 font-serif text-[1.5rem] font-semibold tabular-nums text-ink group-hover:text-brass">
                {activity.status === "success" ? activity.data.total : "—"}
              </p>
            </Link>
          </div>
        )}
      </section>

      {!dataServiceConnected ? (
        <NotConnectedState className="mt-8" />
      ) : initiallyLoading ? (
        <DashboardLoading />
      ) : (
        <div className="mt-8 space-y-10">
          {/* Attention banner when case documents require review */}
          {attentionItems.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-[6px] border border-warning/40 border-l-[3px] border-l-warning bg-warning-soft/80 px-4 py-3 text-[13.5px] text-ink">
              <div className="flex min-w-0 items-center gap-2.5">
                <AlertTriangle className="h-4 w-4 shrink-0 text-warning" aria-hidden />
                <span className="truncate">
                  <strong>
                    {attentionItems.length} {attentionItems.length === 1 ? "case document requires" : "case documents require"} attention:
                  </strong>{" "}
                  {attentionItems[0]?.name}
                  {attentionItems.length > 1 ? ` and ${attentionItems.length - 1} more` : ""}
                </span>
              </div>
              <Link to="/documents" className="shrink-0 text-[12.5px] font-semibold text-walnut hover:underline">
                Review documents →
              </Link>
            </div>
          )}

          {/* 3. Quick Actions */}
          <section aria-labelledby="quick-actions-heading">
            <div className="mb-4 flex items-end justify-between gap-4">
              <div>
                <p className="eyebrow">Practice Launchpad</p>
                <h2 id="quick-actions-heading" className="mt-1 font-serif text-xl text-ink">
                  Quick actions
                </h2>
              </div>
            </div>
            <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
              {quickActions.map(({ title, description, to, Icon, accent }) => (
                <Link
                  key={title}
                  to={to}
                  className={cn(
                    "group flex items-start gap-3.5 rounded-[6px] border p-4 transition-all duration-200 hover:shadow-paper",
                    accent
                      ? "border-courtroom/30 bg-courtroom text-ivory hover:bg-courtroom-deep"
                      : "border-line bg-paper text-ink hover:border-brass/70"
                  )}
                >
                  <span
                    aria-hidden
                    className={cn(
                      "grid h-10 w-10 shrink-0 place-items-center rounded-[4px] border transition-colors",
                      accent
                        ? "border-ivory/20 bg-ivory/10 text-brass-light"
                        : "border-line-soft bg-ivory text-brass group-hover:border-brass/40"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-serif text-[17px] font-semibold leading-snug">{title}</span>
                      <ArrowRight
                        className={cn(
                          "h-4 w-4 shrink-0 transition-transform duration-200 group-hover:translate-x-0.5",
                          accent ? "text-brass-light" : "text-muted group-hover:text-brass"
                        )}
                        aria-hidden
                      />
                    </div>
                    <p
                      className={cn(
                        "mt-1 text-[13px] leading-snug",
                        accent ? "text-ivory/80" : "text-muted"
                      )}
                    >
                      {description}
                    </p>
                  </div>
                </Link>
              ))}
            </div>
          </section>

          {/* 4. Main Workspace Section + 5. Recent Activity */}
          <div className="grid gap-8 lg:grid-cols-12">
            {/* Primary Workspace Column */}
            <div className="space-y-8 lg:col-span-7">
              {/* Recent Cases */}
              <section aria-labelledby="recent-cases-heading" className="rounded-[6px] border border-line bg-paper p-5 shadow-paper sm:p-6">
                <div className="flex items-center justify-between border-b border-line-soft pb-3.5">
                  <div>
                    <p className="eyebrow">Active Docket</p>
                    <h2 id="recent-cases-heading" className="mt-0.5 font-serif text-xl text-ink">
                      Recent cases
                    </h2>
                  </div>
                  <Link to="/cases" className="link-brass">
                    All cases →
                  </Link>
                </div>

                <ResourceBoundary
                  resource={cases}
                  loadingLabel="Loading recent cases"
                  compact
                  isEmpty={(data) => data.items.length === 0}
                  empty={
                    <EmptyState
                      compact
                      className="mt-4"
                      icon={<FolderOpen className="h-4 w-4" />}
                      title="No cases in your workspace yet"
                      description="Create your first case matter to upload documents, run analysis, and chat with grounded citations."
                      action={
                        <ButtonLink to="/cases/new" size="sm">
                          Create New Case
                        </ButtonLink>
                      }
                    />
                  }
                >
                  {(data) => (
                    <ul className="divide-y divide-line-soft">
                      {data.items.slice(0, 4).map((item) => {
                        const court = item.court || item.courtName;
                        return (
                          <li key={item.id} className="py-3.5 first:pt-4 last:pb-1">
                            <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
                              <Link to={`/cases/${item.id}`} className="group min-w-0 flex-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="font-serif text-[17px] font-medium text-ink transition-colors group-hover:text-brass">
                                    {item.title}
                                  </span>
                                  <CaseStatus status={item.status} />
                                </div>
                                <p className="mt-1 truncate text-[12.5px] text-muted">
                                  {[
                                    item.caseNumber,
                                    court,
                                    typeof item.documentCount === "number" ? `${item.documentCount} docs` : null,
                                    item.updatedAt ? `Updated ${formatRelative(item.updatedAt)}` : null,
                                  ]
                                    .filter(Boolean)
                                    .join(" · ") || "Case workspace"}
                                </p>
                              </Link>

                              <div className="flex shrink-0 items-center gap-2">
                                <Link
                                  to={`/cases/${item.id}/chat`}
                                  className="inline-flex items-center gap-1 rounded-[3px] border border-line bg-ivory px-2.5 py-1 text-[12px] font-medium text-ink transition-colors hover:border-brass"
                                >
                                  <MessageSquareText className="h-3.5 w-3.5 text-brass" aria-hidden />
                                  Chat
                                </Link>
                                <Link
                                  to={`/cases/${item.id}`}
                                  className="inline-flex items-center gap-1 rounded-[3px] border border-line bg-paper px-2.5 py-1 text-[12px] font-semibold text-walnut transition-colors hover:border-brass hover:text-ink"
                                >
                                  Open
                                  <ChevronRight className="h-3.5 w-3.5" aria-hidden />
                                </Link>
                              </div>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </ResourceBoundary>
              </section>

              {/* Recently Edited Documents */}
              <section aria-labelledby="recent-docs-heading" className="rounded-[6px] border border-line bg-paper p-5 shadow-paper sm:p-6">
                <div className="flex items-center justify-between border-b border-line-soft pb-3.5">
                  <div>
                    <p className="eyebrow">Drafting Studio</p>
                    <h2 id="recent-docs-heading" className="mt-0.5 font-serif text-xl text-ink">
                      Recently edited documents
                    </h2>
                  </div>
                  <Link to="/drafting" className="link-brass">
                    All drafts →
                  </Link>
                </div>

                <ResourceBoundary
                  resource={recentDocs}
                  loadingLabel="Loading recent drafts"
                  compact
                  isEmpty={(data) => data.items.length === 0}
                  idle={emptyRecentDocs}
                  empty={emptyRecentDocs}
                >
                  {(data) => (
                    <ul className="divide-y divide-line-soft">
                      {data.items.slice(0, 4).map((doc) => (
                        <li key={doc.id}>
                          <Link
                            to={`/drafting/doc/${encodeURIComponent(doc.id)}`}
                            className="group flex items-center justify-between gap-4 py-3.5 transition-colors hover:text-brass"
                          >
                            <div className="flex min-w-0 items-start gap-3">
                              <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-[4px] border border-line-soft bg-ivory text-brass">
                                <FileText className="h-4 w-4" aria-hidden />
                              </span>
                              <div className="min-w-0">
                                <p className="truncate font-serif text-[16px] font-medium text-ink transition-colors group-hover:text-brass">
                                  {doc.title}
                                </p>
                                <p className="mt-0.5 truncate text-[12.5px] text-muted">
                                  {[
                                    DOCUMENT_TYPE_LABELS[doc.documentType] ?? titleCase(doc.documentType),
                                    doc.caseTitle,
                                    `${doc.pageCount} ${doc.pageCount === 1 ? "page" : "pages"}`,
                                    formatRelative(doc.lastOpenedAt || doc.updatedAt),
                                  ]
                                    .filter(Boolean)
                                    .join(" · ")}
                                </p>
                              </div>
                            </div>
                            <ChevronRight className="h-4 w-4 shrink-0 text-muted/60 transition-transform group-hover:translate-x-0.5 group-hover:text-brass" aria-hidden />
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </ResourceBoundary>
              </section>
            </div>

            {/* Secondary Workspace Column: Chats / Research / Library + Chronological Activity */}
            <div className="space-y-8 lg:col-span-5">
              {/* Workspace Sessions & Saved Legal Resources */}
              <section aria-labelledby="workspace-intel-heading" className="rounded-[6px] border border-line bg-paper p-5 shadow-paper sm:p-6">
                <div className="border-b border-line-soft pb-3.5">
                  <p className="eyebrow">Intelligence &amp; Sources</p>
                  <h2 id="workspace-intel-heading" className="mt-0.5 font-serif text-xl text-ink">
                    Sessions &amp; resources
                  </h2>
                  <div role="tablist" aria-label="Workspace sessions and resources" className="mt-3 flex flex-wrap gap-1.5">
                    {(
                      [
                        { id: "chats", label: "Case Chats", count: recentChats.length },
                        { id: "research", label: "Research", count: recentResearch.length },
                        { id: "library", label: "Library", count: resourceCount },
                      ] as const
                    ).map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        role="tab"
                        aria-selected={activeTab === tab.id}
                        onClick={() => setActiveTab(tab.id)}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-[4px] border px-3 py-1.5 text-[12.5px] font-medium transition-colors",
                          activeTab === tab.id
                            ? "border-courtroom bg-courtroom text-ivory"
                            : "border-line bg-ivory text-ink/80 hover:border-brass hover:text-ink"
                        )}
                      >
                        <span>{tab.label}</span>
                        <span
                          className={cn(
                            "rounded-[2px] px-1.5 py-0.2 text-[11px] tabular-nums",
                            activeTab === tab.id ? "bg-ivory/15 text-ivory" : "bg-paper text-muted"
                          )}
                        >
                          {tab.count}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="mt-4">
                  {activeTab === "chats" && (
                    recentChats.length === 0 ? (
                      <EmptyState
                        compact
                        icon={<MessageSquareText className="h-4 w-4" />}
                        title="No recent case chats"
                        description="Start an evidence-grounded AI chat inside any case to see your recent threads here."
                        action={
                          <ButtonLink to={caseChatTo} size="sm" variant="secondary">
                            Open Case Chat
                          </ButtonLink>
                        }
                      />
                    ) : (
                      <ul className="divide-y divide-line-soft">
                        {recentChats.map((chat) => (
                          <li key={chat.caseId}>
                            <Link
                              to={`/cases/${chat.caseId}/chat`}
                              className="group block py-3 transition-colors hover:text-brass"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="truncate font-serif text-[16px] font-medium text-ink group-hover:text-brass">
                                  {chat.caseTitle}
                                </span>
                                <span className="shrink-0 text-[11.5px] text-muted">
                                  {chat.messageCount} {chat.messageCount === 1 ? "msg" : "msgs"}
                                </span>
                              </div>
                              <p className="mt-1 line-clamp-2 text-[12.5px] text-muted">{chat.lastSnippet}</p>
                              {chat.lastTimestamp && (
                                <p className="mt-1 text-[11.5px] text-muted/80">{formatRelative(chat.lastTimestamp)}</p>
                              )}
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )
                  )}

                  {activeTab === "research" && (
                    recentResearch.length === 0 ? (
                      <EmptyState
                        compact
                        icon={<Search className="h-4 w-4" />}
                        title="No recent research sessions"
                        description="Run an AI or statutory search in Legal Research to revisit your recent queries quickly."
                        action={
                          <ButtonLink to="/research" size="sm" variant="secondary">
                            Start Legal Research
                          </ButtonLink>
                        }
                      />
                    ) : (
                      <ul className="divide-y divide-line-soft">
                        {recentResearch.map((session) => (
                          <li key={`${session.caseId ?? "global"}-${session.query}`}>
                            <Link
                              to={session.href}
                              className="group flex items-center justify-between gap-3 py-3 transition-colors hover:text-brass"
                            >
                              <div className="min-w-0 flex-1">
                                <p className="truncate font-serif text-[15.5px] font-medium text-ink group-hover:text-brass">
                                  {session.query}
                                </p>
                                <p className="mt-0.5 text-[12px] text-muted">
                                  {[titleCase(session.mode), session.time].filter(Boolean).join(" · ")}
                                </p>
                              </div>
                              <ChevronRight className="h-4 w-4 shrink-0 text-muted/60 group-hover:text-brass" aria-hidden />
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )
                  )}

                  {activeTab === "library" && (
                    <ResourceBoundary
                      resource={savedLibrary}
                      loadingLabel="Loading legal resources"
                      compact
                      isEmpty={(data) => data.saved.length === 0 && data.uploads.length === 0}
                      idle={emptyLibrary}
                      empty={emptyLibrary}
                    >
                      {(data) => {
                        const combined = [
                          ...data.saved.slice(0, 3).map((d) => ({
                            id: d.doc_id,
                            title: d.title,
                            meta: [d.court, d.citation].filter(Boolean).join(" · ") || "Saved legal source",
                            to: `/library?docId=${encodeURIComponent(d.doc_id)}`,
                          })),
                          ...data.uploads.slice(0, 3).map((u) => ({
                            id: `upload-${u.id}`,
                            title: u.title || u.filename,
                            meta: `${titleCase(u.category)} · Personal library`,
                            to: `/library?docId=${encodeURIComponent(`user-upload:${u.id}`)}`,
                          })),
                        ].slice(0, 4);
                        return (
                          <ul className="divide-y divide-line-soft">
                            {combined.map((item) => (
                              <li key={item.id}>
                                <Link
                                  to={item.to}
                                  className="group flex items-center justify-between gap-3 py-3 transition-colors hover:text-brass"
                                >
                                  <div className="min-w-0 flex-1">
                                    <p className="truncate font-serif text-[15.5px] font-medium text-ink group-hover:text-brass">
                                      {item.title}
                                    </p>
                                    <p className="mt-0.5 truncate text-[12px] text-muted">{item.meta}</p>
                                  </div>
                                  <ChevronRight className="h-4 w-4 shrink-0 text-muted/60 group-hover:text-brass" aria-hidden />
                                </Link>
                              </li>
                            ))}
                          </ul>
                        );
                      }}
                    </ResourceBoundary>
                  )}
                </div>
              </section>

              {/* 6. Recent Activity */}
              <section aria-labelledby="recent-activity-heading" className="rounded-[6px] border border-line bg-paper p-5 shadow-paper sm:p-6">
                <div className="flex items-center justify-between border-b border-line-soft pb-3.5">
                  <div>
                    <p className="eyebrow">Chronology</p>
                    <h2 id="recent-activity-heading" className="mt-0.5 font-serif text-xl text-ink">
                      Recent activity
                    </h2>
                  </div>
                  <Link to="/history" className="link-brass">
                    Full history →
                  </Link>
                </div>

                <div className="mt-4">
                  <ResourceBoundary
                    resource={activity}
                    loadingLabel="Loading recent activity"
                    compact
                    isEmpty={(data) => data.items.length === 0}
                    empty={
                      <div className="flex items-start gap-2.5 py-2 text-[13.5px] text-muted">
                        <Clock3 className="mt-0.5 h-4 w-4 shrink-0 text-brass" aria-hidden />
                        <p>Activity will appear here chronologically as you create cases, update documents, or run research.</p>
                      </div>
                    }
                  >
                    {(data) => <ActivityList entries={data.items} compact />}
                  </ResourceBoundary>
                </div>
              </section>
            </div>
          </div>

          {/* 7. Helpful Shortcuts */}
          <section aria-labelledby="helpful-shortcuts-heading" className="border-t border-line pt-6">
            <div className="mb-3.5 flex items-center justify-between gap-4">
              <h2 id="helpful-shortcuts-heading" className="font-serif text-lg text-ink">
                Helpful shortcuts
              </h2>
              <span className="hidden items-center gap-1.5 text-[12px] text-muted sm:inline-flex">
                <FileSearch className="h-3.5 w-3.5 text-brass" aria-hidden />
                Direct workspace utilities
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {shortcuts.map(({ label, detail, to, Icon }) => (
                <Link
                  key={label}
                  to={to}
                  className="group flex items-center justify-between gap-3 rounded-[4px] border border-line bg-paper px-4 py-3 transition-colors hover:border-brass"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-[3px] border border-line-soft bg-ivory text-brass">
                      <Icon className="h-4 w-4" aria-hidden />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-[13.5px] font-semibold text-ink group-hover:text-brass">{label}</p>
                      <p className="truncate text-[12px] text-muted">{detail}</p>
                    </div>
                  </div>
                  <ChevronRight className="h-4 w-4 shrink-0 text-muted/50 transition-transform group-hover:translate-x-0.5 group-hover:text-brass" aria-hidden />
                </Link>
              ))}
            </div>
          </section>
          <LegalNewsSection />
        </div>
      )}
    </ContentContainer>
  );
}
