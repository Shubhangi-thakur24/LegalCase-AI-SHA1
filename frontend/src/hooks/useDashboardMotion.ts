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

    const elements = containerRef.current.querySelectorAll(itemSelector);
    if (!elements || elements.length === 0) return;

    const ctx = gsap.context(() => {
      gsap.fromTo(
        elements,
        { opacity: 0, y: 16, scale: 0.985 },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          duration: 0.38,
          stagger: 0.05,
          ease: "power2.out",
          clearProps: "transform,opacity",
        }
      );

      elements.forEach((card) => {
        const onEnter = () => gsap.to(card, { y: -3, duration: 0.22, ease: "power1.out" });
        const onLeave = () => gsap.to(card, { y: 0, duration: 0.22, ease: "power1.out" });
        card.addEventListener("mouseenter", onEnter);
        card.addEventListener("mouseleave", onLeave);
      });
    }, containerRef);

    return () => ctx.revert();
  }, dependencies);

  return { containerRef };
}
