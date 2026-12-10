import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { ArrowUpRight, ChevronLeft, ChevronRight } from "lucide-react";
import { DEMO_HINDI_CASES, DEMO_STATUTES, LANDMARK_JUDGMENTS } from "@/content/landmarkJudgments";
import {
  ARTICLES,
  CASES,
  CONSTITUTION,
  CONSTITUTION_PUBLICATION,
} from "@/content/legalReferences";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { cn } from "@/utils/cn";
import { EASE, FlipReveal, SectionHeading, useMotionSafe } from "./ui/Motion";

type SourceId = 1 | 2 | 3;
type SourceKind = "case" | "legal" | "evidence";

interface SourceReference {
  id: SourceId;
  kind: SourceKind;
  text: string;
  source: string;
}

const maneka = CASES.manekaGandhi;
const sources: SourceReference[] = [
  {
    id: 1,
    kind: "case",
    text: `In ${maneka.title}, the Supreme Court read “procedure established by law” in Article 21 as requiring a procedure that is fair, just and reasonable.`,
    source: `${maneka.court} · ${maneka.citation} · ${maneka.decided}`,
  },
  {
    id: 2,
    kind: "legal",
    text: "An arrested person must be informed of the grounds of arrest as soon as may be, and may consult, and be defended by, a legal practitioner of their choice.",
    source: `${CONSTITUTION.title} · Article 22(1)`,
  },
  {
    id: 3,
    kind: "evidence",
    text: "An arrested person must be produced before the nearest magistrate within twenty-four hours of arrest, excluding the time needed for the journey.",
    source: `${CONSTITUTION.title} · Article 22(2)`,
  },
];

type ElementMap = Record<SourceId, HTMLElement | null>;

function anchorPosition(element: HTMLElement, root: HTMLElement, side: "left" | "right") {
  let x = side === "right" ? element.offsetWidth + 4 : -4;
  let y = element.offsetHeight / 2;
  let node: HTMLElement | null = element;
  while (node && node !== root) {
    x += node.offsetLeft;
    y += node.offsetTop;
    node = node.offsetParent instanceof HTMLElement ? node.offsetParent : null;
  }
  return node === root ? { x, y } : null;
}

function markerClasses(kind: SourceKind, active: boolean) {
  if (active) return "border-copper bg-copper text-paper";
  if (kind === "case") return "border-walnut/50 bg-parchment text-walnut";
  if (kind === "legal") return "border-copper/40 bg-copper-soft text-copper";
  return "border-brass/50 bg-ivory text-walnut";
}

function highlightClasses(kind: SourceKind, active: boolean) {
  return cn(
    "document-highlight transition-colors duration-200",
    kind === "case" && "bg-walnut/14",
    kind === "legal" && "bg-copper/12",
    kind === "evidence" && "bg-brass/20",
    active && "!bg-brass/30"
  );
}

