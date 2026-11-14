import { useRef, useState, useEffect } from "react";
import { motion, useScroll, useTransform, useMotionValueEvent } from "framer-motion";
import { cn } from "@/utils/cn";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { EASE, Reveal, useMotionSafe } from "./ui/Motion";

const stages = [
  {
    n: "01",
    title: "Documents",
    hindi: "दस्तावेज़",
    copy: "Judgments, contracts, notices, FIRs and filings — read as structured text, not just pages.",
    fragment: "doc",
  },
  {
    n: "02",
    title: "Legal Knowledge",
    hindi: "विधिक ज्ञान",
    copy: "Statutes, sections, articles and commentary that give the document its legal meaning.",
    fragment: "book",
  },
  {
    n: "03",
    title: "Case Context",
    hindi: "प्रकरण संदर्भ",
    copy: "Parties, timelines, issues and prior orders kept together, so nothing is read in isolation.",
    fragment: "context",
  },
  {
    n: "04",
    title: "Evidence",
    hindi: "साक्ष्य",
    copy: "Passages, exhibits and references marked at the page and paragraph where they appear.",
    fragment: "evidence",
  },
  {
    n: "05",
    title: "Intelligence",
    hindi: "विश्लेषण",
    copy: "Specialised agents analyse, cross-reference and reason — always pointing back to sources.",
    fragment: "ai",
  },
  {
    n: "06",
    title: "Understanding",
    hindi: "समझ",
    copy: "A clear, bilingual explanation you can question, verify and learn from.",
    fragment: "understand",
  },
];

export default function Narrative() {
  const isDesktop = useMediaQuery("(min-width: 1024px)");
  return isDesktop ? <DesktopNarrative /> : <MobileNarrative />;
}

/* ---------------- Desktop: sticky scroll-driven ---------------- */

