import { useLocation } from "react-router-dom";
import { FileSearch, ShieldCheck, BookOpen } from "lucide-react";
import { Wordmark } from "@/components/Navbar";
import { LoginForm } from "@/components/auth/forms/LoginForm";

export default function LoginPage() {
  const location = useLocation();
  const state = location.state as { from?: string; reason?: string } | null;
  const intended = state?.from && state.from !== "/login" ? state.from : null;

  return (
    <div className="kd-page">
      <div className="kd-split">
        <aside className="kd-panel" aria-label="LegalCase AI branding">
          <div className="kd-panel-inner">
            <div className="flex h-full flex-col justify-between">
              <div>
                <Wordmark to="/" />
                <p className="kd-brand-sub mt-2">Bilingual Legal Intelligence Platform</p>

                <h1 className="kd-headline mt-6 sm:mt-8">
                  Smarter Legal Research &amp; Analysis
                </h1>
                <p className="kd-body mt-4 sm:mt-6 max-w-[30rem]">
                  Sign in to your LegalCase AI workspace for verifiable precedent search, statutory crosswalks, and evidence-grounded case intelligence.
                </p>

                <ul className="mt-8 sm:mt-10 divide-y divide-line-soft space-y-3">
                  <li className="kd-feature-row py-2.5">
                    <div className="kd-feature-icon-box">
                      <FileSearch className="kd-icon-lg" aria-hidden />
                    </div>
                    <div>
                      <p className="kd-feature-title">Precedent & Statute Search</p>
                      <p className="kd-feature-desc mt-0.5">Find judgments, petitions, and legal provisions across Indian case law.</p>
                    </div>
                  </li>
                  <li className="kd-feature-row py-2.5">
                    <div className="kd-feature-icon-box">
                      <ShieldCheck className="kd-icon-lg" aria-hidden />
                    </div>
                    <div>
                      <p className="kd-feature-title">Evidence-Linked Citations</p>
                      <p className="kd-feature-desc mt-0.5">Every AI insight carries verifiable paragraph and source citations.</p>
                    </div>
                  </li>
                  <li className="kd-feature-row py-2.5">
                    <div className="kd-feature-icon-box">
                      <BookOpen className="kd-icon-lg" aria-hidden />
                    </div>
                    <div>
                      <p className="kd-feature-title">Document Intelligence</p>
                      <p className="kd-feature-desc mt-0.5">Layout-aware bilingual (English & Hindi) OCR, clause extraction, and analysis.</p>
                    </div>
                  </li>
                </ul>
              </div>

              <div className="border-t border-kd-line/30 pt-6 sm:pt-8 mt-auto">
                <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-kd-muted">
                  LegalCase AI &middot; Legal research assistant
                </p>
              </div>
            </div>
          </div>
        </aside>

        <section className="kd-form-side">
          <LoginForm intended={intended} />
        </section>
      </div>
    </div>
  );
}
