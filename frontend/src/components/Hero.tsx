import { useRef } from "react";
import { motion, useScroll, useSpring, useTransform } from "framer-motion";
import { Link } from "react-router-dom";
import heroImg from "@/assets/hero-courtroom.jpg";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { BRAND } from "@/content/brand";
import { EASE, useMotionSafe } from "./ui/Motion";

const textVariants = {
  hidden: { opacity: 0, y: 26 },
  show: (i: number) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.85, ease: EASE, delay: 0.08 + i * 0.09 },
  }),
};

export default function Hero({ entranceReady = true }: { entranceReady?: boolean }) {
  const safe = useMotionSafe();
  const sectionRef = useRef<HTMLElement>(null);
  const desktop = useMediaQuery("(min-width: 768px) and (pointer: fine)");
  const { scrollYProgress } = useScroll({ target: sectionRef, offset: ["start start", "end start"] });
  const progress = useSpring(scrollYProgress, { stiffness: 120, damping: 30, mass: 0.5 });
  const imageY = useTransform(
    progress,
    [0, 1],
    safe ? (desktop ? ["-5%", "5%"] : ["-2%", "2%"]) : ["0%", "0%"]
  );
  const copyY = useTransform(progress, [0, 1], [0, safe && desktop ? 24 : 0]);
  const show = entranceReady || !safe;

  return (
    <section
      ref={sectionRef}
      className="relative overflow-hidden pt-28 pb-12 sm:pt-32 lg:pt-36 lg:pb-16"
      aria-labelledby="hero-title"
    >
      {/* Editorial background rule + soft vignette */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="absolute inset-y-0 left-1/2 hidden w-px bg-line/60 lg:block" style={{ left: "58%" }} />
        <div className="absolute -top-40 right-[-10%] h-[520px] w-[520px] rounded-full bg-parchment/50 blur-3xl" />
      </div>

      <div className="container-x relative">
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-8">
          {/* Copy */}
          <motion.div style={{ y: copyY }} className="relative z-10 lg:col-span-6 lg:pr-8">
            <motion.p
              custom={0}
              variants={textVariants}
              initial={safe ? "hidden" : false}
              animate={show ? "show" : "hidden"}
              className="eyebrow flex items-center gap-3"
            >
              <span className="inline-block h-px w-8 bg-brass" aria-hidden />
              Legal Intelligence, Reimagined
            </motion.p>

            <motion.h1
              id="hero-title"
              custom={1}
              variants={textVariants}
              initial={safe ? "hidden" : false}
              animate={show ? "show" : "hidden"}
              className="display mt-6 text-[3rem] sm:text-[3.9rem] lg:text-[4.6rem] xl:text-[5.2rem]"
            >
              See the Law.
              <br />
              <span className="italic font-normal text-walnut">Understand</span> the Evidence.
            </motion.h1>

            <motion.p
              custom={2}
              variants={textVariants}
              initial={safe ? "hidden" : false}
              animate={show ? "show" : "hidden"}
              className="mt-7 max-w-[34rem] text-[16px] leading-[1.7] text-muted sm:text-[17px]"
            >
              Built for {BRAND.audience.toLowerCase()} working with documents, case context and
              evidence-grounded analysis.
            </motion.p>

            <motion.div
              custom={3}
              variants={textVariants}
              initial={safe ? "hidden" : false}
              animate={show ? "show" : "hidden"}
              className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center"
            >
              <Link to="/register" className="btn-primary">
                Explore LegalCase
                <ArrowIcon />
              </Link>
              <a href="#how-it-works" className="btn-secondary">
                See the Workflow
              </a>
            </motion.div>
          </motion.div>

          {/* Visual */}
          <div className="relative lg:col-span-6">
            <div className="relative mx-auto w-full max-w-[500px] lg:ml-auto lg:mr-0">
              {/* Frame */}
              <motion.div
                initial={safe ? { opacity: 0, clipPath: "inset(6% 6% 6% 6%)" } : false}
                animate={show ? { opacity: 1, clipPath: "inset(0% 0% 0% 0%)" } : { opacity: 0, clipPath: "inset(6% 6% 6% 6%)" }}
                transition={{ duration: safe ? 1.2 : 0, ease: EASE, delay: safe ? 0.2 : 0 }}
                className="relative aspect-[4/3] overflow-hidden rounded-[4px] bg-parchment shadow-paper-lg sm:aspect-[5/6]"
              >
                <motion.div style={{ y: imageY }} className="absolute inset-x-0 -inset-y-[12%]">
                  <motion.img
                    src={heroImg}
                    alt="A lawyer's desk with bound law volumes, tied case files, a printed judgment and a fountain pen in warm window light"
                    initial={safe ? { scale: 1.06 } : false}
                    animate={{ scale: show ? 1 : 1.06 }}
                    transition={{ duration: safe ? 1.6 : 0, ease: EASE }}
                    className="h-full w-full object-cover"
                    loading="eager"
                    fetchPriority="high"
                  />
                </motion.div>
                <div
                  aria-hidden
                  className="absolute inset-0 bg-gradient-to-t from-navy/25 via-transparent to-transparent"
                />
                <div aria-hidden className="absolute inset-0 ring-1 ring-inset ring-black/10 rounded-[4px]" />
              </motion.div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export function ArrowIcon({ className = "h-3.5 w-3.5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" fill="none" className={className} aria-hidden>
      <path d="M2 8h11M9 4l4 4-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
