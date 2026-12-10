import { Suspense, createContext, useContext, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { casesApi } from "@/api/cases";
import type { CaseDetail } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useTranslation } from "@/context/LanguageContext";
import type { TranslationKey } from "@/i18n/translations";
import { cn } from "@/utils/cn";
import { formatRelative, isValidDate } from "@/utils/format";
import { DropdownFrame, EASE, PageTransition } from "@/components/ui/Motion";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, LoadingState, ResourceBoundary } from "@/components/ui/States";
import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";
import { AccessRestrictedState } from "@/components/auth/states/AccessRestricted";
import { CaseStatus, PrivacyBadge } from "@/components/legal/Badges";
import { ContentContainer } from "./ContentContainer";
import { useShell } from "./AppShell";

const CaseContext = createContext<CaseDetail | null>(null);

/** The current case, available to every page under /cases/:caseId. */
export function useCase(): CaseDetail {
  const value = useContext(CaseContext);
  if (!value) throw new Error("useCase must be used inside the case workspace.");
  return value;
}

const PRIMARY_TABS: Array<{ label: TranslationKey; path: string; end?: boolean }> = [
  { label: "tab_overview", path: "", end: true },
  { label: "tab_documents", path: "documents" },
  { label: "tab_analysis", path: "analysis" },
  { label: "nav_drafting_studio", path: "editor" },
  { label: "tab_chat", path: "chat" },
  { label: "tab_courtroom", path: "courtroom" },
];
const SECONDARY_TABS: Array<{ label: TranslationKey; path: string }> = [
  { label: "tab_analytics", path: "analytics" },
  { label: "tab_similar", path: "similar-cases" },
  { label: "tab_timeline", path: "timeline" },
  { label: "tab_team", path: "team" },
  { label: "tab_export", path: "export" },
  { label: "tab_archive", path: "archive" },
];

