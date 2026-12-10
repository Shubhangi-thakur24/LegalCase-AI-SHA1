import { useEffect, useRef } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Link } from "react-router-dom";
import heroImg from "@/assets/hero-courtroom.jpg";
import { useAuth } from "@/hooks/useAuth";
import { useLandingIntro } from "@/hooks/useLandingIntro";
import LandingIntro from "@/components/landing/LandingIntro";
import { EASE } from "@/components/ui/Motion";
import Navbar from "@/components/Navbar";
import Hero from "@/components/Hero";
import Capabilities from "@/components/Capabilities";
import Evidence from "@/components/Evidence";
import Courtroom from "@/components/Courtroom";
import FAQ from "@/components/FAQ";
import FinalCTA from "@/components/FinalCTA";
import Footer from "@/components/Footer";

export default function LandingPage() {
  const reduce = useReducedMotion();
  const { notice } = useAuth();
  const intro = useLandingIntro(heroImg);
  const mainRef = useRef<HTMLElement>(null);
  const restoreFocus = useRef(intro.playedIntro);

  useEffect(() => {
    if (intro.blocked || !restoreFocus.current) return;
    restoreFocus.current = false;
    mainRef.current?.focus({ preventScroll: true });
  }, [intro.blocked]);

  return (
    <>
      {intro.phase !== "ready" && (
        <LandingIntro phase={intro.phase} onSkip={intro.skipIntro} onComplete={intro.finishReveal} />
      )}
      {notice === "unreachable" && (
        <div role="status" className="fixed inset-x-3 top-[5.25rem] z-[60] mx-auto flex max-w-xl flex-col gap-2 rounded border border-warning/40 bg-paper p-3 text-sm text-ink shadow-paper sm:flex-row sm:items-center sm:justify-between">
          <span>We couldn’t check your saved session. Check your connection and retry, or sign in.</span>
          <div className="flex shrink-0 items-center gap-3">
            <button type="button" onClick={() => window.location.reload()} className="font-semibold underline underline-offset-2">Retry</button>
            <Link to="/login" className="font-semibold text-walnut underline underline-offset-2">Sign in</Link>
          </div>
        </div>
      )}
      <Navbar entranceReady={intro.entranceReady} />
      <div
        id="top"
        className="relative bg-ivory text-ink"
      >
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:bg-navy focus:px-4 focus:py-2 focus:text-ivory"
        >
          Skip to content
        </a>
        <motion.main
          id="main"
          ref={mainRef}
          tabIndex={-1}
          initial={intro.playedIntro && !reduce ? { opacity: 0, y: 24 } : false}
          animate={intro.entranceReady || reduce ? { opacity: 1, y: 0 } : { opacity: 0, y: 24 }}
          transition={{ duration: reduce ? 0 : 1, ease: EASE }}
          className="focus:outline-none"
        >
          <Hero entranceReady={intro.entranceReady} />
          <Capabilities />
          <Evidence />
          <Courtroom />
          <FAQ />
          <FinalCTA />
        </motion.main>
        <Footer onReplayIntro={intro.replayIntro} />
      </div>
    </>
  );
}
