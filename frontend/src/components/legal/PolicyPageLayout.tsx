import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import { BRAND } from "@/content/brand";

export interface PolicySection {
  heading: string;
  body: ReactNode;
}

interface Props {
  eyebrow: string;
  title: string;
  /** ISO date (YYYY-MM-DD) the document takes effect. Shown verbatim. */
  effectiveDate: string;
  intro: ReactNode;
  sections: PolicySection[];
  /** Set to false only after a qualified person has reviewed the text. */
  draft?: boolean;
}

/**
 * Shared layout for public policy documents (privacy, terms).
 * Plain typographic page: no cards, no decoration, same chrome as the landing page.
 */
export default function PolicyPageLayout({ eyebrow, title, effectiveDate, intro, sections, draft = true }: Props) {
  return (
    <div className="relative bg-ivory text-ink">
      <Navbar />
      <main id="main" className="container-x pb-20 pt-28 sm:pt-32">
        <article className="mx-auto max-w-3xl">
          <p className="eyebrow">{eyebrow}</p>
          <h1 className="mt-3 font-serif text-[34px] leading-tight text-ink sm:text-[42px]">{title}</h1>
          <p className="mt-3 text-[13.5px] text-muted">
            {BRAND.fullName}. Effective date: {effectiveDate}.
          </p>

          {draft && (
            <p
              role="note"
              className="mt-6 border-l-2 border-brass bg-paper px-4 py-3 text-[13.5px] leading-relaxed text-ink"
            >
              Draft pending legal review. Text in square brackets must be completed before publication. This page is
              not yet a binding document.
            </p>
          )}

          <div className="mt-8 text-[15.5px] leading-relaxed text-ink">{intro}</div>

          <nav aria-label="Sections" className="mt-10 border-y border-line py-5">
            <ol className="grid gap-2 text-[14px] sm:grid-cols-2">
              {sections.map((s, i) => (
                <li key={s.heading}>
                  <a href={`#section-${i + 1}`} className="link-brass">
                    {i + 1}. {s.heading}
                  </a>
                </li>
              ))}
            </ol>
          </nav>

          {sections.map((s, i) => (
            <section key={s.heading} id={`section-${i + 1}`} className="mt-10 scroll-mt-28">
              <h2 className="font-serif text-[24px] leading-snug text-ink">
                {i + 1}. {s.heading}
              </h2>
              <div className="mt-3 space-y-3 text-[15.5px] leading-relaxed text-ink">{s.body}</div>
            </section>
          ))}

          <p className="mt-14 border-t border-line pt-6 text-[13.5px] text-muted">
            Related:{" "}
            <Link to="/privacy" className="link-brass">
              Privacy Policy
            </Link>{" "}
            and{" "}
            <Link to="/terms" className="link-brass">
              Terms and Conditions
            </Link>
            .
          </p>
        </article>
      </main>
      <Footer />
    </div>
  );
}