export default function CaseWorkspaceLayout() {
  const { caseId = "" } = useParams();
  const location = useLocation();
  const { t } = useTranslation();
  const { setCaseTitle } = useShell();
  const { setActiveMatter } = useActiveMatter();
  const moreMenuRef = useRef<HTMLDivElement>(null);
  const [moreOpen, setMoreOpen] = useState(false);

  useEffect(() => {
    setMoreOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!moreOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      if (moreMenuRef.current && !moreMenuRef.current.contains(event.target as Node)) {
        setMoreOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMoreOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [moreOpen]);
  const resource = useResource((signal) => casesApi.get(caseId, signal), [caseId], { subject: "this case" });
  const title = resource.data?.title ?? null;
  const loadedCaseId = resource.data?.id ?? null;

  useEffect(() => {
    setCaseTitle(title);
    return () => setCaseTitle(null);
  }, [title, setCaseTitle]);

  useEffect(() => {
    if (loadedCaseId) setActiveMatter(loadedCaseId);
  }, [loadedCaseId, setActiveMatter]);

  return (
    <ContentContainer>
      <ResourceBoundary
        resource={resource}
        loadingLabel="Opening case"
        loading={<LegalObjectLoader label="Opening case" detail="Retrieving this case and confirming access." />}
        notFound={
          <EmptyState
            title="Case not found"
            description="This case does not exist, has been removed, or is not available to your account."
            action={
              <ButtonLink to="/cases" size="sm" variant="secondary">
                Back to cases
              </ButtonLink>
            }
          />
        }
        forbidden={<AccessRestrictedState resource="this case" />}
      >
        {(detail) => (
          <CaseContext.Provider value={detail}>
            <header className="border-b border-line">
              <Link to="/cases" className="mb-4 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink">
                ← Cases
              </Link>
              <div className="flex flex-col gap-5 pb-5 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 max-w-3xl">
                  <p className="eyebrow">
                    {detail.caseNumber ? `Case · ${detail.caseNumber}` : "Case workspace"}
                    {detail.court && <span className="ml-2 font-medium normal-case tracking-normal text-muted">· {detail.court}</span>}
                  </p>
                  <h1 className="display mt-2 break-words text-[1.8rem] sm:text-[2.2rem]">{detail.title}</h1>
                  <div className="mt-3 flex flex-wrap items-center gap-2 text-[12.5px] text-muted">
                    <CaseStatus status={detail.status} />
                    {(detail.securityLevel || detail.security_level || detail.privacy) && (
                      <PrivacyBadge level={detail.securityLevel || detail.security_level || detail.privacy || "PRIVATE"} />
                    )}
                    {detail.caseType && <span>{detail.caseType}</span>}
                    {isValidDate(detail.updatedAt) && <span>Updated {formatRelative(detail.updatedAt)}</span>}
                  </div>
                </div>
                <div className="flex w-full shrink-0 flex-col gap-2 sm:w-auto sm:flex-row">
                  <ButtonLink to={`/cases/${caseId}/documents`} size="sm" variant="secondary" className="w-full whitespace-nowrap sm:w-auto">
                    Upload document
                  </ButtonLink>
                  <ButtonLink to={`/cases/${caseId}/chat`} size="sm" className="w-full whitespace-nowrap sm:w-auto">
                    Ask about this case
                  </ButtonLink>
                </div>
              </div>

              <nav aria-label="Case sections" className="-mb-px flex flex-wrap items-center gap-x-6 gap-y-2">
                {PRIMARY_TABS.map((tab) => (
                  <NavLink
                    key={tab.path}
                    to={tab.path ? `/cases/${caseId}/${tab.path}` : `/cases/${caseId}`}
                    end={tab.end}
                    className={({ isActive }) =>
                      cn(
                        "relative whitespace-nowrap pb-3 text-[13px] font-semibold tracking-[0.02em] transition-colors duration-200",
                        isActive ? "text-ink" : "text-muted hover:text-ink"
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {t(tab.label)}
                        {isActive && (
                          <motion.span
                            layoutId="case-workspace-tab-indicator"
                            transition={{ duration: 0.24, ease: EASE }}
                            aria-hidden="true"
                            className="absolute inset-x-0 bottom-0 h-[2px] rounded-full bg-brass"
                          />
                        )}
                      </>
                    )}
                  </NavLink>
                ))}
                <div ref={moreMenuRef} className="relative shrink-0">
                  <button
                    type="button"
                    aria-expanded={moreOpen}
                    onClick={() => setMoreOpen((v) => !v)}
                    className="inline-flex items-center gap-1 cursor-pointer border-b-2 border-transparent pb-3 text-[13px] font-semibold text-muted transition-colors duration-200 hover:text-ink focus-visible:outline-2 focus-visible:outline-brass"
                  >
                    {t("tab_more_sections")} <span aria-hidden="true" className={cn("inline-block transition-transform duration-200", moreOpen && "rotate-180")}>⌄</span>
                  </button>
                  <DropdownFrame
                    open={moreOpen}
                    className="absolute right-0 top-full z-20 mt-1 min-w-48 rounded border border-line bg-paper p-1 shadow-paper"
                  >
                    {SECONDARY_TABS.map((tab) => (
                      <NavLink key={tab.path} to={`/cases/${caseId}/${tab.path}`} className={({ isActive }) => cn("block rounded px-3 py-2 text-[12.5px] transition-colors duration-150", isActive ? "bg-ivory font-semibold text-ink" : "text-muted hover:bg-ivory hover:text-ink")}>
                        {t(tab.label)}
                      </NavLink>
                    ))}
                  </DropdownFrame>
                </div>
              </nav>
            </header>

            <Suspense fallback={<LoadingState compact label="Loading case section" className="py-12" />}>
              <PageTransition routeKey={location.pathname} className="pt-8">
                <Outlet />
              </PageTransition>
            </Suspense>
          </CaseContext.Provider>
        )}
      </ResourceBoundary>
    </ContentContainer>
  );
}
