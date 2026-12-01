import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";

const QUOTES = [
  "Clarity is a form of care.",
  "Good questions make room for better answers.",
  "Careful work begins with careful listening.",
  "A thoughtful record can make a difficult path clearer.",
  "Precision and patience belong together.",
  "Knowledge is most useful when it can be understood.",
];
let lastQuote = "";

function nextQuote(current: string) {
  const choices = QUOTES.filter((quote) => quote !== current);
  return choices[Math.floor(Math.random() * choices.length)];
}

export function RotatingQuote({ className = "" }: { className?: string }) {
  const [quote, setQuote] = useState(() => {
    const first = nextQuote(lastQuote);
    lastQuote = first;
    return first;
  });
  const reduced = useReducedMotion();
  useEffect(() => {
    const timer = window.setInterval(() => setQuote((current) => {
      const next = nextQuote(current);
      lastQuote = next;
      return next;
    }), 9000);
    return () => window.clearInterval(timer);
  }, []);
  return <AnimatePresence mode="wait"><motion.p key={quote} initial={reduced ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduced ? undefined : { opacity: 0 }} transition={{ duration: 0.35 }} className={className}>{quote}</motion.p></AnimatePresence>;
}
