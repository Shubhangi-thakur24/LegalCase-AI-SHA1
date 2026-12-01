import { motion } from "framer-motion";
import { EASE, useMotionSafe } from "./ui/Motion";

const steps = [
  { number: "01", title: "Upload", copy: "Bring a legal document into your case." },
  { number: "02", title: "Understand", copy: "Read its structure, facts and context." },
  { number: "03", title: "Retrieve", copy: "Find relevant provisions and related cases." },
  { number: "04", title: "Analyze", copy: "Connect observations to supporting passages." },
  { number: "05", title: "Explain", copy: "Review cited explanations in English or Hindi." },
];

export default function HowItWorks() {
  const safe = useMotionSafe();

  return (
    <section id="how-it-works" aria-labelledby="workflow-title" className="mt-10 scroll-mt-24 border-t border-line pt-7">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h3 id="workflow-title" className="font-serif text-[1.6rem] font-medium leading-tight text-ink">
          The <span className="font-normal italic text-walnut">workflow.</span>
        </h3>
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted sm:hidden">
          Swipe to follow
        </p>
      </div>

      <div className="no-scrollbar -mx-5 mt-6 overflow-x-auto px-5 pb-3 sm:mx-0 sm:px-0">
        <div className="relative min-w-[760px] py-2">
          <div aria-hidden className="absolute left-[4%] right-[4%] top-[21px] h-px bg-line" />
          <motion.div
            aria-hidden
            initial={safe ? { scaleX: 0 } : false}
            whileInView={{ scaleX: 1 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: safe ? 1.6 : 0, ease: EASE, delay: safe ? 0.12 : 0 }}
            className="absolute left-[4%] right-[4%] top-[21px] h-px origin-left bg-brass"
          />

          <ol className="relative grid grid-cols-5 gap-6">
            {steps.map((step, index) => (
              <motion.li
                key={step.number}
                initial={safe ? { opacity: 0, x: 34 } : false}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true, amount: 0.45 }}
                transition={{ duration: safe ? 0.65 : 0, ease: EASE, delay: safe ? 0.18 + index * 0.16 : 0 }}
                className="relative min-w-0"
              >
                <motion.span
                  aria-hidden
                  initial={safe ? { scale: 0.72, backgroundColor: "var(--color-paper)" } : false}
                  whileInView={safe
                    ? {
                        scale: [0.72, 1.22, 1],
                        backgroundColor: ["var(--color-paper)", "var(--color-brass)", "var(--color-paper)"],
                      }
                    : undefined}
                  viewport={{ once: true, amount: 0.45 }}
                  transition={{ duration: 0.65, ease: EASE, delay: 0.26 + index * 0.16 }}
                  className="relative z-10 grid h-7 w-7 place-items-center rounded-full border border-brass bg-paper font-serif text-[11px] italic text-walnut shadow-[0_0_0_5px_var(--color-ivory)]"
                >
                  {step.number}
                </motion.span>

                <div className="mt-4 pr-3">
                  <h4 className="font-serif text-[20px] font-medium leading-tight text-ink">{step.title}</h4>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{step.copy}</p>
                </div>
              </motion.li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}