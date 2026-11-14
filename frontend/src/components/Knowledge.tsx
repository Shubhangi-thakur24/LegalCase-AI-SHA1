import { useRef } from "react";
import { motion, useScroll, useTransform } from "framer-motion";
import libraryImg from "@/assets/law-library.jpg";
import { cn } from "@/utils/cn";
import { EASE, Reveal, SectionHeading, Stagger, Item, useMotionSafe } from "./ui/Motion";
import { ARTICLES, CASES, CONSTITUTION } from "@/content/legalReferences";

const dkBasu = CASES.dkBasu;

const results = [
  {
    type: "Article",
    tone: "navy",
    title: `Article 22(1) — ${ARTICLES["22(1)"].heading}`,
    meta: `${CONSTITUTION.title} · Part III`,
    note: "Grounds of arrest; the right to consult and be defended by a legal practitioner of choice.",
    excerpt: "No person who is arrested shall be detained in custody without being informed, as soon as may be, of the grounds for such arrest…",
  },
  {
    type: "Article",
    tone: "navy",
    title: `Article 22(2) — ${ARTICLES["22(2)"].heading}`,
    meta: `${CONSTITUTION.title} · Part III`,
    note: "Production before the nearest magistrate within twenty-four hours of arrest.",
    excerpt: "…shall be produced before the nearest magistrate within a period of twenty-four hours of such arrest…",
  },
  {
    type: "Article",
    tone: "navy",
    title: `Article 21 — ${ARTICLES["21"].heading}`,
    meta: `${CONSTITUTION.title} · Part III`,
    note: "Deprivation of life or personal liberty only by procedure established by law.",
    excerpt: ARTICLES["21"].text,
  },
  {
    type: "Retrieved case",
    tone: "walnut",
    title: dkBasu.title,
    meta: `${dkBasu.court} · ${dkBasu.citation} · ${dkBasu.decided}`,
    note: dkBasu.concerns,
    excerpt: null,
  },
] as const;

export default function Knowledge() {
  const ref = useRef<HTMLDivElement>(null);
  const safe = useMotionSafe();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const y = useTransform(scrollYProgress, [0, 1], [safe ? -40 : 0, safe ? 40 : 0]);

  return (
    <section id="about" className="relative scroll-mt-20 bg-paper py-24 lg:py-32">
      <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-line" />
      <div className="container-x">
        <SectionHeading
          eyebrow="Legal knowledge & research"
          title={
            <>
              A reference desk that <span className="italic font-normal text-walnut">reads</span> with you.
            </>
          }
          lede="Judgments, statutes, articles and commentary from public sources — retrieved by meaning, not just keywords, and placed next to the document you are working on."
        />

        <div ref={ref} className="mt-14 grid gap-8 lg:grid-cols-12 lg:gap-10">
          <Reveal className="relative lg:col-span-5" amount={0.2}>
            <div className="relative aspect-[4/5] overflow-hidden rounded-[4px] bg-parchment shadow-paper-lg sm:aspect-[5/6] lg:aspect-auto lg:h-full lg:min-h-[640px]">
              <motion.img
                src={libraryImg}
                alt="Bound law report volumes on walnut shelves with an open annotated volume in warm light"
                style={{ y, scale: 1.12 }}
                className="h-full w-full object-cover will-change-transform"
                loading="lazy"
              />
              <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-navy/60 via-navy/5 to-transparent" />
              <Stagger className="absolute inset-x-5 bottom-5 space-y-2 sm:inset-x-6 sm:bottom-6" delay={0.4} gap={0.15}>
                {[
                  ["Reports", "Judgments indexed by meaning, cited to the reporter"],
                  ["Bare Acts", "Sections and Articles with their headings"],
                  ["Cross-references", "Provisions ↔ judgments ↔ commentary"],
                ].map(([k, v]) => (
                  <Item key={k}>
                    <div className="flex items-center gap-3 border border-ivory/25 bg-navy/55 px-3.5 py-2.5 backdrop-blur-sm">
                      <span className="h-1.5 w-1.5 rounded-full bg-brass-light" aria-hidden />
                      <p className="text-[12.5px] text-ivory">
                        <span className="font-semibold">{k}</span>
                        <span className="text-ivory/70"> — {v}</span>
                      </p>
                    </div>
                  </Item>
                ))}
              </Stagger>
            </div>
          </Reveal>

          <Reveal delay={0.15} className="lg:col-span-7" amount={0.2}>
            <div className="paper-sheet h-full">
              <div className="border-b border-line bg-ivory px-5 py-4 sm:px-6">
                <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">SEMANTIC RETRIEVAL · PUBLIC SOURCES</p>
                <div className="mt-3 flex items-center gap-3 border border-line bg-paper px-4 py-3">
                  <svg viewBox="0 0 16 16" className="h-4 w-4 shrink-0 text-muted" fill="none" aria-hidden>
                    <circle cx="7" cy="7" r="4.5" stroke="currentColor" strokeWidth="1.3" />
                    <path d="M10.5 10.5 14 14" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
                  </svg>
                  <p className="font-serif text-[17px] text-ink">What safeguards apply when a person is arrested?</p>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {["Public sources only", "English + हिन्दी", "Show passages"].map((f) => (
                    <span key={f} className={cn("border border-line bg-paper px-2.5 py-1 text-[11px] font-medium text-ink/75", f.includes("हिन्दी") && "font-devanagari")}>
                      {f}
                    </span>
                  ))}
                </div>
              </div>

              <ol className="divide-y divide-line-soft">
                {results.map((r, i) => (
                  <motion.li
                    key={r.title}
                    initial={safe ? { opacity: 0, y: 12 } : false}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, amount: 0.5 }}
                    transition={{ duration: 0.7, ease: EASE, delay: 0.2 + i * 0.12 }}
                    className="group grid grid-cols-[auto_1fr_auto] items-start gap-4 px-5 py-5 transition-colors duration-300 hover:bg-ivory/60 sm:px-6"
                  >
                    <span className="font-serif text-[13px] italic text-muted">0{i + 1}</span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={cn("border px-2 py-0.5 text-[10px] font-semibold tracking-[0.12em]", r.tone === "navy" && "border-navy/40 text-navy", r.tone === "walnut" && "border-walnut/40 bg-parchment text-walnut")}>
                          {r.type.toUpperCase()}
                        </span>
                        <span className="text-[11px] text-muted">{r.meta}</span>
                      </div>
                      <p className="mt-2 font-serif text-[19px] leading-tight text-ink">{r.title}</p>
                      <p className="mt-1 text-[13px] text-muted">{r.note}</p>
                      {r.excerpt && (
                        <p className="mt-3 max-w-md border-l-2 border-brass/50 pl-3 font-serif text-[13.5px] italic leading-relaxed text-ink/75 opacity-80 transition-opacity duration-300 group-hover:opacity-100">
                          “{r.excerpt}”
                        </p>
                      )}
                    </div>
                    <span aria-hidden className="mt-1 text-muted transition-all duration-300 group-hover:translate-x-1 group-hover:text-ink">
                      →
                    </span>
                  </motion.li>
                ))}
              </ol>

              <div className="border-t border-line bg-ivory/50 px-5 py-3 text-[11px] leading-relaxed text-muted sm:px-6">
                Illustration using the Constitution of India and a reported judgment of the Supreme Court of India. In the product, results come from retrieval over public sources and show only what each source contains; a field the source does not provide is marked unavailable, never guessed.
              </div>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
