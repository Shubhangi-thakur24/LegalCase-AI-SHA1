import { Suspense, createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { EASE, MOTION_DURATIONS, PageTransition } from "@/components/ui/Motion";
import { LoadingState } from "@/components/ui/States";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { usePrivacyLock } from "@/hooks/usePrivacyLock";
import { LockKeyhole } from "lucide-react";

interface ShellContextValue {
  caseTitle: string | null;
  setCaseTitle: (title: string | null) => void;
  documentTitle: string | null;
  setDocumentTitle: (title: string | null) => void;
}

const ShellContext = createContext<ShellContextValue | null>(null);

export function useShell() {
  const context = useContext(ShellContext);
  if (!context) throw new Error("useShell must be used inside <AppShell>.");
  return context;
}

/**
 * Authenticated application shell.
 * Full-width content canvas at all breakpoints with a floating navigation drawer.
 */
export default function AppShell() {
  const [open, setOpen] = useState(false);
  const [caseTitle, setCaseTitle] = useState<string | null>(null);
  const [documentTitle, setDocumentTitle] = useState<string | null>(null);
  const location = useLocation();
  const reduce = useReducedMotion();
  const { isLocked, unlock } = usePrivacyLock();

  const drawerRef = useRef<HTMLDivElement>(null);
  const menuTriggerRef = useRef<HTMLButtonElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const wasOpenRef = useRef(false);

  const closeDrawer = useCallback(() => setOpen(false), []);
  const toggleDrawer = useCallback(() => setOpen((prev) => !prev), []);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (open) {
      wasOpenRef.current = true;
      const frame = window.requestAnimationFrame(() => {
        closeButtonRef.current?.focus();
      });

      const onKeyDown = (event: KeyboardEvent) => {
        if (event.key === "Escape") {
          setOpen(false);
        }
      };

      const onPointerDown = (event: PointerEvent) => {
        const target = event.target as Node | null;
        if (!target) return;
        if (drawerRef.current?.contains(target)) return;
        if (menuTriggerRef.current?.contains(target)) return;
        setOpen(false);
      };

      document.addEventListener("keydown", onKeyDown);
      document.addEventListener("pointerdown", onPointerDown);
      const previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";

      return () => {
        window.cancelAnimationFrame(frame);
        document.removeEventListener("keydown", onKeyDown);
        document.removeEventListener("pointerdown", onPointerDown);
        document.body.style.overflow = previousOverflow;
      };
    }

    if (wasOpenRef.current) {
      wasOpenRef.current = false;
      menuTriggerRef.current?.focus();
    }
    return undefined;
  }, [open]);

  /* Case sub-pages share one entrance so switching tabs does not re-animate the case header. */
  const pageKey = useMemo(() => {
    const segments = location.pathname.split("/").filter(Boolean);
    return segments[0] === "cases" && segments[1] && segments[1] !== "new"
      ? `/cases/${segments[1]}`
      : location.pathname;
  }, [location.pathname]);

  const value = useMemo(
    () => ({ caseTitle, setCaseTitle, documentTitle, setDocumentTitle }),
    [caseTitle, documentTitle]
  );

  return (
    <ShellContext.Provider value={value}>
      <div className="flex min-h-[100dvh] w-full flex-col bg-ivory">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:bg-navy focus:px-4 focus:py-2 focus:text-ivory"
        >
          Skip to content
        </a>

        <Topbar
          menuOpen={open}
          onToggleMenu={toggleDrawer}
          menuButtonRef={menuTriggerRef}
        />

        <main id="main" inert={isLocked} className="w-full min-w-0 flex-1">
          <Suspense fallback={<LoadingState label="Opening workspace" className="py-16" />}>
            <PageTransition routeKey={pageKey}>
              <Outlet />
            </PageTransition>
          </Suspense>
        </main>

        <AnimatePresence>
          {open && (
            <motion.div
              className="fixed inset-0 z-50"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: reduce ? 0 : 0.2 }}
            >
              <div
                aria-hidden="true"
                onClick={closeDrawer}
                className="absolute inset-0 bg-courtroom/30 backdrop-blur-[1.5px]"
              />
              <motion.div
                ref={drawerRef}
                id="app-navigation-drawer"
                role="dialog"
                aria-modal="true"
                aria-label="Primary navigation"
                className="absolute inset-y-0 left-0 w-[304px] max-w-[88vw] pb-[env(safe-area-inset-bottom)] shadow-paper-lg sm:w-[320px]"
                initial={reduce ? false : { x: "-100%" }}
                animate={{ x: 0 }}
                exit={reduce ? undefined : { x: "-100%" }}
                transition={{ duration: reduce ? 0 : MOTION_DURATIONS.sidebar, ease: EASE }}
              >
                <Sidebar
                  onNavigate={closeDrawer}
                  onClose={closeDrawer}
                  closeButtonRef={closeButtonRef}
                />
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
        {isLocked && <div className="lc-backdrop fixed inset-0 z-[100] grid place-items-center bg-ivory/95 p-6 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="workspace-locked-title" onKeyDown={(event) => { if (event.key === "Tab") event.preventDefault(); }}>
          <section className="lc-dialog w-full max-w-md rounded-md border border-line bg-paper p-8 text-center shadow-paper-lg">
            <LockKeyhole className="mx-auto h-7 w-7 text-brass" aria-hidden />
            <h1 id="workspace-locked-title" className="mt-4 font-serif text-3xl text-ink">Workspace locked</h1>
            <p className="mt-2 text-sm leading-relaxed text-muted">Workspace interactions are paused to prevent unintended changes. Your current page and unsaved content remain in place.</p>
            <p className="mt-2 text-xs text-muted">This is a local interaction safeguard, not an authentication boundary.</p>
            <button type="button" autoFocus onClick={unlock} className="mt-6 rounded border border-navy bg-navy px-5 py-2.5 text-sm font-semibold text-ivory transition-colors hover:bg-walnut">Unlock workspace</button>
          </section>
        </div>}
      </div>
    </ShellContext.Provider>
  );
}
