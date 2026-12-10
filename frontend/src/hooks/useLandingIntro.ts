import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useReducedMotion } from "framer-motion";
import { clearLandingIntroSeen, hasSeenLandingIntro, markLandingIntroSeen } from "@/utils/entryExperience";

export type LandingIntroPhase = "intro" | "revealing" | "ready";

export const LANDING_REVEAL_SECONDS = 0.95;
const MIN_INTRO_MS = 1600;
const MAX_ASSET_WAIT_MS = 3200;
let seenInThisVisit = false;

function shouldShowIntro(): boolean {
  if (typeof window === "undefined") return false;
  return !seenInThisVisit && !hasSeenLandingIntro();
}

function rememberIntro() {
  seenInThisVisit = true;
  markLandingIntroSeen();
}

/** A bounded asset warm-up, not simulated download progress or an API loading state. */
export function useLandingIntro(heroSource: string) {
  const reducedMotion = useReducedMotion();
  const [phase, setPhase] = useState<LandingIntroPhase>(() => shouldShowIntro() ? "intro" : "ready");
  const playedIntro = useRef(phase === "intro").current;
  const blocked = phase !== "ready";

  const beginReveal = useCallback(() => {
    rememberIntro();
    setPhase((current) => current === "intro" ? "revealing" : current);
  }, []);

  const finishReveal = useCallback(() => {
    rememberIntro();
    setPhase("ready");
  }, []);

  const replayIntro = useCallback(() => {
    seenInThisVisit = false;
    clearLandingIntroSeen();
    setPhase("intro");
  }, []);

  useEffect(() => {
    if (phase !== "intro") return;
    let cancelled = false;
    let minimumTimer = 0;
    let maximumTimer = 0;
    const image = new Image();
    const minimum = new Promise<void>((resolve) => {
      minimumTimer = window.setTimeout(resolve, reducedMotion ? 450 : MIN_INTRO_MS);
    });
    const deadline = new Promise<void>((resolve) => {
      maximumTimer = window.setTimeout(resolve, reducedMotion ? 800 : MAX_ASSET_WAIT_MS);
    });

    const imageReady = new Promise<void>((resolve) => {
      image.decoding = "async";
      image.fetchPriority = "high";
      image.onerror = () => resolve();
      if (typeof image.decode === "function") {
        image.src = heroSource;
        void image.decode().then(() => resolve(), () => resolve());
      } else {
        image.onload = () => resolve();
        image.src = heroSource;
        if (image.complete) resolve();
      }
    });
    const fontsReady = Promise.resolve().then(() => document.fonts
      ? Promise.allSettled([
          document.fonts.load('500 48px "Cormorant Garamond"'),
          document.fonts.load('500 14px "Manrope"'),
        ])
      : undefined);

    void Promise.race([Promise.allSettled([imageReady, fontsReady, minimum]), deadline]).then(() => {
      if (!cancelled) beginReveal();
    });

    return () => {
      cancelled = true;
      window.clearTimeout(minimumTimer);
      window.clearTimeout(maximumTimer);
      image.onload = null;
      image.onerror = null;
    };
  }, [phase, heroSource, reducedMotion, beginReveal]);

  // Always release the page, including when animation callbacks are interrupted.
  useEffect(() => {
    if (phase !== "revealing") return;
    const timer = window.setTimeout(finishReveal, LANDING_REVEAL_SECONDS * 1000 + 250);
    return () => window.clearTimeout(timer);
  }, [phase, finishReveal]);

  useLayoutEffect(() => {
    if (!blocked) return;
    const root = document.documentElement;
    const body = document.body;
    const previous = {
      rootOverflow: root.style.overflow,
      bodyOverflow: body.style.overflow,
      bodyPadding: body.style.paddingRight,
      overscroll: root.style.overscrollBehavior,
    };
    const scrollbarWidth = Math.max(0, window.innerWidth - root.clientWidth);
    if (scrollbarWidth) {
      const padding = Number.parseFloat(window.getComputedStyle(body).paddingRight) || 0;
      body.style.paddingRight = `${padding + scrollbarWidth}px`;
    }
    root.style.overflow = "hidden";
    body.style.overflow = "hidden";
    root.style.overscrollBehavior = "none";

    return () => {
      root.style.overflow = previous.rootOverflow;
      body.style.overflow = previous.bodyOverflow;
      body.style.paddingRight = previous.bodyPadding;
      root.style.overscrollBehavior = previous.overscroll;
    };
  }, [blocked]);

  return {
    phase,
    blocked,
    playedIntro,
    entranceReady: phase !== "intro",
    finishReveal,
    skipIntro: finishReveal,
    replayIntro,
  };
}