function DesktopNarrative() {
  const ref = useRef<HTMLDivElement>(null);
  const safe = useMotionSafe();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end end"] });
  const [active, setActive] = useState(0);
  const lineScale = useTransform(scrollYProgress, [0.05, 0.92], [0, 1]);

  useMotionValueEvent(scrollYProgress, "change", (v) => {
    const idx = Math.min(stages.length - 1, Math.max(0, Math.floor(v * stages.length * 1.02)));
    setActive(idx);
  });

  useEffect(() => {
    if (!safe) setActive(stages.length - 1);
  }, [safe]);

  const s = stages[active];

  return (
    <section ref={ref} className="relative h-[300vh] bg-ivory" aria-label="How the platform connects law to understanding">
      <div className="sticky top-0 flex h-screen flex-col justify-center overflow-hidden">
        <div className="container-x">
          <div className="grid grid-cols-12 gap-8">
            <div className="col-span-5">
              <p className="eyebrow">The journey</p>
              <h2 className="display mt-4 text-5xl xl:text-[3.5rem]">
                From the printed page
                <br />
                to a <span className="italic font-normal text-walnut">grounded</span> answer.
              </h2>
              <div className="relative mt-10 h-40">
                {stages.map((st, i) => (
                  <motion.div
                    key={st.n}
                    initial={false}
                    animate={{ opacity: active === i ? 1 : 0, y: active === i ? 0 : 12 }}
                    transition={{ duration: 0.6, ease: EASE }}
                    className="absolute inset-0"
                    aria-hidden={active !== i}
                  >
                    <p className="font-serif text-[13px] italic text-brass">{st.hindi}</p>
                    <h3 className="mt-1 font-serif text-3xl font-medium text-ink">{st.title}</h3>
                    <p className="mt-3 max-w-sm text-[15px] leading-relaxed text-muted">{st.copy}</p>
                  </motion.div>
                ))}
              </div>
              <p className="sr-only">
                Current stage: {s.title}. {s.copy}
              </p>
            </div>

            <div className="col-span-7 pl-8">
              {/* Horizontal rail */}
              <div className="relative pt-2">
                <div className="absolute left-0 right-0 top-[9px] h-px bg-line" />
                <motion.div
                  style={{ scaleX: safe ? lineScale : 1 }}
                  className="absolute left-0 right-0 top-[9px] h-px origin-left bg-brass"
                />
                <ol className="relative grid grid-cols-6 gap-3">
                  {stages.map((st, i) => {
                    const on = i <= active;
                    const isAI = st.fragment === "ai" || st.fragment === "understand";
                    return (
                      <li key={st.n} className="relative">
                        <span
                          className={cn(
                            "absolute -top-[2px] left-0 h-[13px] w-[13px] rounded-full border bg-ivory transition-all duration-500",
                            on ? (isAI ? "border-indigo-ai" : "border-brass") : "border-line",
                            active === i && "scale-125"
                          )}
                        >
                          <span
                            className={cn(
                              "absolute inset-[3px] rounded-full transition-all duration-500",
                              on ? (isAI ? "bg-indigo-ai" : "bg-brass") : "bg-transparent"
                            )}
                          />
                        </span>
                        <div className="pt-8">
                          <p
                            className={cn(
                              "text-[10px] font-semibold tracking-[0.18em] transition-colors duration-500",
                              on ? "text-brass" : "text-muted/60"
                            )}
                          >
                            {st.n}
                          </p>
                          <p
                            className={cn(
                              "mt-1 font-serif text-[17px] leading-tight transition-colors duration-500",
                              on ? "text-ink" : "text-muted/50"
                            )}
                          >
                            {st.title}
                          </p>
                        </div>
                      </li>
                    );
                  })}
                </ol>
              </div>

              {/* Fragment stage */}
              <div className="relative mt-12 h-[340px]">
                {stages.map((st, i) => (
                  <motion.div
                    key={st.n}
                    initial={false}
                    animate={{
                      opacity: active === i ? 1 : 0,
                      y: active === i ? 0 : active > i ? -24 : 24,
                      scale: active === i ? 1 : 0.98,
                    }}
                    transition={{ duration: 0.7, ease: EASE }}
                    className="absolute inset-0"
                    aria-hidden={active !== i}
                  >
                    <Fragment kind={st.fragment} />
                  </motion.div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ---------------- Mobile: vertical evidence trail ---------------- */

function MobileNarrative() {
  return (
    <section className="bg-ivory py-20" aria-label="How the platform connects law to understanding">
      <div className="container-x">
        <Reveal>
          <p className="eyebrow">The journey</p>
          <h2 className="display mt-4 text-[2.4rem] sm:text-5xl">
            From the printed page to a <span className="italic font-normal text-walnut">grounded</span> answer.
          </h2>
        </Reveal>
        <ol className="relative mt-12 border-l border-line pl-8">
          {stages.map((st, i) => {
            const isAI = st.fragment === "ai" || st.fragment === "understand";
            return (
              <li key={st.n} className="relative pb-12 last:pb-0">
                <Reveal amount={0.4} className="relative">
                  <span
                    className={cn(
                      "absolute -left-[38px] top-1 grid h-[13px] w-[13px] place-items-center rounded-full border bg-ivory",
                      isAI ? "border-indigo-ai" : "border-brass"
                    )}
                  >
                    <span className={cn("h-[7px] w-[7px] rounded-full", isAI ? "bg-indigo-ai" : "bg-brass")} />
                  </span>
                  <p className="text-[10px] font-semibold tracking-[0.18em] text-brass">
                    {st.n} · <span className="font-serif italic normal-case tracking-normal text-[12px]">{st.hindi}</span>
                  </p>
                  <h3 className="mt-1 font-serif text-2xl font-medium text-ink">{st.title}</h3>
                  <p className="mt-2 text-[15px] leading-relaxed text-muted">{st.copy}</p>
                  <div className="mt-5 h-[200px]">
                    <Fragment kind={st.fragment} compact />
                  </div>
                  {i < stages.length - 1 && <span className="sr-only">then</span>}
                </Reveal>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}

/* ---------------- Document fragments ---------------- */

function Fragment({ kind, compact = false }: { kind: string; compact?: boolean }) {
  const base = cn("relative h-full w-full", compact ? "max-w-md" : "");
  switch (kind) {
    case "doc":
      return (
        <div className={base}>
          <Sheet className="absolute left-0 top-0 w-[70%] rotate-[-2deg]" lines={8} />
          <Sheet className="absolute left-[24%] top-[10%] w-[70%] rotate-[1.5deg]" lines={8} title="Judgment" />
        </div>
      );
    case "book":
      return (
        <div className={cn(base, "flex items-end gap-2")}>
          {[
            ["bg-walnut", "Commentary", "h-[92%]"],
            ["bg-navy", "Reports", "h-[80%]"],
            ["bg-walnut-deep", "Digest", "h-[96%]"],
            ["bg-brass", "Bare Act", "h-[72%]"],
            ["bg-navy-deep", "Manual", "h-[88%]"],
          ].map(([bg, label, h]) => (
            <div key={label} className={cn("relative w-[15%] rounded-[2px]", bg, h)}>
              <span className="absolute inset-x-0 top-6 mx-auto h-px w-1/2 bg-brass-light/70" />
              <span className="absolute inset-x-0 bottom-6 mx-auto h-px w-1/2 bg-brass-light/70" />
              <span className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 -rotate-90 whitespace-nowrap font-serif text-[11px] tracking-wider text-ivory/90">
                {label}
              </span>
            </div>
          ))}
          <Sheet className="absolute -bottom-2 right-0 w-[46%] rotate-[3deg]" lines={5} title="§ Annotation" />
        </div>
      );
    case "context":
      return (
        <div className={cn(base, "paper-sheet p-5")}>
          <div className="flex items-center justify-between border-b border-line pb-3">
            <span className="text-[10px] font-semibold tracking-[0.18em] text-muted">CASE CONTEXT</span>
            <span className="font-serif text-xs italic text-muted">timeline</span>
          </div>
          <div className="mt-5 grid grid-cols-[auto_1fr] gap-x-4 gap-y-4">
            {["Filing", "Notice", "Reply", "Hearing", "Order"].map((t, i) => (
              <div key={t} className="contents">
                <div className="flex flex-col items-center">
                  <span className={cn("h-2 w-2 rounded-full", i < 3 ? "bg-brass" : "bg-line")} />
                  {i < 4 && <span className="mt-1 h-5 w-px bg-line" />}
                </div>
                <div className="-mt-1">
                  <p className="font-serif text-[15px] text-ink">{t}</p>
                  <div className="mt-1.5 h-[4px] w-[60%] rounded-full bg-line" />
                </div>
              </div>
            ))}
          </div>
        </div>
      );
    case "evidence":
      return (
        <div className={base}>
          <Sheet className="absolute left-0 top-0 w-[80%]" lines={9} title="Witness Statement" highlight={[3, 4]} />
          <div className="absolute right-0 top-[38%] inline-flex items-center gap-2 border border-brass/40 bg-ivory px-2.5 py-1.5 shadow-paper">
            <span className="h-1.5 w-1.5 rounded-full bg-brass" />
            <span className="text-[10px] font-semibold tracking-[0.12em] text-walnut">EVIDENCE · MARKED PASSAGE</span>
          </div>
        </div>
      );
    case "ai":
      return (
        <div className={cn(base, "grid grid-cols-2 gap-4")}>
          <Sheet className="w-full" lines={8} title="Source" highlight={[2]} />
          <div className="rounded-[3px] border border-indigo-ai/25 bg-indigo-soft/70 p-4">
            <p className="text-[10px] font-bold tracking-[0.16em] text-indigo-ai">AI INTERPRETATION</p>
            <div className="mt-3 space-y-2">
              {["92%", "78%", "88%", "50%"].map((w, i) => (
                <div key={i} className="h-[5px] rounded-full bg-indigo-ai/25" style={{ width: w }} />
              ))}
            </div>
            <div className="mt-4 flex items-center gap-2 text-[10px] text-muted">
              <span className="h-px w-4 bg-indigo-ai" />
              cites Source [1]
            </div>
          </div>
        </div>
      );
    default:
      return (
        <div className={cn(base, "paper-sheet flex flex-col justify-between p-5")}>
          <div>
            <p className="text-[10px] font-semibold tracking-[0.18em] text-muted">EXPLANATION</p>
            <p className="mt-3 font-serif text-2xl leading-snug text-ink">
              Each explanation points to the passage it rests on — where it appears, and what it says.
            </p>
            <p className="mt-2 font-devanagari text-[15px] leading-relaxed text-walnut" lang="hi">
              प्रत्येक व्याख्या उस अंश की ओर संकेत करती है जिस पर वह आधारित है — वह कहाँ है और क्या कहता है।
            </p>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <Tag tone="brass">Evidence · passage</Tag>
            <Tag tone="navy">Provision</Tag>
            <Tag tone="indigo">Explained · cited</Tag>
          </div>
        </div>
      );
  }
}

export function Sheet({
  className,
  lines = 6,
  title,
  highlight = [],
}: {
  className?: string;
  lines?: number;
  title?: string;
  highlight?: number[];
}) {
  return (
    <div className={cn("paper-sheet p-4", className)}>
      {title && (
        <div className="mb-3 flex items-center justify-between border-b border-line pb-2">
          <span className="text-[9px] font-semibold uppercase tracking-[0.16em] text-muted">{title}</span>
          <span className="h-1.5 w-1.5 rounded-full bg-brass/60" />
        </div>
      )}
      <div className="space-y-[7px]">
        {Array.from({ length: lines }).map((_, i) => {
          const widths = ["94%", "88%", "97%", "80%", "92%", "70%", "90%", "84%", "60%"];
          const w = widths[i % widths.length];
          const hl = highlight.includes(i);
          return (
            <div key={i} className="relative">
              {hl && <span className="absolute -inset-x-1 -inset-y-[3px] rounded-[2px] bg-brass/25" />}
              <div className={cn("relative h-[5px] rounded-full", hl ? "bg-ink/55" : "bg-line")} style={{ width: w }} />
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function Tag({ children, tone }: { children: React.ReactNode; tone: "brass" | "navy" | "indigo" }) {
  const cls = {
    brass: "border-brass/40 text-walnut bg-ivory",
    navy: "border-navy/25 text-navy bg-paper",
    indigo: "border-indigo-ai/30 text-indigo-ai bg-indigo-soft",
  }[tone];
  return (
    <span className={cn("inline-flex items-center gap-1.5 border px-2 py-1 text-[10px] font-semibold tracking-[0.1em]", cls)}>
      {children}
    </span>
  );
}
