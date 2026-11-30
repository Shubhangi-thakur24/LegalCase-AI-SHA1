import React from "react";
import { Link } from "react-router-dom";
import Footer from "@/components/Footer";

export const TermsPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-ivory text-ink flex flex-col font-sans">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-40 border-b border-line bg-ivory/95 backdrop-blur-sm">
        <div className="container-x flex h-16 items-center justify-between">
          <Link to="/" className="flex items-center gap-2 group">
            <div className="flex h-8 w-8 items-center justify-center border border-courtroom bg-courtroom text-ivory transition-transform group-hover:scale-105">
              <span className="font-serif text-lg font-bold">L</span>
            </div>
            <div className="flex flex-col">
              <span className="font-serif text-lg font-bold tracking-tight text-courtroom">LegalCase AI</span>
              <span className="text-[9px] uppercase tracking-widest text-brass -mt-1 font-semibold">India</span>
            </div>
          </Link>

          <nav className="flex items-center gap-4 text-xs font-medium">
            <Link to="/" className="text-muted hover:text-courtroom transition-colors">
              ← Back to Home
            </Link>
            <Link to="/app/library" className="text-muted hover:text-courtroom transition-colors">
              Law Library
            </Link>
            <Link
              to="/login"
              className="rounded border border-courtroom px-3 py-1.5 font-semibold text-courtroom hover:bg-courtroom hover:text-ivory transition-all"
            >
              Sign In
            </Link>
          </nav>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 py-12 md:py-16">
        <div className="container-x max-w-4xl mx-auto">
          {/* Header Banner */}
          <div className="border-b border-line pb-8 mb-10">
            <span className="text-xs font-bold uppercase tracking-[0.2em] text-brass">
              Legal Terms & Operational Agreement
            </span>
            <h1 className="mt-3 font-serif text-3xl md:text-5xl font-bold tracking-tight text-courtroom">
              Terms of Service
            </h1>
            <p className="mt-4 text-sm md:text-base text-muted leading-relaxed">
              Effective Date: 1 January 2025 · Last Updated: 25 November 2026 · Governing Jurisdiction: New Delhi, India
            </p>
          </div>

          {/* Statutory Regulatory Notice */}
          <div className="mb-10 rounded-lg border border-brass/40 bg-parchment/30 p-5 md:p-6 text-sm text-courtroom leading-relaxed">
            <div className="flex items-center gap-2 font-serif font-bold text-base text-courtroom-deep mb-2">
              <span className="h-2 w-2 rounded-full bg-brass inline-block" />
              Statutory Bar Council & Professional Practice Notice
            </div>
            <p className="text-[13px] text-ink/80 leading-relaxed">
              LegalCase AI is an explainable legal research, document intelligence, and courtroom preparation software suite.
              It does <strong>not</strong> constitute a law firm, does not provide legal advice, and does not solicit legal business.
              All insights, citation analyses, and simulated courtroom proceedings are informational aids designed for use by
              qualified advocates, legal counsel, in-house compliance teams, and accredited law researchers. Users remain solely
              responsible for their independent professional judgment under the Advocates Act, 1961.
            </p>
          </div>

          {/* Detailed Clauses */}
          <div className="space-y-10 text-[15px] leading-relaxed text-ink/90">
            <section id="acceptance" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                1. Acceptance of Terms
              </h2>
              <p>
                By creating an account, accessing our primary law databases, uploading case materials, or utilizing the courtroom simulation
                features on LegalCase AI, you represent and warrant that you are at least 18 years of age and hold the authority to bind
                yourself or your represented enterprise to these Terms of Service. If you do not accept these terms, you must discontinue use immediately.
              </p>
            </section>

            <section id="services" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                2. Nature of Services Provided
              </h2>
              <p className="mb-3">
                LegalCase AI delivers multi-agent legal intelligence tailored to the Indian legal architecture, including:
              </p>
              <ul className="list-disc pl-5 space-y-2 text-ink/80 text-[14px]">
                <li>
                  <strong>Primary Indian Law Repository:</strong> Central & State Bare Acts (including Bharatiya Nyaya Sanhita, Bharatiya Nagarik Suraksha Sanhita, and Bharatiya Sakshya Adhiniyam), Supreme Court judgments, 25 High Courts, and Central Tribunals (NCLT, ITAT, NGT, CESTAT).
                </li>
                <li>
                  <strong>Knowledge Graph Citation Explorer:</strong> Dynamic cross-referencing of statutory provisions, overruled precedents, and constitutional bench judgments.
                </li>
                <li>
                  <strong>Courtroom Simulator & Strategy Evaluator:</strong> Adversarial argument benchmarking with bench persona modeling and question anticipation.
                </li>
                <li>
                  <strong>Bilingual Analysis:</strong> Multi-language document parsing and bilingual cross-referencing in English and Hindi.
                </li>
              </ul>
            </section>

            <section id="privilege" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                3. Confidentiality & Attorney-Client Privilege
              </h2>
              <p>
                We recognize the sacred nature of attorney-client privilege and confidential litigation work-product under Sections 126 through 129
                of the Indian Evidence Act, 1872 (and corresponding sections of the Bharatiya Sakshya Adhiniyam, 2023). Case briefs, pleadings,
                and evidentiary exhibits uploaded into your dedicated private workspace are cryptographically isolated with tenant-specific
                encryption keys and are <strong>never</strong> used to train foundation models or surfaced to external third parties.
              </p>
            </section>

            <section id="conduct" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                4. Professional Responsibility & Verification
              </h2>
              <p>
                The user acknowledges that statutory interpretations, case law citations, and algorithmic summaries generated by the platform
                are computer-generated advisory references. While our multi-agent architecture employs rigorous multi-step citation checking,
                the final verification of citations against official court gazettes, India Code publications, and certified court transcripts
                remains the non-delegable duty of the practicing advocate before presenting filings in any judicial forum.
              </p>
            </section>

            <section id="intellectual-property" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                5. Intellectual Property
              </h2>
              <p>
                All proprietary algorithms, knowledge graph schemas, user interfaces, branding, and interactive simulations are the exclusive
                intellectual property of LegalCase AI. Primary law statutes and reported judicial decisions accessible in the Law Library
                remain in the public domain or under their respective CC BY 4.0 government open-access licenses. You retain full ownership
                over all client briefs, arguments, and memoranda authored within your workspace.
              </p>
            </section>

            <section id="termination" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                6. Account Termination & Data Deletion
              </h2>
              <p>
                You may terminate your account at any time through your Profile Settings. Upon termination, all case records, analysis logs,
                and uploaded documents are immediately scheduled for permanent cryptographic deletion from our production databases, compliant
                with the Digital Personal Data Protection Act, 2023 (DPDPA).
              </p>
            </section>

            <section id="governing-law" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                7. Governing Law & Dispute Resolution
              </h2>
              <p>
                These Terms are governed by and construed in accordance with the substantive laws of the Republic of India. Any controversy,
                dispute, or claim arising out of or relating to these terms shall be subject to the exclusive jurisdiction of the competent
                courts located in New Delhi, India.
              </p>
            </section>

            <section id="contact" className="scroll-mt-20 border-t border-line pt-6">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                8. Contact & Legal Notices
              </h2>
              <p>
                For questions regarding these Terms, compliance inquiries, or institutional agreements, please reach out to:
              </p>
              <div className="mt-3 p-4 bg-paper rounded border border-line text-sm">
                <p className="font-semibold text-courtroom">LegalCase AI Grievance & Legal Affairs</p>
                <p className="text-muted">Email: legal@legalcase.ai</p>
                <p className="text-muted">Address: Barakhamba Road, Connaught Place, New Delhi 110001, India</p>
              </div>
            </section>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
};

export default TermsPage;
