import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { EASE } from "@/components/ui/Motion";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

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
 * Authenticated application frame.
 * Desktop: sidebar | topbar + content. Mobile: topbar with a navigation drawer.
 */
export default function AppShell() {
  const [open, setOpen] = useState(false);
  const [caseTitle, setCaseTitle] = useState<string | null>(null);
  const [documentTitle, setDocumentTitle] = useState<string | null>(null);
  const location = useLocation();
  const reduce = useReducedMotion();

  useEffect(() => setOpen(false), [location.pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open]);

  /* Case sub-pages share one entrance so switching tabs does not re-animate the case header. */
  const pageKey = useMemo(() => {
    const segments = location.pathname.split("/").filter(Boolean);
    return segments[0] === "cases" && segments[1] && segments[1] !== "new" ? `/cases/${segments[1]}` : location.pathname;
  }, [location.pathname]);

  const value = useMemo(
    () => ({ caseTitle, setCaseTitle, documentTitle, setDocumentTitle }),
    [caseTitle, documentTitle]
  );

  return (
    <ShellContext.Provider value={value}>
      <div className="min-h-screen bg-ivory lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:bg-navy focus:px-4 focus:py-2 focus:text-ivory"
        >
          Skip to content
        </a>

        <div className="hidden lg:block">
          <div className="sticky top-0 h-screen">
            <Sidebar />
          </div>
        </div>

        <AnimatePresence>
          {open && (
            <motion.div
              className="fixed inset-0 z-50 lg:hidden"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.25 }}
            >
              <button type="button" aria-label="Close navigation" onClick={() => setOpen(false)} className="absolute inset-0 bg-navy/40" />
              <motion.div
                role="dialog"
                aria-modal="true"
                aria-label="Navigation"
                className="absolute inset-y-0 left-0 w-[280px] max-w-[85vw] shadow-paper-lg"
                initial={reduce ? false : { x: -24, opacity: 0 }}
                animate={{ x: 0, opacity: 1 }}
                exit={reduce ? undefined : { x: -24, opacity: 0 }}
                transition={{ duration: 0.35, ease: EASE }}
              >
                <Sidebar onNavigate={() => setOpen(false)} onClose={() => setOpen(false)} />
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex min-h-screen min-w-0 flex-col">
          <Topbar onOpenMenu={() => setOpen(true)} />
          <main id="main" className="flex-1">
            <motion.div
              key={pageKey}
              initial={reduce ? false : { opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: EASE }}
            >
              <Outlet />
            </motion.div>
          </main>
        </div>
      </div>
    </ShellContext.Provider>
  );
}
