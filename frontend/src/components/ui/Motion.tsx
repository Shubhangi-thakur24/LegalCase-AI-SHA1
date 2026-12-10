import { AnimatePresence, motion, useInView, useReducedMotion, type Variants } from "framer-motion";
import { useEffect, useRef, useState, type ReactNode, type ElementType } from "react";
import { cn } from "@/utils/cn";

export const EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
export const EASE_IN: [number, number, number, number] = [0.4, 0, 1, 1];

export const MOTION_DURATIONS = {
  hover: 0.18,
  micro: 0.2,
  dropdown: 0.22,
  modal: 0.28,
  page: 0.3,
  sidebar: 0.3,
  content: 0.42,
} as const;

export function useMotionSafe() {
  const reduce = useReducedMotion();
  return !reduce;
}

export const fadeUp: Variants = {
  hidden: { opacity: 0, y: 14 },
  show: { opacity: 1, y: 0, transition: { duration: MOTION_DURATIONS.content, ease: EASE } },
};

export const stagger = (delay = 0, gap = 0.06): Variants => ({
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
  amount?: "some" | "all" | number;
}

/** Scroll-triggered opacity/translate reveal; uses amount="some" so tall mobile blocks never stay hidden. */
export function Reveal({
  children,
  className,
  delay = 0,
  y = 14,
  once = true,
  amount = "some",
}: RevealProps) {
  const safe = useMotionSafe();
  return (
    <motion.div
      className={className}
      initial={safe ? { opacity: 0, y } : false}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once, amount }}
      transition={{ duration: MOTION_DURATIONS.content, ease: EASE, delay }}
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
  const entered = useInView(ref, { once: true, amount: 0.1 });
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
        initial={safe ? { opacity: 0, y: 24, rotateX: 28 } : false}
        animate={visible ? { opacity: 1, y: 0, rotateX: 0 } : { opacity: 0, y: 24, rotateX: 28 }}
        transition={{ duration: safe ? 0.55 : 0, ease: EASE, delay: safe && !focused ? delay : 0 }}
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
  amount?: "some" | "all" | number;
}

/** Parent that staggers its <Item /> children on scroll. */
export function Stagger({ children, className, delay = 0, gap = 0.06, amount = "some" }: StaggerProps) {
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
      viewport={{ once: true, amount: 0.4 }}
      transition={{ duration: 0.75, ease: EASE, delay }}
    />
  );
}

/** Standardized route/section entrance and exit wrapper. */
export function PageTransition({
  children,
  routeKey,
  className,
}: {
  children: ReactNode;
  routeKey: string;
  className?: string;
}) {
  const safe = useMotionSafe();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={routeKey}
        initial={safe ? { opacity: 0, y: 6 } : false}
        animate={{ opacity: 1, y: 0 }}
        exit={safe ? { opacity: 0, y: -4, transition: { duration: 0.16, ease: EASE_IN } } : undefined}
        transition={{ duration: safe ? MOTION_DURATIONS.page : 0, ease: EASE }}
        className={className}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}

/** Smooth modal backdrop + dialog entrance/exit with Escape support. */
export function ModalFrame({
  open,
  onClose,
  children,
  ariaLabel,
  ariaLabelledBy,
  backdropClassName,
  panelClassName,
}: {
  open: boolean;
  onClose?: () => void;
  children: ReactNode;
  ariaLabel?: string;
  ariaLabelledBy?: string;
  backdropClassName?: string;
  panelClassName?: string;
}) {
  const safe = useMotionSafe();
  useEffect(() => {
    if (!open || !onClose) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-label={ariaLabel}
          aria-labelledby={ariaLabelledBy}
          initial={safe ? { opacity: 0 } : false}
          animate={{ opacity: 1 }}
          exit={safe ? { opacity: 0, transition: { duration: 0.18, ease: EASE_IN } } : undefined}
          transition={{ duration: safe ? 0.22 : 0, ease: EASE }}
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) onClose?.();
          }}
          className={cn(
            "fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-4 backdrop-blur-[2px]",
            backdropClassName
          )}
        >
          <motion.div
            initial={safe ? { opacity: 0, y: 10, scale: 0.975 } : false}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={safe ? { opacity: 0, y: 6, scale: 0.985, transition: { duration: 0.18, ease: EASE_IN } } : undefined}
            transition={{ duration: safe ? MOTION_DURATIONS.modal : 0, ease: EASE }}
            onClick={(e) => e.stopPropagation()}
            className={panelClassName}
          >
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

/** Smooth slide-over drawer wrapper for side panels. */
export function DrawerFrame({
  open,
  onClose,
  side = "right",
  children,
  ariaLabel,
  ariaLabelledBy,
  backdropClassName,
  panelClassName,
}: {
  open: boolean;
  onClose?: () => void;
  side?: "left" | "right";
  children: ReactNode;
  ariaLabel?: string;
  ariaLabelledBy?: string;
  backdropClassName?: string;
  panelClassName?: string;
}) {
  const safe = useMotionSafe();
  const offset = side === "right" ? "100%" : "-100%";

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-label={ariaLabel}
          aria-labelledby={ariaLabelledBy}
          initial={safe ? { opacity: 0 } : false}
          animate={{ opacity: 1 }}
          exit={safe ? { opacity: 0, transition: { duration: 0.2, ease: EASE_IN } } : undefined}
          transition={{ duration: safe ? 0.22 : 0, ease: EASE }}
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) onClose?.();
          }}
          className={cn(
            "fixed inset-0 z-50 flex overflow-hidden bg-slate-950/55 backdrop-blur-[2px]",
            side === "right" ? "justify-end" : "justify-start",
            backdropClassName
          )}
        >
          <motion.div
            initial={safe ? { x: offset } : false}
            animate={{ x: 0 }}
            exit={safe ? { x: offset, transition: { duration: 0.22, ease: EASE_IN } } : undefined}
            transition={{ duration: safe ? MOTION_DURATIONS.sidebar : 0, ease: EASE }}
            onClick={(e) => e.stopPropagation()}
            className={panelClassName}
          >
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

/** Compact popover/dropdown entrance and exit. */
export function DropdownFrame({
  open,
  children,
  className,
  role,
  ariaLabel,
}: {
  open: boolean;
  children: ReactNode;
  className?: string;
  role?: string;
  ariaLabel?: string;
}) {
  const safe = useMotionSafe();
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          role={role}
          aria-label={ariaLabel}
          initial={safe ? { opacity: 0, y: -5, scale: 0.98 } : false}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={safe ? { opacity: 0, y: -4, scale: 0.985, transition: { duration: 0.14, ease: EASE_IN } } : undefined}
          transition={{ duration: safe ? MOTION_DURATIONS.dropdown : 0, ease: EASE }}
          className={className}
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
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
