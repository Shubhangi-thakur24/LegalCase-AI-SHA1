import React from "react";
import { Link } from "react-router-dom";
import Footer from "@/components/Footer";

export const PrivacyPolicyPage: React.FC = () => {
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
              Data Privacy & Sovereign Security Framework
            </span>
            <h1 className="mt-3 font-serif text-3xl md:text-5xl font-bold tracking-tight text-courtroom">
              Privacy Policy
            </h1>
            <p className="mt-4 text-sm md:text-base text-muted leading-relaxed">
              Effective Date: 1 January 2025 · Compliant with the Digital Personal Data Protection Act, 2023 (DPDPA) & IT Rules
            </p>
          </div>

          {/* Privacy Guarantee Box */}
          <div className="mb-10 rounded-lg border border-brass/40 bg-parchment/30 p-5 md:p-6 text-sm text-courtroom leading-relaxed">
            <div className="flex items-center gap-2 font-serif font-bold text-base text-courtroom-deep mb-2">
              <span className="h-2 w-2 rounded-full bg-brass inline-block" />
              Our Core Commitment: Zero Training on Client Work-Product
            </div>
            <p className="text-[13px] text-ink/80 leading-relaxed">
              We understand that advocates, legal researchers, and corporate legal departments operate under solemn confidentiality
              obligations. <strong>LegalCase AI does not use your uploaded pleadings, evidentiary documents, case notes, or private research
              queries to train, fine-tune, or calibrate public AI models.</strong> Your case materials remain segregated, encrypted, and
              under your absolute administrative control.
            </p>
          </div>

          {/* Policy Sections */}
          <div className="space-y-10 text-[15px] leading-relaxed text-ink/90">
            <section id="introduction" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                1. Legislative Scope & Applicability
              </h2>
              <p>
                This Privacy Policy outlines how LegalCase AI collects, processes, stores, and protects personal data and professional
                work-product across our web applications, APIs, and client-side tools. Our policies strictly adhere to the Digital Personal
                Data Protection Act, 2023 (DPDPA), the Information Technology Act, 2000, and the Information Technology (Reasonable Security
                Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011.
              </p>
            </section>

            <section id="information-collected" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                2. Information We Process
              </h2>
              <p className="mb-3">
                We categorize processed information into two distinct classifications:
              </p>
              <div className="grid gap-4 md:grid-cols-2 mt-4">
                <div className="rounded-lg border border-line bg-paper p-4 text-sm">
                  <h3 className="font-serif font-bold text-base text-courtroom mb-2">Account & Identity Data</h3>
                  <p className="text-ink/80 text-[13px] leading-relaxed">
                    Name, professional email address, Bar registration details (optional for advocate verification), billing records, and authentication tokens.
                  </p>
                </div>
                <div className="rounded-lg border border-line bg-paper p-4 text-sm">
                  <h3 className="font-serif font-bold text-base text-courtroom mb-2">Workspace & Case Materials</h3>
                  <p className="text-ink/80 text-[13px] leading-relaxed">
                    Pleadings, charge sheets, contracts, case timelines, courtroom strategy notes, and document highlights uploaded by you into individual case files.
                  </p>
                </div>
              </div>
            </section>

            <section id="purpose" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                3. Purpose of Processing
              </h2>
              <p>
                Data submitted to LegalCase AI is utilized solely for:
              </p>
              <ul className="list-disc pl-5 mt-2 space-y-1.5 text-ink/80 text-[14px]">
                <li>Executing multi-agent semantic retrieval against Indian primary statutes and precedent databases.</li>
                <li>Conducting automated cross-examination simulations and bench persona stress-testing.</li>
                <li>Generating verifiable citation graphs with paragraph-level pinning.</li>
                <li>Maintaining authenticated session state, audit logs, and collaborative workspace permissions.</li>
              </ul>
            </section>

            <section id="security" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                4. Data Security Architecture
              </h2>
              <p>
                We employ defense-in-depth security measures to protect your professional information:
              </p>
              <ul className="list-disc pl-5 mt-2 space-y-1.5 text-ink/80 text-[14px]">
                <li><strong>Encryption:</strong> AES-256 encryption at rest for all stored documents, and TLS 1.3 encryption for data in transit.</li>
                <li><strong>Multi-Tenant Isolation:</strong> Logical and cryptographic separation ensures zero bleed-through across tenant boundaries.</li>
                <li><strong>Role-Based Access:</strong> Granular permissions restricting matter access to authorized team members within your chamber or firm.</li>
                <li><strong>Sovereign Hosting:</strong> Core infrastructure hosted in enterprise-grade data centers located within the Republic of India.</li>
              </ul>
            </section>

            <section id="rights" className="scroll-mt-20">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                5. Your Rights as a Data Principal under DPDPA 2023
              </h2>
              <p className="mb-3">
                Under the Digital Personal Data Protection Act, you hold affirmative rights regarding your personal data:
              </p>
              <ul className="list-disc pl-5 space-y-1.5 text-ink/80 text-[14px]">
                <li><strong>Right of Access & Summary:</strong> Request an export of your stored profile and case telemetry.</li>
                <li><strong>Right to Correction & Erasure:</strong> Purge case folders, uploaded evidence, or entire account profiles with immediate effect.</li>
                <li><strong>Right of Grievance Redressal:</strong> Direct escalation to our designated Grievance Officer.</li>
                <li><strong>Right to Nominate:</strong> Nominate an individual to exercise your rights in the event of incapacity.</li>
              </ul>
            </section>

            <section id="grievance" className="scroll-mt-20 border-t border-line pt-6">
              <h2 className="font-serif text-2xl font-bold text-courtroom mb-3">
                6. Grievance Officer & Statutory Redressal
              </h2>
              <p>
                In compliance with the Information Technology Act, 2000 and the DPDPA 2023, the details of our Data Protection & Grievance Officer are:
              </p>
              <div className="mt-3 p-4 bg-paper rounded border border-line text-sm">
                <p className="font-semibold text-courtroom">Grievance Officer: LegalCase AI Compliance Desk</p>
                <p className="text-muted">Email: grievance-officer@legalcase.ai</p>
                <p className="text-muted">Response Time: Acknowledged within 24 hours; resolved within 15 business days</p>
                <p className="text-muted">Office: LegalCase AI Technologies, Connaught Place, New Delhi 110001, India</p>
              </div>
            </section>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
};

export default PrivacyPolicyPage;
