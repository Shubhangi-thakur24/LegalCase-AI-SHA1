import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { EASE } from "@/components/ui/Motion";

/** Full-screen loading state shown while a session is being restored. */
export function AuthLoading({
  label = "Preparing your workspace",
  /** Set false to embed the loader inside another screen. */
  fullScreen = true,
}: {
  label?: string;
  fullScreen?: boolean;
}) {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex flex-col items-center justify-center bg-ivory px-6 text-center ${
        fullScreen ? "min-h-screen" : "min-h-[62vh] py-16"
      }`}
    >
      <div className="relative h-16 w-16">
        <motion.span
          aria-hidden
          className="absolute inset-0 rounded-full border border-line"
          animate={{ scale: [1, 1.08, 1], opacity: [0.5, 1, 0.5] }}
          transition={{ duration: 2.4, ease: EASE, repeat: Infinity, repeatType: "reverse" }}
        />
        <motion.span
          aria-hidden
          className="absolute inset-[10px] rotate-45 border border-brass"
          animate={{ rotate: [45, 135, 225, 315] }}
          transition={{ duration: 3.6, ease: "easeInOut", repeat: Infinity }}
        />
        <span aria-hidden className="absolute left-1/2 top-1/2 h-1 w-1 -translate-x-1/2 -translate-y-1/2 rounded-full bg-navy" />
      </div>

      <p className="mt-8 font-serif text-[1.4rem] font-medium text-ink">{label}</p>
      <p className="mt-2 text-[13.5px] text-muted">This takes only a moment.</p>
      {seconds >= 3 && (
        <p className="mt-2 text-[12px] italic text-amber-800">
          Connecting to chamber servers ({seconds}s)… Setting up secure environment.
        </p>
      )}

      <div className="mt-6 h-px w-40 overflow-hidden bg-line" aria-hidden>
        <motion.div
          className="h-full w-1/3 bg-brass"
          animate={{ x: ["-100%", "300%"] }}
          transition={{ duration: 1.4, ease: EASE, repeat: Infinity, repeatType: "loop" }}
        />
      </div>

      <span className="sr-only">Loading, please wait.</span>
    </div>
  );
}