export default function Evidence() {
  const rootRef = useRef<HTMLDivElement>(null);
  const markersRef = useRef<ElementMap>({ 1: null, 2: null, 3: null });
  const cardsRef = useRef<ElementMap>({ 1: null, 2: null, 3: null });
  const [selected, setSelected] = useState<SourceId>(1);
  const [preview, setPreview] = useState<SourceId | null>(null);
  const [paths, setPaths] = useState<Record<SourceId, string>>({ 1: "", 2: "", 3: "" });
  const desktop = useMediaQuery("(min-width: 1024px)");
  const safe = useMotionSafe();
  const active = preview ?? selected;

  useEffect(() => {
    const root = rootRef.current;
    if (!desktop || !root) {
      setPaths({ 1: "", 2: "", 3: "" });
      return;
    }
    let frame = 0;
    let disposed = false;
    const measure = () => {
      if (disposed) return;
      const next: Record<SourceId, string> = { 1: "", 2: "", 3: "" };
      for (const source of sources) {
        const marker = markersRef.current[source.id];
        const card = cardsRef.current[source.id];
        if (!marker || !card) continue;
        const start = anchorPosition(marker, root, "right");
        const end = anchorPosition(card, root, "left");
        if (!start || !end) continue;
        const panel = root.querySelector<HTMLElement>("[data-interpretation-panel]");
        const middle = panel ? panel.offsetLeft - 24 : (start.x + end.x) / 2;
        const direction = Math.sign(end.y - start.y) || 1;
        const bend = Math.min(10, Math.abs(end.y - start.y) / 2);
        next[source.id] = `M ${start.x} ${start.y} H ${middle - bend} Q ${middle} ${start.y} ${middle} ${start.y + direction * bend} V ${end.y - direction * bend} Q ${middle} ${end.y} ${middle + bend} ${end.y} H ${end.x} ${end.y}`;
      }
      setPaths(next);
    };
    const schedule = () => {
      window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(measure);
    };
    schedule();
    const observer = new ResizeObserver(schedule);
    observer.observe(root);
    window.addEventListener("resize", schedule);
    void document.fonts?.ready.then(() => { if (!disposed) schedule(); });
    return () => {
      disposed = true;
      observer.disconnect();
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resize", schedule);
    };
  }, [desktop]);

  const interaction = (id: SourceId) => ({
    onMouseEnter: () => setPreview(id),
    onMouseLeave: () => setPreview(null),
    onFocus: () => setPreview(id),
    onBlur: () => setPreview(null),
    onClick: () => setSelected(id),
  });

  return (
    <section id="intelligence" className="scroll-mt-24 border-t border-line bg-parchment/40 py-14 lg:py-20">
      <div className="container-x">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <SectionHeading
            eyebrow="Evidence-first intelligence"
            title={<>See the passage.<br /><span className="font-normal italic text-walnut">Follow the source.</span></>}
            lede="Highlighted passages remain beside their linked interpretation, so every conclusion can be checked against the legal record."
          />
          <p className="max-w-sm text-[12px] leading-relaxed text-muted lg:pb-1">
            This public illustration uses the official text of the Constitution of India and a reported judgment of the Supreme Court of India.
          </p>
        </div>

        <FlipReveal className="mt-8" delay={0.05}>
          <div ref={rootRef} className="relative grid items-stretch gap-5 lg:grid-cols-12 lg:gap-12">
            <article className="paper-sheet min-w-0 overflow-hidden rounded-[4px] lg:col-span-7" aria-labelledby="constitutional-source-title">
              <header className="flex min-h-12 flex-wrap items-center justify-between gap-3 border-b border-line bg-ivory px-4 py-3 sm:px-6">
                <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
                  <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Document viewer</span>
                  <span className="text-[12px] text-muted">{CONSTITUTION.title} · Part III</span>
                </div>
                <div className="flex items-center gap-3 text-muted" aria-label="Articles 21 to 22">
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
                  <span className="font-serif text-[12px] italic">Articles 21 – 22</span>
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden />
                </div>
              </header>

              <div className="px-5 pb-5 pt-8 text-center sm:px-8 sm:pt-10">
                <h3 id="constitutional-source-title" className="text-[10px] font-semibold uppercase tracking-[0.22em] text-muted">{CONSTITUTION.partIII}</h3>
                <span className="mx-auto mt-2 block h-px w-20 bg-brass/60" aria-hidden />
              </div>

              <div className="font-serif text-[16px] leading-[1.85] text-ink/90 sm:text-[18px]">
                <ArticleRow number="21">
                  <span className="text-muted">{ARTICLES["21"].heading}.</span>{" "}
                  No person shall be deprived of his life or personal liberty except according to{" "}
                  <span className={highlightClasses("case", active === 1)}>procedure established by law</span>
                  <SourceMarker source={sources[0]} active={active === 1} markerRef={(element) => { markersRef.current[1] = element; }} interaction={interaction(1)} />.
                </ArticleRow>

                <ArticleRow number="22(1)">
                  <span className="text-muted">{ARTICLES["22(1)"].heading}.</span>{" "}
                  No person who is arrested shall be detained in custody without being informed, as soon as may be, of the grounds for such arrest nor shall he be denied{" "}
                  <span className={highlightClasses("legal", active === 2)}>the right to consult, and to be defended by, a legal practitioner of his choice</span>
                  <SourceMarker source={sources[1]} active={active === 2} markerRef={(element) => { markersRef.current[2] = element; }} interaction={interaction(2)} />.
                </ArticleRow>

                <ArticleRow number="22(2)">
                  Every person who is arrested and detained in custody shall be{" "}
                  <span className={highlightClasses("evidence", active === 3)}>produced before the nearest magistrate within a period of twenty-four hours of such arrest</span>
                  <SourceMarker source={sources[2]} active={active === 3} markerRef={(element) => { markersRef.current[3] = element; }} interaction={interaction(3)} />{" "}
                  excluding the time necessary for the journey from the place of arrest to the court of the magistrate and no such person shall be detained in custody beyond the said period without the authority of a magistrate.
                </ArticleRow>
              </div>

              <footer className="mx-5 mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-line py-4 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted sm:mx-8">
                <span>Source · {CONSTITUTION_PUBLICATION.publisher}</span>
                <a href={CONSTITUTION_PUBLICATION.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-walnut transition-colors hover:text-copper">
                  Official text <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
                  <span className="sr-only">(PDF, opens in a new tab)</span>
                </a>
              </footer>
            </article>

            {desktop && (
              <svg aria-hidden className="pointer-events-none absolute inset-0 z-10 hidden h-full w-full overflow-visible text-copper lg:block">
                {sources.map((source) => paths[source.id] && (
                  <motion.path
                    key={source.id}
                    d={paths[source.id]}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={active === source.id ? 1.5 : 1}
                    strokeLinecap="round"
                    initial={safe ? { pathLength: 0, opacity: 0 } : false}
                    animate={{ pathLength: 1, opacity: active === source.id ? 0.75 : 0.28 }}
                    transition={{ duration: safe ? 0.7 : 0, ease: EASE, delay: safe ? source.id * 0.08 : 0 }}
                  />
                ))}
              </svg>
            )}

            <aside data-interpretation-panel className="relative flex min-w-0 flex-col rounded-[4px] border border-copper/30 bg-paper shadow-paper lg:col-span-5" aria-labelledby="interpretation-title">
              <header className="flex min-h-12 flex-wrap items-center justify-between gap-3 border-b border-copper/20 bg-copper-soft/65 px-5 py-3">
                <span className="inline-flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-copper">
                  <span className="h-2 w-2 rounded-full bg-copper" aria-hidden />
                  AI interpretation
                </span>
                <span className="text-[11px] text-muted">Traced to sources</span>
              </header>

              <div className="flex-1 px-5 py-5 sm:px-6 sm:py-6">
                <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">What these provisions establish</p>
                <h3 id="interpretation-title" className="mt-3 font-serif text-[1.35rem] leading-snug text-ink sm:text-[1.55rem]">
                  Article 22 attaches specific safeguards to arrest; Article 21 governs the procedure by which liberty may be curtailed.
                </h3>

                <ol className="mt-6 space-y-3">
                  {sources.map((source) => (
                    <li key={source.id}>
                      <button
                        type="button"
                        aria-pressed={active === source.id}
                        aria-describedby={`source-note-${source.id}`}
                        {...interaction(source.id)}
                        className={cn(
                          "group flex w-full items-start gap-3 rounded-[3px] border p-3 text-left transition-colors sm:p-4",
                          active === source.id ? "border-copper/50 bg-copper-soft/45" : "border-line bg-paper hover:border-brass"
                        )}
                      >
                        <span
                          ref={(element) => { cardsRef.current[source.id] = element; }}
                          className={cn("relative grid h-7 w-7 shrink-0 place-items-center rounded-full border text-[11px] font-semibold", markerClasses(source.kind, active === source.id))}
                        >
                          {source.id}
                        </span>
                        <span className="min-w-0">
                          <span className="block text-[13.5px] leading-relaxed text-ink/85">{source.text}</span>
                          <span id={`source-note-${source.id}`} className="mt-2 block text-[10.5px] leading-relaxed text-muted">
                            {source.source}
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ol>

                <p className="mt-5 border-t border-line pt-4 text-[11.5px] leading-relaxed text-muted">
                  Illustration using official constitutional text and a reported Supreme Court judgment. In your workspace, interpretation is generated for your documents and cites the passage, page and source it relies on.
                </p>
              </div>
            </aside>
          </div>
        </FlipReveal>

        <section aria-labelledby="demo-legal-documents-title" className="mt-8 border-t border-line">
          <div className="bg-ivory/70 px-5 py-3 sm:px-6">
            <h3 id="demo-legal-documents-title" className="text-[10px] font-semibold tracking-[0.16em] text-muted">DEMO LEGAL DOCUMENTS · OFFICIAL SOURCES</h3>
          </div>
          <ul className="divide-y divide-line-soft border-x border-b border-line bg-paper">
            {LANDMARK_JUDGMENTS.map((document) => (
              <li key={document.title} className="flex min-w-0 flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                <div className="min-w-0">
                  <h4 className="font-serif text-[16px] leading-snug text-ink">{document.title}</h4>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted">{document.citation} · {document.decided} · {document.caseNumber}</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted">हिन्दी: {document.hindiStatus}</p>
                </div>
                <div className="flex shrink-0 flex-wrap gap-x-4 gap-y-2 text-[12px]">
                  <a href={document.englishPdf} download className="min-h-11 inline-flex items-center text-walnut underline underline-offset-4 hover:text-copper">English PDF</a>
                  <a href={document.sourceUrl} target="_blank" rel="noreferrer" className="min-h-11 inline-flex items-center text-muted underline underline-offset-4 hover:text-ink">Official source</a>
                </div>
              </li>
            ))}
            {DEMO_HINDI_CASES.map((document) => (
              <li key={document.title} className="flex min-w-0 flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                <div className="min-w-0">
                  <h4 className="font-serif text-[16px] leading-snug text-ink">{document.title}</h4>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted">Hindi judgment · {document.citation} · {document.decided} · {document.caseNumber}</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted">{document.coram} · Official e-SCR Hindi translation; for general information.</p>
                </div>
                <div className="flex shrink-0 flex-wrap gap-x-4 gap-y-2 text-[12px]">
                  <a href={document.hindiPdf} download className="min-h-11 inline-flex items-center text-walnut underline underline-offset-4 hover:text-copper">Hindi PDF</a>
                  <a href={document.sourceUrl} target="_blank" rel="noreferrer" className="min-h-11 inline-flex items-center text-muted underline underline-offset-4 hover:text-ink">Official Hindi PDF</a>
                  <a href={document.portalUrl} target="_blank" rel="noreferrer" className="min-h-11 inline-flex items-center text-muted underline underline-offset-4 hover:text-ink">e-SCR portal</a>
                </div>
              </li>
            ))}
            {DEMO_STATUTES.map((statute) => (
              <li key={statute.title} className="flex min-w-0 flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                <div className="min-w-0">
                  <h4 className="font-serif text-[16px] leading-snug text-ink">{statute.title}</h4>
                  <p className="mt-1 font-devanagari text-[12px] text-muted">{statute.hindiTitle} · {statute.actNumber}</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-muted">Hindi PDF supplied for the demo; both official language versions are linked at India Code.</p>
                </div>
                <div className="flex shrink-0 flex-wrap gap-x-4 gap-y-2 text-[12px]">
                  <a href={statute.hindiPdf} download className="min-h-11 inline-flex items-center text-walnut underline underline-offset-4 hover:text-copper">Hindi PDF</a>
                  <a href={statute.hindiSourceUrl} target="_blank" rel="noreferrer" className="min-h-11 inline-flex items-center text-muted underline underline-offset-4 hover:text-ink">Official Hindi</a>
                  <a href={statute.englishSourceUrl} target="_blank" rel="noreferrer" className="min-h-11 inline-flex items-center text-muted underline underline-offset-4 hover:text-ink">Official English</a>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </section>
  );
}

function ArticleRow({ number, children }: { number: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[54px_minmax(0,1fr)] border-t border-line-soft first:border-t-0 sm:grid-cols-[80px_minmax(0,1fr)]">
      <div className="border-r border-line-soft bg-ivory/60 px-2 py-6 text-center font-serif text-[11px] italic text-muted sm:py-8">{number}</div>
      <p className="min-w-0 px-5 py-6 sm:px-8 sm:py-8">{children}</p>
    </div>
  );
}

function SourceMarker({
  source,
  active,
  markerRef,
  interaction,
}: {
  source: SourceReference;
  active: boolean;
  markerRef: (element: HTMLSpanElement | null) => void;
  interaction: {
    onMouseEnter: () => void;
    onMouseLeave: () => void;
    onFocus: () => void;
    onBlur: () => void;
    onClick: () => void;
  };
}) {
  return (
    <button
      type="button"
      aria-label={`Show source ${source.id}`}
      aria-pressed={active}
      {...interaction}
      className="relative -top-[0.12em] ml-1 inline-flex rounded-full align-baseline"
    >
      <span ref={markerRef} className={cn("grid h-[22px] w-[22px] place-items-center rounded-full border font-sans text-[10px] font-semibold transition-colors", markerClasses(source.kind, active))}>
        {source.id}
      </span>
    </button>
  );
}
