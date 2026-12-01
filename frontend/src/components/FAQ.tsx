import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/utils/cn";
import { EASE, FlipReveal, SectionHeading, useMotionSafe } from "./ui/Motion";

const faqs = [
  {
    q: "Who is LegalCase for?",
    a: "LegalCase is designed for lawyers, advocates, legal researchers and law students who need to organise legal documents, follow evidence and study case-specific legal information.",
  },
  {
    q: "What can I work with in LegalCase?",
    a: "Judgments, orders, petitions, affidavits, FIRs, charge sheets, contracts and notices, in English or Hindi. Keep each document connected to its case, research and analysis.",
  },
  {
    q: "How does evidence grounding work?",
    a: "Citations link analysis to a document passage, legal provision or retrieved source. Open the reference to check it yourself. AI output should be independently verified.",
  },
  {
    q: "Does it replace a lawyer or predict outcomes?",
    a: "No. LegalCase supports research and understanding, not legal advice. The courtroom is an educational exercise in reasoning, not a prediction of a real court decision.",
  },
  {
    q: "How is my information handled?",
    a: "Local mode stores accounts in your browser. Connected workspaces use the configured service. Review that service's privacy and retention policies before uploading sensitive documents.",
  },
];

export default function FAQ() {
  const [open, setOpen] = useState<number | null>(0);
  const safe = useMotionSafe();

  return (
    <section id="faq" className="relative scroll-mt-24 bg-paper py-14 lg:py-16">
      <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-line" />
      <div className="container-x">
        <div className="grid gap-12 lg:grid-cols-12 lg:gap-16">
          <div className="lg:col-span-4">
            <SectionHeading
              eyebrow="Questions"
              title={
                <>
                  Clear answers, <span className="italic font-normal text-walnut">plainly</span> stated.
                </>
              }
              lede="A few things to know before you begin."
            />
          </div>
          <FlipReveal className="lg:col-span-8">
            <dl className="border-t border-line">
              {faqs.map((f, i) => {
                const isOpen = open === i;
                return (
                  <div key={f.q} className="border-b border-line">
                    <dt>
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-controls={`faq-panel-${i}`}
                        id={`faq-button-${i}`}
                        onClick={() => setOpen(isOpen ? null : i)}
                        className="group flex w-full items-start justify-between gap-4 py-4 text-left transition-colors"
                      >
                        <span className="flex items-baseline gap-4">
                          <span className="font-serif text-[13px] italic text-brass">0{i + 1}</span>
                          <span className={cn("font-serif text-[1.25rem] leading-snug transition-colors sm:text-[1.4rem]", isOpen ? "text-ink" : "text-ink/80 group-hover:text-ink")}>
                            {f.q}
                          </span>
                        </span>
                        <span
                          aria-hidden
                          className={cn(
                            "relative mt-2 grid h-6 w-6 shrink-0 place-items-center rounded-full border transition-colors duration-300",
                            isOpen ? "border-navy bg-navy" : "border-line group-hover:border-brass"
                          )}
                        >
                          <span className={cn("absolute h-px w-2.5 transition-colors", isOpen ? "bg-ivory" : "bg-ink")} />
                          <span
                            className={cn(
                              "absolute h-px w-2.5 transition-all duration-300",
                              isOpen ? "rotate-0 bg-ivory opacity-0" : "rotate-90 bg-ink"
                            )}
                          />
                        </span>
                      </button>
                    </dt>
                    <AnimatePresence initial={false}>
                      {isOpen && (
                        <motion.dd
                          id={`faq-panel-${i}`}
                          role="region"
                          aria-labelledby={`faq-button-${i}`}
                          initial={safe ? { height: 0, opacity: 0 } : false}
                          animate={{ height: "auto", opacity: 1 }}
                          exit={safe ? { height: 0, opacity: 0 } : undefined}
                          transition={{ duration: safe ? 0.35 : 0, ease: EASE }}
                          className="overflow-hidden"
                        >
                          <p className="max-w-[40rem] pb-5 pl-9 text-[14px] leading-[1.75] text-muted">{f.a}</p>
                        </motion.dd>
                      )}
                    </AnimatePresence>
                  </div>
                );
              })}
            </dl>
          </FlipReveal>
        </div>
      </div>
    </section>
  );
}
