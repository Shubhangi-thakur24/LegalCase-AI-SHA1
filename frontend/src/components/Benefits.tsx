import { Link } from "react-router-dom";
import { Reveal, SectionHeading, Stagger, Item } from "./ui/Motion";

const benefits = [
  {
    t: "Understand complex legal documents",
    d: "Dense judgments and contracts become navigable — structured, summarised and explained without losing the original text.",
  },
  {
    t: "Keep research connected to case context",
    d: "Provisions, commentary and precedents are retrieved for the matter at hand and attached to the passages they concern.",
  },
  {
    t: "Follow the evidence behind AI analysis",
    d: "Each observation points to a page, paragraph or source, so you can verify rather than take it on trust.",
  },
  {
    t: "Work across Hindi and English",
    d: "Read, ask and receive explanations in either language, with legal terminology kept consistent.",
  },
  {
    t: "Discover related cases",
    d: "Find matters with similar facts, issues or reasoning through semantic retrieval, with matching passages shown.",
  },
  {
    t: "Practise structured legal reasoning",
    d: "Rehearse arguments, meet counterarguments and receive feedback on grounding and structure in an educational setting.",
  },
];

export default function Benefits() {
  return (
    <section className="relative bg-ivory py-24 lg:py-32">
      <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-line" />
      <div className="container-x">
        <div className="grid gap-12 lg:grid-cols-12 lg:gap-16">
          <div className="lg:col-span-4">
            <div className="lg:sticky lg:top-32">
              <SectionHeading
                eyebrow="Practical outcomes"
                title={
                  <>
                    Made for the <span className="italic font-normal text-walnut">work</span>, not the demo.
                  </>
                }
                lede="What changes when documents, knowledge, evidence and analysis sit in the same frame."
              />
              <Reveal delay={0.2} className="mt-8">
                <Link to="/register" className="btn-primary">
                  Explore LegalCase
                </Link>
              </Reveal>
            </div>
          </div>

          <div className="lg:col-span-8">
            <Stagger className="grid gap-px border border-line bg-line sm:grid-cols-2" gap={0.08} amount={0.15}>
              {benefits.map((b, i) => (
                <Item key={b.t} className="bg-paper">
                  <div className="group flex h-full flex-col p-7 transition-colors duration-300 hover:bg-ivory/70 sm:p-8">
                    <span className="font-serif text-[13px] italic text-brass">0{i + 1}</span>
                    <h3 className="mt-6 font-serif text-[1.55rem] font-medium leading-[1.15] text-ink">{b.t}</h3>
                    <p className="mt-3 text-[14.5px] leading-relaxed text-muted">{b.d}</p>
                    <span aria-hidden className="mt-auto pt-6 text-brass opacity-0 transition-all duration-300 group-hover:translate-x-1 group-hover:opacity-100">
                      →
                    </span>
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
