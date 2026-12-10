import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { cn } from "@/utils/cn";
import { EASE, useMotionSafe } from "./ui/Motion";
import { useAuth } from "@/hooks/useAuth";
import { AuthStatus } from "./auth/AuthStatus";
import { BRAND } from "@/content/brand";
import { accountExit } from "@/utils/entryExperience";

const links = [
  { label: "Features", href: "#features" },
  { label: "Workflow", href: "#how-it-works" },
  { label: "Intelligence", href: "#intelligence" },
  { label: "Courtroom", href: "#courtroom" },
  { label: "FAQs", href: "#faq" },
];

export function Wordmark({ light = false, to = "/" }: { light?: boolean; to?: string }) {
  return (
    <Link
      to={to}
      className="group flex items-center gap-2 sm:gap-2.5"
      aria-label={`${BRAND.fullName} — home`}
    >
      <span
        className={cn(
          "relative grid h-7 w-7 shrink-0 place-items-center border sm:h-8 sm:w-8",
          light ? "border-ivory/30" : "border-line"
        )}
        aria-hidden
      >
        <span className={cn("h-2.5 w-2.5 rotate-45 border sm:h-3 sm:w-3", light ? "border-brass-light" : "border-brass")} />
        <span className={cn("absolute h-1 w-1 rounded-full", light ? "bg-ivory" : "bg-navy")} />
      </span>
      <span className="flex items-baseline gap-1 sm:gap-1.5">
        <span
          className={cn(
            "font-serif text-[1.12rem] font-semibold leading-none tracking-tight sm:text-[1.35rem]",
            light ? "text-ivory" : "text-ink"
          )}
        >
          {BRAND.name}
        </span>
        <span
          className={cn(
            "font-sans text-[10px] font-bold tracking-[0.2em]",
            light ? "text-brass-light" : "text-brass"
          )}
        >
          AI
        </span>
      </span>
    </Link>
  );
}

export default function Navbar({ entranceReady = true }: { entranceReady?: boolean }) {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const safe = useMotionSafe();
  const { status, user, signOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [accountError, setAccountError] = useState("");
  const [accountBusy, setAccountBusy] = useState(false);
  const signedIn = status === "authenticated" && Boolean(user);

  const endSession = async (switchAccount: boolean) => {
    setAccountBusy(true);
    setAccountError("");
    try {
      await signOut();
      setOpen(false);
      const destination = accountExit(switchAccount, location.pathname, location.search);
      navigate(destination.path, { replace: true, state: destination.state });
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : "Sign out failed. Check your connection and try again.");
    } finally { setAccountBusy(false); }
  };

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open]);

  return (
    <header className="fixed inset-x-0 top-0 z-50">
      <motion.div
        initial={safe ? { y: -24, opacity: 0 } : false}
        animate={entranceReady || !safe ? { y: 0, opacity: 1 } : { y: -24, opacity: 0 }}
        transition={{ duration: safe ? 0.7 : 0, ease: EASE, delay: safe ? 0.1 : 0 }}
        className={cn(
          "relative z-50 mx-auto transition-all duration-500",
          scrolled ? "mt-3 max-w-[1200px] px-3 sm:px-5" : "mt-0 max-w-none px-0"
        )}
        style={{ transitionTimingFunction: "cubic-bezier(0.22,1,0.36,1)" }}
      >
        <div
          className={cn(
            "flex items-center justify-between transition-all duration-500",
            scrolled
              ? "h-14 rounded-[4px] border border-line/80 bg-paper/85 px-4 shadow-paper backdrop-blur-md sm:px-6"
              : "h-[76px] border-b border-transparent bg-transparent px-5 sm:px-8 lg:px-12"
          )}
          style={{ transitionTimingFunction: "cubic-bezier(0.22,1,0.36,1)" }}
        >
          <Wordmark />

          <nav aria-label="Primary" className="hidden items-center gap-5 lg:flex xl:gap-8">
            {links.map((l) => (
              <a key={l.href} href={l.href} className="nav-link">
                {l.label}
              </a>
            ))}
          </nav>

          <div className="hidden items-center gap-3 lg:flex">
            {signedIn ? (
              <>
                <AuthStatus />
                <Link to="/dashboard" className="btn-primary !px-5 !py-2.5 !text-[12px]">
                  Open Workspace
                </Link>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-3 py-2 text-[13px] font-semibold text-ink/75 transition-colors duration-300 hover:text-ink"
                >
                  Sign In
                </Link>
                <Link to="/register" className="btn-primary !px-5 !py-2.5 !text-[12px]">
                  Explore Platform
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="mobile-menu"
            onClick={() => setOpen((v) => !v)}
            className="relative grid h-10 w-10 place-items-center lg:hidden"
          >
            <span className="sr-only">Menu</span>
            <span
              className={cn(
                "absolute h-px w-5 bg-ink transition-transform duration-500",
                open ? "rotate-45" : "-translate-y-[4px]"
              )}
            />
            <span
              className={cn(
                "absolute h-px w-5 bg-ink transition-transform duration-500",
                open ? "-rotate-45" : "translate-y-[4px]"
              )}
            />
          </button>
        </div>
      </motion.div>

      <AnimatePresence>
        {open && (
          <motion.div
            id="mobile-menu"
            role="dialog"
            aria-modal="true"
            initial={safe ? { opacity: 0 } : false}
            animate={{ opacity: 1 }}
            exit={safe ? { opacity: 0 } : undefined}
            transition={{ duration: safe ? 0.25 : 0 }}
            className="fixed inset-0 z-40 bg-ivory/98 backdrop-blur-sm lg:hidden"
          >
            <motion.nav
              aria-label="Mobile"
              initial={safe ? "hidden" : false}
              animate="show"
              exit={safe ? "hidden" : undefined}
              variants={{ show: { transition: { staggerChildren: safe ? 0.06 : 0, delayChildren: safe ? 0.1 : 0 } } }}
              className="flex h-full flex-col overflow-y-auto px-6 pt-24 pb-6"
            >
              {links.map((l) => (
                <motion.a
                  key={l.href}
                  href={l.href}
                  onClick={() => setOpen(false)}
                  variants={{ hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } }}
                  transition={{ duration: safe ? 0.4 : 0, ease: EASE }}
                  className="border-b border-line py-4 font-serif text-2xl font-medium text-ink"
                >
                  {l.label}
                </motion.a>
              ))}
              <motion.div
                variants={{ hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } }}
                transition={{ duration: safe ? 0.4 : 0, ease: EASE }}
                className="mt-auto flex flex-col gap-3 pt-6"
              >
                {signedIn ? (
                  <>
                    {accountError && <p role="alert" className="text-sm text-danger">{accountError}</p>}
                    <p className="text-[12.5px] text-muted">
                      Signed in as <span className="font-semibold text-ink">{user?.fullName}</span>
                    </p>
                    <Link to="/dashboard" onClick={() => setOpen(false)} className="btn-primary w-full">
                      Open Workspace
                    </Link>
                    <button type="button" disabled={accountBusy} onClick={() => void endSession(true)} className="btn-secondary w-full disabled:opacity-60">Use another account</button>
                    <button type="button" disabled={accountBusy} onClick={() => void endSession(false)} className="btn-secondary w-full disabled:opacity-60">Log out</button>
                  </>
                ) : (
                  <>
                    <Link to="/register" onClick={() => setOpen(false)} className="btn-primary w-full">
                      Explore Platform
                    </Link>
                    <Link to="/login" onClick={() => setOpen(false)} className="btn-secondary w-full">
                      Sign In
                    </Link>
                  </>
                )}
              </motion.div>
            </motion.nav>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
