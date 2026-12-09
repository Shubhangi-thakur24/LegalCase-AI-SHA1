import { useMemo, useState, type ComponentType } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  BookOpen,
  ChevronRight,
  FolderOpen,
  MessageSquareText,
  Plus,
  Scale,
  Search,
  PenTool,
} from "lucide-react";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { fetchPersonalLibraryUploads, fetchSavedLibraryDocuments } from "@/api/library";
import { dataServiceConnected, documentUploadAvailable } from "@/api/client";
import { BRAND } from "@/content/brand";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useAuth } from "@/hooks/useAuth";
import { useResource } from "@/hooks/useResource";
import { resolveCaseSubroute } from "@/components/layout/navigation";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { LegalNewsSection } from "@/components/dashboard/LegalNewsSection";
import { CaseStatus } from "@/components/legal/Badges";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, NotConnectedState, ResourceBoundary } from "@/components/ui/States";
import { cn } from "@/utils/cn";
import { formatRelative, titleCase } from "@/utils/format";
import { readRecentCaseChats, readRecentResearchSessions } from "@/utils/workspaceSnapshots";
import { ThreeJusticeIcon } from "@/components/ui/ThreeJusticeIcon";
import { useLanguage } from "@/services/preferences";

const DOCUMENT_REFRESH_MS = 60_000;

type IntelligenceTab = "chats" | "research" | "library";

interface QuickAction {
  title: string;
  to: string;
  Icon: ComponentType<{ className?: string }>;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [appLang] = useLanguage();
  const hindi = appLang === "hi";
  const { activeCaseId, activeCase } = useActiveMatter();
  const [activeTab, setActiveTab] = useState<IntelligenceTab>("chats");

  const cases = useResource(
    (signal) => casesApi.list({ pageSize: 20, signal }),
    [],
    { enabled: dataServiceConnected, subject: "your cases" }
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
  const firstName = user?.fullName?.trim().split(/\s+/)[0];
  const resourceCount = savedLibrary.status === "success"
    ? savedLibrary.data.saved.length + savedLibrary.data.uploads.length
    : 0;

  const quickActions: QuickAction[] = [
    {
      title: hindi ? "नया वाद बनाएँ" : "Create New Case",
      to: "/cases/new",
      Icon: Plus,
    },
    {
      title: hindi ? "वाद संवाद खोलें" : "Open Case Chat",
      to: caseChatTo,
      Icon: MessageSquareText,
    },
    {
      title: hindi ? "विधिक शोध शुरू करें" : "Start Legal Research",
      to: "/research",
      Icon: Search,
    },
    { title: hindi ? "विधिक पुस्तकालय खोलें" : "Open Legal Library", to: "/library", Icon: BookOpen },
  ];

  const emptyLibrary = (
    <EmptyState
      compact
      icon={<BookOpen className="h-4 w-4" />}
      title={hindi ? "कोई सहेजा गया विधिक संसाधन नहीं" : "No saved legal resources"}
      description={hindi ? "विधिक पुस्तकालय में निर्णय, अधिनियम या शोध पत्र सहेजें।" : "Bookmark judgments, statutes, or upload reference papers in Legal Library."}
      action={
        <ButtonLink to="/library" size="sm" variant="secondary">
          {hindi ? "पुस्तकालय खोलें" : "Open Legal Library"}
        </ButtonLink>
      }
    />
  );

  return (
    <ContentContainer wide className="py-3 sm:py-4 lg:py-4">
      {/* 1. Welcome Section */}
      <section aria-labelledby="workspace-welcome-heading" className="border-b border-line pb-3">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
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
                  Active: {activeCase.title}
                  <ChevronRight className="h-3 w-3" aria-hidden />
                </Link>
              )}
            </div>

            <div className="mt-1 flex items-center gap-2.5 sm:gap-3">
              <ThreeJusticeIcon size={64} className="h-10 w-10 sm:h-14 sm:w-14" />
              <div className="min-w-0">
                <h1 id="workspace-welcome-heading" className="display text-[1.7rem] sm:text-[2rem]">
                  {hindi
                    ? (firstName ? `वापस स्वागत है, ${firstName}` : "वापस स्वागत है")
                    : (firstName ? `Welcome back, ${firstName}` : "Welcome back")}
                </h1>
                <p className="mt-1 font-serif text-base italic text-walnut">
                  {hindi ? "आपका विधिक कार्यक्षेत्र तैयार है।" : "Your legal workspace is ready."}
                </p>
              </div>
            </div>
            <p className="mt-1 hidden max-w-2xl text-[13px] leading-relaxed text-muted sm:block lg:hidden">
              {hindi
                ? "वाद फाइलें व्यवस्थित करें, धाराएँ व नज़ीरें जाँचें, न्यायालय-तैयार ड्राफ्ट बनाएं और सिमुलेशन में तर्क परखें।"
                : "Organize matter dossiers, verify statutes and precedents, draft court-ready instruments, and test arguments in simulation from one unified workspace."}
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            <ButtonLink
              to="/cases/new"
              size="md"
              leadingIcon={<Plus className="h-4 w-4" aria-hidden />}
            >
              {hindi ? "नया वाद बनाएँ" : "Create New Case"}
            </ButtonLink>
            <ButtonLink
              to="/drafting"
              size="md"
              variant="secondary"
              leadingIcon={<PenTool className="h-4 w-4" aria-hidden />}
            >
              {hindi ? "विधिक संपादक खोलें" : "Open Legal Editor"}
            </ButtonLink>
          </div>
        </div>

