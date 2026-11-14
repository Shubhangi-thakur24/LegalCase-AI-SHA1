import { motion } from "framer-motion";
import { cn } from "@/utils/cn";
import { EASE, Reveal, SectionHeading, Stagger, Item, useMotionSafe } from "./ui/Motion";

const principles = [
  {
    n: "I",
    t: "Evidence visibility",
    d: "Source passages remain on screen beside any analysis. Highlights show exactly what an insight draws on.",
  },
  {
    n: "II",
    t: "Source references",
    d: "Citations carry page, paragraph and source type — document, statute or retrieved case — and can be opened at any time.",
  },
  {
    n: "III",
    t: "Explainability",
    d: "Analysis is presented as steps you can follow, with the reasoning and its supporting material laid out in order.",
  },
  {
    n: "IV",
    t: "Bilingual processing",
    d: "English and Hindi content are processed with the same rigour; legal terms are paired rather than loosely translated.",
  },
  {
    n: "V",
    t: "Responsible AI usage",
    d: "AI output is clearly labelled and kept visually separate from the record. It supports understanding — it does not replace professional advice.",
  },
  {
    n: "VI",
    t: "Contextual understanding",
    d: "Questions are answered within the matter you are working on, so retrieval and analysis stay tied to the relevant context.",
  },
];

const trail = [
  { k: "Question", tone: "ink", d: "What safeguards follow an arrest?" },
  { k: "Legal source", tone: "navy", d: "Constitution of India · Article 22" },
  { k: "Retrieved case", tone: "brass", d: "D.K. Basu v. State of West Bengal · Supreme Court of India" },
  { k: "AI interpretation", tone: "indigo", d: "Explains the connection, cites [1] [2]" },
  { k: "Your review", tone: "ink", d: "Open, verify, question" },
];

export default function Trust() {
  const safe = useMotionSafe();
  return (
    <section className="relative bg-paper py-24 lg:py-32">
      <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-line" />
      <div className="container-x">
        <div className="grid gap-14 lg:grid-cols-12 lg:gap-16">
          <div className="lg:col-span-5">
            <SectionHeading
              eyebrow="Responsible AI & trust"
              title={
                <>
                  Built to be <span className="italic font-normal text-walnut">checked</span>, not just believed.
                </>
              }
              lede="Legal work depends on provenance. LegalCase is designed so that every answer leaves a visible trail back to the material it rests on."
            />

            {/* Evidence trail */}
            <Reveal delay={0.2} className="mt-12">
              <ol className="relative">
                <motion.span
                  aria-hidden
                  initial={safe ? { scaleY: 0 } : false}
                  whileInView={{ scaleY: 1 }}
                  viewport={{ once: true, amount: 0.5 }}
                  transition={{ duration: 1.6, ease: EASE }}
                  className="absolute left-[7px] top-2 bottom-2 w-px origin-top bg-line"
                />
                {trail.map((t, i) => (
                  <motion.li
                    key={t.k}
                    initial={safe ? { opacity: 0, x: -8 } : false}
                    whileInView={{ opacity: 1, x: 0 }}
                    viewport={{ once: true, amount: 0.5 }}
                    transition={{ duration: 0.6, ease: EASE, delay: 0.2 + i * 0.18 }}
                    className="relative flex items-start gap-5 pb-6 last:pb-0"
                  >
                    <span
                      className={cn(
                        "relative z-10 mt-1 grid h-[15px] w-[15px] place-items-center rounded-full border bg-paper",
                        t.tone === "brass" && "border-brass",
                        t.tone === "navy" && "border-navy",
                        t.tone === "indigo" && "border-indigo-ai",
                        t.tone === "ink" && "border-ink/40"
                      )}
                    >
                      <span
                        className={cn(
                          "h-[7px] w-[7px] rounded-full",
                          t.tone === "brass" && "bg-brass",
                          t.tone === "navy" && "bg-navy",
                          t.tone === "indigo" && "bg-indigo-ai",
                          t.tone === "ink" && "bg-ink/40"
                        )}
                      />
                    </span>
                    <div>
                      <p className="text-[10.5px] font-semibold tracking-[0.16em] text-muted">{t.k.toUpperCase()}</p>
                      <p className={cn("mt-0.5 font-serif text-[17px] text-ink", t.tone === "indigo" && "text-indigo-ai")}>{t.d}</p>
                    </div>
                  </motion.li>
                ))}
              </ol>
            </Reveal>
          </div>

          <div className="lg:col-span-7 lg:pt-4">
            <Stagger className="grid gap-x-10 sm:grid-cols-2" gap={0.1} amount={0.2}>
              {principles.map((p) => (
                <Item key={p.n}>
                  <div className="group border-t border-line py-7">
                    <div className="flex items-baseline gap-4">
                      <span className="font-serif text-[15px] italic text-brass">{p.n}</span>
                      <h3 className="font-serif text-[1.5rem] font-medium leading-tight text-ink">{p.t}</h3>
                    </div>
                    <p className="mt-3 pl-9 text-[14.5px] leading-relaxed text-muted">{p.d}</p>
                    <span className="mt-5 ml-9 block h-px w-8 bg-brass/50 transition-all duration-500 group-hover:w-16" aria-hidden />
                  </div>
                </Item>
              ))}
            </Stagger>
          </div>
        </div>
      </div>
    </section>
  );
}
