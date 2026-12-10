import { Wordmark } from "./Navbar";
import { RotateCcw } from "lucide-react";
import { DISCLAIMER } from "@/content/legalReferences";

const nav = [
  { label: "Features", href: "#features" },
  { label: "Workflow", href: "#how-it-works" },
  { label: "Intelligence", href: "#intelligence" },
  { label: "Courtroom", href: "#courtroom" },
  { label: "About", href: "#about" },
];

const legal = [
  { label: "Privacy", href: "#" },
  { label: "Terms", href: "#" },
  { label: "Responsible AI", href: "#" },
];

export default function Footer({ onReplayIntro }: { onReplayIntro?: () => void }) {
  return (
    <footer id="about" className="scroll-mt-24 border-t border-line bg-ivory">
      <div className="container-x py-10">
        <div className="grid grid-cols-2 gap-8 md:grid-cols-12">
          <div className="col-span-2 md:col-span-5">
            <Wordmark />
            <p className="mt-5 max-w-sm text-[14px] leading-relaxed text-muted">
              Explainable legal intelligence for lawyers, advocates, legal researchers and law students.
            </p>
            <p className="mt-4 font-devanagari text-[14px] text-walnut">कानून को देखें। साक्ष्य को समझें।</p>
            {onReplayIntro && <button type="button" onClick={onReplayIntro} className="nav-link mt-4 inline-flex min-h-11 items-center gap-2 text-[13px]">
              <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Replay intro
            </button>}
          </div>

          <div className="md:col-span-3 md:col-start-7">
            <p className="text-[10px] font-semibold tracking-[0.2em] text-brass">NAVIGATE</p>
            <ul className="mt-4 space-y-2.5">
              {nav.map((l) => (
                <li key={l.href}>
                  <a href={l.href} className="nav-link text-[14px]">
                    {l.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          <div className="md:col-span-3">
            <p className="text-[10px] font-semibold tracking-[0.2em] text-brass">POLICIES</p>
            <ul className="mt-4 space-y-2.5">
              {legal.map((l) => (
                <li key={l.label}>
                  <a href={l.href} className="nav-link text-[14px]">
                    {l.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="mt-8 flex flex-col gap-3 border-t border-line pt-5 text-[12px] text-muted sm:flex-row sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} LegalCase AI. All rights reserved.</p>
          <p className="max-w-xl leading-relaxed sm:text-right">{DISCLAIMER}</p>
        </div>
      </div>
    </footer>
  );
}