        <div className="mt-3"><LegalNewsSection /></div>

        {/* 2. Legal Intelligence Overview (Real Data Only) */}
        {dataServiceConnected && (
          <div
            aria-label="Legal intelligence overview"
            className="mt-3 grid grid-cols-2 gap-px overflow-hidden rounded-[6px] border border-line bg-line-soft shadow-paper"
          >
            <Link to="/cases" className="group bg-paper px-3 py-2 transition-colors hover:bg-ivory/60 sm:px-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">{hindi ? "कुल वाद" : "Total Cases"}</p>
              <p className="mt-1 font-serif text-[1.5rem] font-semibold tabular-nums text-ink group-hover:text-brass">
                {cases.status === "success" ? cases.data.total : "—"}
              </p>
            </Link>
            <Link to="/research" className="group bg-paper px-3 py-2 transition-colors hover:bg-ivory/60 sm:px-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">{hindi ? "शोध सत्र" : "Research Sessions"}</p>
              <p className="mt-1 font-serif text-[1.5rem] font-semibold tabular-nums text-ink group-hover:text-brass">{recentResearch.length}</p>
            </Link>
          </div>
        )}

        <nav aria-label="Dashboard shortcuts" className="mt-2 flex gap-2 overflow-x-auto pb-1">
          {quickActions.slice(0, 4).map(({ title, to, Icon }) => <Link key={title} to={to} className="inline-flex shrink-0 items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 text-xs font-medium text-ink hover:border-brass"><Icon className="h-3.5 w-3.5 text-brass" aria-hidden />{title}</Link>)}
        </nav>
      </section>

      {!dataServiceConnected ? (
        <NotConnectedState className="mt-4" />
      ) : (
        <div className="mt-3 space-y-3">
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

          {/* Main Workspace */}
          <div className="grid items-stretch gap-3 lg:grid-cols-2">
            {/* Primary Workspace Column */}
            <div className="min-w-0">
              {/* Recent Cases */}
              <section aria-labelledby="recent-cases-heading" className="flex h-full min-w-0 flex-col rounded-[6px] border border-line bg-paper p-4 shadow-paper">
                <div className="flex items-center justify-between border-b border-line-soft pb-3.5">
                  <div>
                    <p className="eyebrow">{hindi ? "सक्रिय वाद-सूची" : "Active Docket"}</p>
                    <h2 id="recent-cases-heading" className="mt-0.5 font-serif text-xl text-ink">
                      {hindi ? "हाल के वाद" : "Recent cases"}
                    </h2>
                  </div>
                  <Link to="/cases" className="link-brass">
                    {hindi ? "सभी वाद →" : "All cases →"}
                  </Link>
                </div>

                <ResourceBoundary
                  resource={cases}
                  loadingLabel={hindi ? "हाल के वाद लोड हो रहे हैं" : "Loading recent cases"}
                  compact
                  isEmpty={(data) => data.items.length === 0}
                  empty={
                    <EmptyState
                      compact
                      className="mt-4"
                      icon={<FolderOpen className="h-4 w-4" />}
                      title={hindi ? "अभी कोई वाद नहीं है" : "No cases in your workspace yet"}
                      description={hindi ? "दस्तावेज़ अपलोड व एआई विश्लेषण के लिए अपना पहला वाद बनाएं।" : "Create your first case matter to upload documents, run analysis, and chat with grounded citations."}
                      action={
                        <ButtonLink to="/cases/new" size="sm">
                          {hindi ? "नया वाद बनाएँ" : "Create New Case"}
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

            </div>

            {/* Secondary Workspace Column: Chats / Research / Library */}
            <div className="min-w-0">
              {/* Workspace Sessions & Saved Legal Resources */}
              <section aria-labelledby="workspace-intel-heading" className="flex h-full min-w-0 flex-col rounded-[6px] border border-line bg-paper p-4 shadow-paper">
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

            </div>
          </div>
        </div>
      )}
    </ContentContainer>
  );
}
