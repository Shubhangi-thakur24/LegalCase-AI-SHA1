import { useEffect, useRef } from "react";
import { motion, useReducedMotion } from "framer-motion";
import heroImg from "@/assets/hero-courtroom.jpg";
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
      <div
        id="top"
        inert={intro.blocked || undefined}
        aria-hidden={intro.blocked || undefined}
        className="relative bg-ivory text-ink"
      >
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:bg-navy focus:px-4 focus:py-2 focus:text-ivory"
        >
          Skip to content
        </a>
        <Navbar entranceReady={intro.entranceReady} />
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
        <Footer />
      </div>
    </>
  );
}
