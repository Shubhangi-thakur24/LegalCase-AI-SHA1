import { createContext, useContext, useEffect } from "react";
import { Link, NavLink, Outlet, useLocation, useParams } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { casesApi } from "@/api/cases";
import type { CaseDetail } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { cn } from "@/utils/cn";
import { formatRelative, isValidDate } from "@/utils/format";
import { EASE } from "@/components/ui/Motion";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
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

const TABS = [
  { label: "Overview", path: "", end: true },
  { label: "Documents", path: "documents" },
  { label: "Analytics", path: "analytics" },
  { label: "Export", path: "export" },
  { label: "Archive & restore", path: "archive" },
  { label: "Team", path: "team" },
  { label: "Timeline", path: "timeline" },
  { label: "Analysis", path: "analysis" },
  { label: "Similar Cases", path: "similar-cases" },
  { label: "Chat", path: "chat" },
  { label: "Courtroom", path: "courtroom" },
];

export default function CaseWorkspaceLayout() {
  const { caseId = "" } = useParams();
  const location = useLocation();
  const reduce = useReducedMotion();
  const { setCaseTitle } = useShell();
  const { setActiveMatter } = useActiveMatter();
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
                <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
                  <ButtonLink to={`/cases/${caseId}/documents`} size="sm" variant="secondary" className="w-full sm:w-auto">
                    Upload document
                  </ButtonLink>
                  <ButtonLink to={`/cases/${caseId}/chat`} size="sm" className="w-full sm:w-auto">
                    Ask about this case
                  </ButtonLink>
                </div>
              </div>

              <nav aria-label="Case sections" className="no-scrollbar -mb-px flex gap-6 overflow-x-auto">
                {TABS.map((tab) => (
                  <NavLink
                    key={tab.label}
                    to={tab.path ? `/cases/${caseId}/${tab.path}` : `/cases/${caseId}`}
                    end={tab.end}
                    className={({ isActive }) =>
                      cn(
                        "whitespace-nowrap border-b-2 pb-3 text-[13px] font-semibold tracking-[0.02em] transition-colors duration-300",
                        isActive ? "border-brass text-ink" : "border-transparent text-muted hover:text-ink"
                      )
                    }
                  >
                    {tab.label}
                  </NavLink>
                ))}
              </nav>
            </header>

            <motion.div
              key={location.pathname}
              initial={reduce ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, ease: EASE }}
              className="pt-8"
            >
              <Outlet />
            </motion.div>
          </CaseContext.Provider>
        )}
      </ResourceBoundary>
    </ContentContainer>
  );
}
