import { useEffect, useRef } from "react";
import gsap from "gsap";

export function useDashboardMotion(itemSelector = ".case-card", dependencies: unknown[] = []) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const prefersReducedMotion = typeof window !== "undefined"
      && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReducedMotion) {
      gsap.set(itemSelector, { opacity: 1, y: 0 });
      return;
    }

    const elements = Array.from(containerRef.current.querySelectorAll<HTMLElement>(itemSelector));
    if (elements.length === 0) return;

    const cleanups: Array<() => void> = [];
    const ctx = gsap.context(() => {
      gsap.fromTo(
        elements,
        { opacity: 0, y: 14, scale: 0.985 },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          duration: 0.34,
          stagger: 0.045,
          ease: "power2.out",
          clearProps: "transform,opacity",
        }
      );

      elements.forEach((card) => {
        const onEnter = () => gsap.to(card, { y: -2, duration: 0.18, ease: "power2.out" });
        const onLeave = () => gsap.to(card, { y: 0, duration: 0.18, ease: "power2.out" });
        card.addEventListener("mouseenter", onEnter);
        card.addEventListener("mouseleave", onLeave);
        cleanups.push(() => {
          card.removeEventListener("mouseenter", onEnter);
          card.removeEventListener("mouseleave", onLeave);
        });
      });
    }, containerRef);

    return () => {
      cleanups.forEach((fn) => fn());
      ctx.revert();
    };
  }, dependencies);

  return { containerRef };
}
