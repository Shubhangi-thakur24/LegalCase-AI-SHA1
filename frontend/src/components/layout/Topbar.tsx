import { useEffect, useState, type RefObject } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpRight, Briefcase, ChevronRight, LoaderCircle, LockKeyhole, Menu, Search, Settings2, UnlockKeyhole } from "lucide-react";
import { useLanguage, type UiLanguage } from "@/services/preferences";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useTranslation } from "@/context/LanguageContext";
import type { TranslationKey } from "@/i18n/translations";
import { cn } from "@/utils/cn";
import { AuthStatus } from "@/components/auth/AuthStatus";
import { Wordmark } from "@/components/Navbar";
import { DropdownFrame } from "@/components/ui/Motion";
import { usePrivacyLock } from "@/hooks/usePrivacyLock";
import { useShell } from "./AppShell";
import { ServiceSearch } from "./ServiceSearch";

const LABELS: Record<string, TranslationKey> = {
  dashboard: "nav_home",
  cases: "nav_cases",
  documents: "nav_documents",
  library: "nav_legal_library",
  drafting: "nav_drafting_studio",
  editor: "nav_drafting_studio",
  research: "nav_legal_research",
  courtroom: "nav_courtroom",
  history: "nav_history",
  profile: "nav_profile",
  settings: "nav_settings",
  chat: "tab_chat",
  analysis: "tab_analysis",
  similar: "tab_similar",
  team: "tab_team",
  timeline: "tab_timeline",
  export: "tab_export",
  archive: "tab_archive",
};

interface Crumb {
  label: string;
  to: string;
}

function buildCrumbs(pathname: string, caseTitle: string | null, documentTitle: string | null, t: (key: TranslationKey) => string): Crumb[] {
  const segments = pathname.split("/").filter(Boolean);
  if (segments.length === 0) return [{ label: t("nav_home"), to: "/dashboard" }];
  const label = (segment: string) => LABELS[segment] ? t(LABELS[segment]) : segment;
  const crumbs: Crumb[] = [{ label: label(segments[0]), to: `/${segments[0]}` }];

  if (segments[0] === "cases" && segments[1]) {
    if (segments[1] === "new") {
      crumbs.push({ label: t("new_case"), to: "/cases/new" });
      return crumbs;
    }
    const caseBase = `/cases/${segments[1]}`;
    crumbs.push({ label: caseTitle ?? t("case_workspace"), to: caseBase });
    if (segments[2]) crumbs.push({ label: label(segments[2]), to: `${caseBase}/${segments[2]}` });
    if (segments[2] === "documents" && segments[3]) crumbs.push({ label: documentTitle ?? t("nav_documents"), to: pathname });
    if (segments[2] === "courtroom" && segments[3]) crumbs.push({ label: t("scorecard"), to: pathname });
  }
  return crumbs;
}

function LanguageToggle({ language, onChange }: { language: UiLanguage; onChange: (language: UiLanguage) => void }) {
  return (
    <div role="group" aria-label="Interface language" className="flex shrink-0 items-center rounded border border-line bg-paper p-0.5 text-[11px] font-semibold sm:text-[11.5px]">
      <button
        type="button"
        aria-pressed={language === "en"}
        onClick={() => onChange("en")}
        className={cn("rounded-xs px-1.5 py-1 transition-colors duration-200 sm:px-2.5", language === "en" ? "bg-navy text-ivory shadow-xs" : "text-ink/70 hover:text-ink")}
      >
        EN
      </button>
      <button
        type="button"
        aria-pressed={language === "hi"}
        onClick={() => onChange("hi")}
        lang="hi"
        className={cn("rounded-xs px-1.5 py-1 font-devanagari text-[11px] transition-colors duration-200 sm:px-2.5 sm:text-[12px]", language === "hi" ? "bg-navy text-ivory shadow-xs" : "text-ink/70 hover:text-ink")}
      >
        हिन्दी
      </button>
    </div>
  );
}

