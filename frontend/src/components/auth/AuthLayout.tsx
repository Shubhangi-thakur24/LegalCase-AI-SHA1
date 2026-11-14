import { useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { Languages, Scale, ShieldCheck } from "lucide-react";
import courtroomImg from "@/assets/courtroom-interior.jpg";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";
import { useAuth } from "@/hooks/useAuth";
import { ARTICLES, CONSTITUTION } from "@/content/legalReferences";
import { AuthModeBadge } from "./AuthModeBadge";

export interface AuthVisualCopy {
  eyebrow: string;
  headline: ReactNode;
  note: string;
}

const TRUST_ROWS = [
  { Icon: ShieldCheck, title: "Evidence-linked analysis", detail: "Every AI insight carries a page and paragraph reference." },
  { Icon: Languages, title: "Bilingual workspace", detail: "English and हिन्दी documents, questions and explanations." },
  { Icon: Scale, title: "Educational, not advisory", detail: "LegalCase supports understanding and never replaces counsel." },
];

/** Editorial document surface with legible text — no placeholder bars. */
function DocumentSurface() {
  return (
    <div className="relative w-full max-w-[430px]">
      {/* Rear sheets for depth */}
      <div aria-hidden className="absolute -left-5 top-5 h-full w-full rotate-[-3deg] bg-parchment/45" />
      <div aria-hidden className="absolute -left-2.5 top-2.5 h-full w-full rotate-[-1.5deg] bg-parchment/70" />

      <div className="relative border border-line bg-paper p-6 shadow-paper-lg sm:p-7">
        <div className="flex items-start justify-between gap-4 border-b border-line pb-3.5">
          <div>
            <p className="text-[9.5px] font-semibold uppercase tracking-[0.2em] text-muted">{CONSTITUTION.title}</p>
            <p className="mt-1 font-serif text-[15px] italic leading-snug text-ink">{CONSTITUTION.partIII}</p>
          </div>
          <span className="shrink-0 font-serif text-[13px] italic text-muted">Art. 21</span>
        </div>

        <div className="mt-4 space-y-3.5 font-serif text-[14.5px] leading-[1.72] text-ink/90">
          <p className="text-[13px] text-muted">21. {ARTICLES["21"].heading}.</p>
          <p>
            No person shall be deprived of his life or personal liberty except according to{" "}
            <mark className="relative bg-brass/28 px-0.5 decoration-clone">procedure established by law</mark>.
          </p>
          <p className="text-[13px] text-muted">22. {ARTICLES["22(1)"].heading}.</p>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <span className="inline-flex items-center gap-1.5 border border-brass/45 bg-ivory px-2 py-1 text-[10px] font-semibold tracking-[0.1em] text-walnut">
            <span className="h-1.5 w-1.5 rounded-full bg-brass" aria-hidden />
            SOURCE · ARTICLE 21
          </span>
          <span className="border border-navy/25 bg-paper px-2 py-1 text-[10px] font-semibold tracking-[0.1em] text-navy">
            {CONSTITUTION.source.toUpperCase()} · OFFICIAL TEXT
          </span>
        </div>

        <div className="mt-3 rounded-[3px] border border-indigo-ai/25 bg-indigo-soft/70 p-3.5">
          <p className="text-[9.5px] font-bold uppercase tracking-[0.16em] text-indigo-ai">AI interpretation</p>
          <p className="mt-1.5 font-serif text-[14px] leading-snug text-ink">
            Life or personal liberty may be curtailed only by a procedure established by law — and Article 21 is the source of that requirement.
          </p>
          <p className="mt-2 flex items-center gap-2 text-[10.5px] text-muted">
            <span className="h-px w-5 bg-indigo-ai" aria-hidden />
            traced to Article 21
          </p>
        </div>
      </div>
    </div>
  );
}

export interface AuthLayoutProps {
  /** Short label above the page title, for example "Secure access". */
  eyebrow?: string;
  title: ReactNode;
  subtitle?: ReactNode;
  children: ReactNode;
  /** Rendered below the form, typically cross-links to sibling flows. */
  footer?: ReactNode;
  visual: AuthVisualCopy;
  /** Narrows the form column for focused single-field flows. */
  size?: "default" | "narrow";
}

export function AuthLayout({ eyebrow, title, subtitle, children, footer, visual, size = "default" }: AuthLayoutProps) {
  const reduce = useReducedMotion();
  const panelRef = useRef<HTMLDivElement>(null);
  const { providerMode } = useAuth();

  return (
    <div className="min-h-screen bg-ivory lg:grid lg:min-h-screen lg:grid-cols-[1.08fr_1fr] xl:grid-cols-[1.15fr_1fr]">
      {/* ---------------- Visual panel (desktop) ---------------- */}
      <aside
        ref={panelRef}
        className="relative hidden overflow-hidden bg-navy text-ivory lg:flex lg:flex-col lg:justify-between"
        aria-hidden="true"
      >
        <motion.img
          src={courtroomImg}
          alt=""
          initial={reduce ? false : { scale: 1.1, opacity: 0 }}
          animate={{ scale: 1, opacity: 0.22 }}
          transition={{ duration: 2.2, ease: EASE }}
          className="absolute inset-0 h-full w-full object-cover will-change-transform"
        />
        <div aria-hidden className="absolute inset-0 bg-gradient-to-br from-navy via-navy/92 to-walnut-deep/90" />
        <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-brass/45" />
        <div aria-hidden className="absolute inset-y-0 right-0 w-px bg-ivory/10" />

        <div className="relative flex h-full flex-col justify-between p-10 xl:p-14">
          <div>
            <Link to="/" className="group flex items-center gap-3" tabIndex={-1}>
              <span className="grid h-9 w-9 place-items-center border border-ivory/30">
                <span className="h-3 w-3 rotate-45 border border-brass-light" />
                <span className="absolute h-1 w-1 rounded-full bg-ivory" />
              </span>
              <span className="flex items-baseline gap-2">
                <span className="font-serif text-[1.5rem] font-semibold leading-none text-ivory">LegalCase</span>
                <span className="font-sans text-[10px] font-bold tracking-[0.2em] text-brass-light">AI</span>
              </span>
            </Link>
            <p className="mt-3 text-[11px] font-semibold uppercase tracking-[0.22em] text-ivory/45">
              Legal intelligence workspace
            </p>
          </div>

          <div className="max-w-[34rem]">
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.2em] text-brass-light">{visual.eyebrow}</p>
            <h2 className="mt-5 font-serif text-[2.4rem] font-medium leading-[1.06] text-ivory xl:text-[2.9rem]">
              {visual.headline}
            </h2>
            <p className="mt-5 max-w-lg text-[14.5px] leading-relaxed text-ivory/70">{visual.note}</p>

            <div className="mt-10">
              <DocumentSurface />
            </div>
          </div>

          <ul className="grid gap-3 border-t border-ivory/12 pt-6">
            {TRUST_ROWS.map(({ Icon, title: t, detail }) => (
              <li key={t} className="flex items-start gap-3">
                <Icon className="mt-0.5 h-4 w-4 shrink-0 text-brass-light" aria-hidden />
                <p className="text-[13px] leading-snug text-ivory/75">
                  <span className="font-semibold text-ivory">{t}</span>
                  <span className="text-ivory/55"> — {detail}</span>
                </p>
              </li>
            ))}
          </ul>
        </div>
      </aside>

      {/* ---------------- Mobile visual band ---------------- */}
      <div className="relative overflow-hidden bg-navy text-ivory lg:hidden" aria-hidden="true">
        <img src={courtroomImg} alt="" className="absolute inset-0 h-full w-full object-cover opacity-20" />
        <div aria-hidden className="absolute inset-0 bg-gradient-to-br from-navy via-navy/90 to-walnut-deep/85" />
        <div aria-hidden className="absolute inset-x-0 bottom-0 h-px bg-brass/45" />
        <div className="relative px-6 pb-7 pt-8">
          <Link to="/" className="flex items-center gap-2.5" aria-label="LegalCase AI home">
            <span className="relative grid h-8 w-8 place-items-center border border-ivory/30">
              <span className="h-3 w-3 rotate-45 border border-brass-light" />
              <span className="absolute h-1 w-1 rounded-full bg-ivory" />
            </span>
            <span className="flex items-baseline gap-1.5">
              <span className="font-serif text-[1.3rem] font-semibold leading-none text-ivory">LegalCase</span>
              <span className="font-sans text-[9.5px] font-bold tracking-[0.2em] text-brass-light">AI</span>
            </span>
          </Link>
          <p className="mt-5 text-[10px] font-semibold uppercase tracking-[0.2em] text-brass-light">{visual.eyebrow}</p>
          <h2 className="mt-2.5 font-serif text-[1.75rem] font-medium leading-[1.12] text-ivory">{visual.headline}</h2>
        </div>
      </div>

      {/* ---------------- Form panel ---------------- */}
      <main
        id="main"
        className={cn(
          "flex flex-col justify-center px-5 py-12 sm:px-10 lg:px-14 xl:px-20",
          "min-h-[calc(100vh-0px)]"
        )}
      >
        <div className={cn("mx-auto w-full", size === "narrow" ? "max-w-[26rem]" : "max-w-[30rem]")}>
          <motion.div
            initial={reduce ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduce ? undefined : { opacity: 0, y: -12 }}
            transition={{ duration: 0.8, ease: EASE }}
          >
            {eyebrow && (
              <p className="eyebrow flex items-center gap-3">
                <span className="inline-block h-px w-7 bg-brass" aria-hidden />
                {eyebrow}
              </p>
            )}
            <h1 className="display mt-4 text-[2.15rem] sm:text-[2.5rem]">{title}</h1>
            {subtitle && <div className="mt-4 text-[15px] leading-relaxed text-muted">{subtitle}</div>}
          </motion.div>

          <div className="mt-9">{children}</div>

          {footer && <div className="mt-9 border-t border-line pt-6">{footer}</div>}

          <AuthModeBadge className="mt-8" />

          <p className="mt-4 text-[11.5px] leading-relaxed text-muted">
            {providerMode === "local"
              ? "Sign-in sessions are short-lived and kept on this device only. "
              : "Protected by short-lived access tokens and secure, httpOnly refresh cookies. "}
            LegalCase AI is a research and understanding aid, not a substitute for professional legal advice.
          </p>
        </div>
      </main>
    </div>
  );
}
