import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { EASE, Stagger, Item, useMotionSafe } from "./ui/Motion";
import { ArrowIcon } from "./Hero";

export default function FinalCTA() {
  const safe = useMotionSafe();
  return (
    <section id="final-cta" className="relative scroll-mt-24 overflow-hidden bg-parchment py-16 lg:py-20 paper-grain">
      {/* Editorial rules */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <motion.div
          initial={safe ? { scaleX: 0 } : false}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true }}
          transition={{ duration: safe ? 1 : 0, ease: EASE }}
          className="absolute left-0 right-0 top-6 h-px origin-left bg-brass/40"
        />
        <motion.div
          initial={safe ? { scaleX: 0 } : false}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true }}
          transition={{ duration: safe ? 1 : 0, ease: EASE, delay: safe ? 0.1 : 0 }}
          className="absolute left-0 right-0 bottom-6 h-px origin-right bg-brass/40"
        />
        <div className="absolute left-1/2 top-0 h-6 w-px -translate-x-1/2 bg-brass/40" />
        <div className="absolute left-1/2 bottom-0 h-6 w-px -translate-x-1/2 bg-brass/40" />
      </div>

      <div className="container-x relative">
        <Stagger className="mx-auto max-w-3xl text-center" gap={0.14}>
          <Item>
            <p className="eyebrow">Begin here</p>
          </Item>
          <Item>
            <h2 className="display mt-4 text-[2.4rem] sm:text-5xl lg:text-[3.6rem]">
              Understand the law.
              <br />
              <span className="italic font-normal text-walnut">Start with the evidence.</span>
            </h2>
          </Item>
          <Item>
            <p className="mx-auto mt-5 max-w-lg text-[15px] leading-relaxed text-muted">
              A more connected way to work with legal documents, research and evidence.
            </p>
          </Item>
          <Item>
            <div className="mt-6 flex justify-center">
              <Link to="/register" className="btn-primary !px-8">
                Explore LegalCase
                <ArrowIcon />
              </Link>
            </div>
          </Item>
        </Stagger>
      </div>
    </section>
  );
}