export function Topbar({
  menuOpen,
  onToggleMenu,
  menuButtonRef,
}: {
  menuOpen: boolean;
  onToggleMenu: () => void;
  menuButtonRef?: RefObject<HTMLButtonElement | null>;
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const { caseTitle, documentTitle } = useShell();
  const { activeCaseId, activeCase, cases, loadingCases, setActiveMatter } = useActiveMatter();
  const [language, setLanguage] = useLanguage();
  const { t } = useTranslation();
  const { enabled: privacyLockEnabled, isLocked, lock: lockWorkspace } = usePrivacyLock();
  const [searchOpen, setSearchOpen] = useState(false);
  const [confirmLock, setConfirmLock] = useState(false);
  const crumbs = buildCrumbs(location.pathname, caseTitle, documentTitle, t);

  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      if (!isLocked && (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", onShortcut);
    return () => window.removeEventListener("keydown", onShortcut);
  }, [isLocked]);

  const matterOptions =
    activeCase && !cases.some((item) => item.id === activeCase.id)
      ? [{ id: activeCase.id, title: activeCase.title }, ...cases]
      : activeCaseId && !activeCase && !cases.some((item) => item.id === activeCaseId)
        ? [{ id: activeCaseId, title: language === "hi" ? "वाद लोड हो रहा है…" : "Loading matter…" }, ...cases]
        : cases;

  const handleMatterChange = (nextId: string) => {
    const id = nextId || null;
    setActiveMatter(id);
    if (id && location.pathname.startsWith("/cases/") && location.pathname !== "/cases/new") {
      navigate(`/cases/${id}`);
    }
  };

  return (
    <header inert={isLocked} className="sticky top-0 z-30 border-b border-line bg-paper/95 backdrop-blur-md">
      <div className="flex h-[64px] w-full items-center gap-1 px-2 sm:gap-3 sm:px-6 lg:px-8">
        <button
          ref={menuButtonRef}
          type="button"
          onClick={onToggleMenu}
          aria-expanded={menuOpen}
          aria-controls="app-navigation-drawer"
          aria-label={menuOpen ? t("close_navigation") : t("open_navigation")}
          className={cn(
            "grid h-11 w-11 shrink-0 place-items-center rounded-[4px] border bg-paper text-ink transition-colors sm:h-9 sm:w-9",
            menuOpen ? "border-brass bg-ivory text-walnut" : "border-line hover:border-brass"
          )}
        >
          <Menu className="h-4 w-4" aria-hidden />
        </button>

        <div className="min-w-0 shrink-0">
          <Wordmark to="/dashboard" />
        </div>

        <span aria-hidden className="hidden h-5 w-px bg-line lg:block" />

        <nav aria-label="Breadcrumb" className="hidden min-w-0 flex-1 lg:block">
          <ol className="flex items-center gap-1.5 text-[12.5px]">
            {crumbs.map((crumb, index) => {
              const last = index === crumbs.length - 1;
              return (
                <li key={`${crumb.to}-${index}`} className="flex min-w-0 items-center gap-1.5">
                  {last ? (
                    <span aria-current="page" className="max-w-[260px] truncate font-semibold text-ink" title={crumb.label}>
                      {crumb.label}
                    </span>
                  ) : (
                    <>
                      <Link to={crumb.to} className="max-w-[180px] truncate text-muted transition-colors hover:text-ink" title={crumb.label}>
                        {crumb.label}
                      </Link>
                      <ChevronRight aria-hidden className="h-3.5 w-3.5 shrink-0 text-muted/60" />
                    </>
                  )}
                </li>
              );
            })}
          </ol>
        </nav>

        <div className="flex-1 lg:hidden" />

        <div className="hidden h-9 max-w-[185px] shrink-0 items-center rounded-[4px] border border-line bg-paper pl-2.5 pr-1 transition-colors focus-within:border-courtroom focus-within:ring-2 focus-within:ring-brass/25 hover:border-brass/60 sm:flex lg:max-w-[220px]">
          <Briefcase className="mr-1.5 h-3.5 w-3.5 shrink-0 text-brass" aria-hidden />
          <select
            aria-label={t("active_matter")}
            value={activeCaseId ?? ""}
            onChange={(event) => handleMatterChange(event.target.value)}
            title={activeCase?.title ?? t("active_matter")}
            className="h-full min-w-0 flex-1 truncate bg-transparent pr-1 text-[12.5px] font-medium text-ink outline-none"
          >
            <option value="">{activeCaseId ? t("clear_active_matter") : loadingCases ? t("loading_matters") : t("no_active_matter")}</option>
            {matterOptions.map((item) => (
              <option key={item.id} value={item.id}>
                {item.title}
              </option>
            ))}
          </select>
          {loadingCases && <LoaderCircle className="h-3.5 w-3.5 shrink-0 animate-spin text-brass" aria-label={t("loading_matters")} />}
          {activeCaseId && (
            <Link
              to={`/cases/${activeCaseId}`}
              aria-label={t("open_active_matter")}
              title={t("open_active_matter")}
              className="ml-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-[3px] text-muted transition-colors hover:bg-ivory hover:text-ink"
            >
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
            </Link>
          )}
        </div>

        <button type="button" onClick={() => setSearchOpen(true)} aria-label="Search services and tools" className="hidden h-9 w-52 items-center gap-2 rounded-[4px] border border-line bg-paper px-3 text-left text-[13px] text-muted transition-colors hover:border-brass focus-visible:outline-2 focus-visible:outline-brass md:flex xl:w-72">
          <Search className="h-4 w-4" aria-hidden />
          <span className="flex-1 truncate font-serif italic">{language === "hi" ? "सेवाएँ, उपकरण व कार्यक्षेत्र खोजें…" : "Search services, tools and workspace..."}</span>
          <kbd className="hidden rounded border border-line px-1 text-[10px] xl:block">Ctrl/⌘ K</kbd>
        </button>
        <button type="button" onClick={() => setSearchOpen(true)} aria-label="Search services and tools" className="grid h-11 w-11 shrink-0 place-items-center rounded-[4px] border border-line bg-paper text-ink transition-colors hover:border-brass md:hidden md:h-9 md:w-9">
          <Search className="h-4 w-4" aria-hidden />
        </button>

        <div className="hidden min-[360px]:block">
          <LanguageToggle language={language} onChange={setLanguage} />
        </div>

        {privacyLockEnabled && <div className="relative hidden sm:block">
          <button type="button" onClick={() => setConfirmLock((value) => !value)} aria-label={isLocked ? "Workspace is locked" : "Lock workspace"} title={isLocked ? "Workspace locked" : "Lock workspace"} aria-expanded={confirmLock} className="grid h-9 w-9 shrink-0 place-items-center rounded-[4px] border border-line bg-paper text-ink transition-colors hover:border-brass hover:text-brass">
            {isLocked ? <LockKeyhole className="h-4 w-4" aria-hidden /> : <UnlockKeyhole className="h-4 w-4" aria-hidden />}
          </button>
          <DropdownFrame
            open={confirmLock && !isLocked}
            role="dialog"
            ariaLabel="Lock workspace"
            className="absolute right-0 z-50 mt-2 w-64 rounded border border-line bg-paper p-4 text-left shadow-paper-lg"
          >
            <p className="text-sm font-semibold text-ink">{language === "hi" ? "कार्यक्षेत्र लॉक करें?" : "Lock this workspace?"}</p><p className="mt-1 text-xs leading-relaxed text-muted">{language === "hi" ? "यह स्थानीय सुरक्षा अनलॉक करने तक स्क्रीन लॉक रखती है।" : "This local safeguard blocks interaction until you explicitly unlock it. It does not replace account security."}</p>
            <div className="mt-3 flex justify-end gap-2"><button type="button" onClick={() => setConfirmLock(false)} className="rounded px-2.5 py-1.5 text-xs text-muted transition-colors hover:bg-ivory">{t("cancel")}</button><button type="button" onClick={() => { lockWorkspace(); setConfirmLock(false); }} className="rounded bg-navy px-2.5 py-1.5 text-xs font-semibold text-ivory transition-colors hover:bg-courtroom-deep">{language === "hi" ? "कार्यक्षेत्र लॉक करें" : "Lock workspace"}</button></div>
          </DropdownFrame>
        </div>}

        <Link
          to="/settings"
          aria-label={t("nav_settings")}
          title={t("nav_settings")}
          className="hidden h-9 w-9 shrink-0 place-items-center rounded-[4px] border border-line bg-paper text-ink transition-colors hover:border-brass hover:text-brass sm:grid"
        >
          <Settings2 className="h-4 w-4" aria-hidden />
        </Link>

        <AuthStatus />
      </div>
      {searchOpen && <ServiceSearch onClose={() => setSearchOpen(false)} />}
    </header>
  );
}
