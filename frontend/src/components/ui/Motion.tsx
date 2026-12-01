import { motion, useInView, useReducedMotion, type Variants } from "framer-motion";
import { useRef, useState, type ReactNode, type ElementType } from "react";
import { cn } from "@/utils/cn";

export const EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];

export function useMotionSafe() {
  const reduce = useReducedMotion();
  return !reduce;
}

export const fadeUp: Variants = {
  hidden: { opacity: 0, y: 22 },
  show: { opacity: 1, y: 0, transition: { duration: 0.9, ease: EASE } },
};

export const stagger = (delay = 0, gap = 0.1): Variants => ({
  hidden: {},
  show: { transition: { delayChildren: delay, staggerChildren: gap } },
});

interface RevealProps {
  children: ReactNode;
  className?: string;
  delay?: number;
  y?: number;
  as?: ElementType;
  once?: boolean;
  amount?: number;
}

/** Scroll-triggered opacity/translate reveal. */
export function Reveal({
  children,
  className,
  delay = 0,
  y = 22,
  once = true,
  amount = 0.3,
}: RevealProps) {
  const safe = useMotionSafe();
  return (
    <motion.div
      className={className}
      initial={safe ? { opacity: 0, y } : false}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once, amount }}
      transition={{ duration: 0.9, ease: EASE, delay }}
    >
      {children}
    </motion.div>
  );
}

/** The stationary wrapper triggers one bottom-up flip; scrolling never scrubs it. */
export function FlipReveal({
  children,
  className,
  delay = 0,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const safe = useMotionSafe();
  const entered = useInView(ref, { once: true, amount: 0.12 });
  const [focused, setFocused] = useState(false);
  const visible = !safe || entered || focused;

  return (
    <div
      ref={ref}
      className={className}
      style={{ perspective: 1200 }}
      onFocusCapture={() => setFocused(true)}
    >
      <motion.div
        className="h-full"
        initial={safe ? { opacity: 0, y: 32, rotateX: 38 } : false}
        animate={visible ? { opacity: 1, y: 0, rotateX: 0 } : { opacity: 0, y: 32, rotateX: 38 }}
        transition={{ duration: safe ? 0.75 : 0, ease: EASE, delay: safe && !focused ? delay : 0 }}
        style={{ transformOrigin: "50% 100%", backfaceVisibility: "hidden" }}
      >
        {children}
      </motion.div>
    </div>
  );
}

interface StaggerProps {
  children: ReactNode;
  className?: string;
  delay?: number;
  gap?: number;
  amount?: number;
}

/** Parent that staggers its <Item /> children on scroll. */
export function Stagger({ children, className, delay = 0, gap = 0.1, amount = 0.3 }: StaggerProps) {
  const safe = useMotionSafe();
  return (
    <motion.div
      className={className}
      variants={stagger(delay, gap)}
      initial={safe ? "hidden" : false}
      whileInView="show"
      viewport={{ once: true, amount }}
    >
      {children}
    </motion.div>
  );
}

export function Item({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div className={className} variants={fadeUp}>
      {children}
    </motion.div>
  );
}

/** Thin brass rule that draws in on scroll. */
export function DrawRule({ className, delay = 0 }: { className?: string; delay?: number }) {
  const safe = useMotionSafe();
  return (
    <motion.div
      aria-hidden
      className={cn("h-px origin-left bg-brass/70", className)}
      initial={safe ? { scaleX: 0 } : false}
      whileInView={{ scaleX: 1 }}
      viewport={{ once: true, amount: 0.6 }}
      transition={{ duration: 1.2, ease: EASE, delay }}
    />
  );
}

/** Section heading block used across the page for rhythm consistency. */
export function SectionHeading({
  eyebrow,
  title,
  lede,
  align = "left",
  light = false,
  className,
}: {
  eyebrow: string;
  title: ReactNode;
  lede?: ReactNode;
  align?: "left" | "center";
  light?: boolean;
  className?: string;
}) {
  return (
    <Stagger
      className={cn(
        "max-w-2xl",
        align === "center" && "mx-auto text-center",
        className
      )}
      gap={0.12}
    >
      <Item>
        <p className={cn("eyebrow", light && "text-brass-light")}>{eyebrow}</p>
      </Item>
      <Item>
        <h2
          className={cn(
            "display mt-4 text-[2.4rem] sm:text-5xl lg:text-[3.5rem]",
            light && "text-ivory"
          )}
        >
          {title}
        </h2>
      </Item>
      {lede && (
        <Item>
          <p
            className={cn(
              "mt-5 max-w-xl text-[15.5px] leading-relaxed text-muted sm:text-base",
              align === "center" && "mx-auto",
              light && "text-ivory/70"
            )}
          >
            {lede}
          </p>
        </Item>
      )}
    </Stagger>
  );
}
