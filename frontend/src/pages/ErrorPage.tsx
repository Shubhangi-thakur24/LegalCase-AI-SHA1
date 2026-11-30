import React from "react";
import { useNavigate } from "react-router-dom";
import { RotateCw, ShieldCheck, ArrowLeft, Scale } from "lucide-react";

interface ErrorPageProps {
  onReset?: () => void;
}

export const ErrorPage: React.FC<ErrorPageProps> = ({ onReset }) => {
  const navigate = useNavigate();

  const handleReload = () => {
    if (onReset) {
      try {
        onReset();
      } catch {
        // fallback
      }
    }
    window.location.reload();
  };

  const handleReturnHome = () => {
    if (onReset) {
      try {
        onReset();
      } catch {
        // fallback
      }
    }
    navigate("/dashboard");
  };

  return (
    <div className="min-h-screen bg-ivory text-ink flex items-center justify-center py-12 px-5 sm:px-6">
      <div className="max-w-xl w-full bg-paper rounded-2xl border border-line shadow-paper-lg p-7 sm:p-10 text-center space-y-6 relative">
        {/* Open Library Judicial Scale Icon */}
        <div className="flex justify-center">
          <div className="w-14 h-14 rounded-full bg-parchment/70 border border-line flex items-center justify-center text-courtroom shadow-xs">
            <Scale className="w-7 h-7 text-courtroom" aria-hidden="true" />
          </div>
        </div>

        {/* Bilingual Judicial Notice (Zero Technical Jargon) */}
        <div className="space-y-3">
          <span className="inline-block px-3.5 py-1 rounded-full text-[11px] font-mono font-medium tracking-wider uppercase bg-parchment/60 text-courtroom border border-line">
            न्यायिक सूचना • Judicial Notice
          </span>
          <h1 className="text-2xl sm:text-3xl font-serif font-bold text-courtroom tracking-tight">
            Chamber Temporarily Unavailable
          </h1>
          <p className="text-sm text-muted leading-relaxed max-w-md mx-auto">
            An unexpected interruption occurred during the processing of your judicial workspace. Your documents, private case records, and active filings remain safe and secure.
          </p>
          <p className="text-xs text-courtroom/80 font-serif italic max-w-sm mx-auto">
            &ldquo;प्रणाली द्वारा गोपनीयता एवं सुरक्षा अक्षुण्ण रखी गई है — समस्त वाद पत्रावली पूर्णतः सुरक्षित है।&rdquo;
          </p>
        </div>

        {/* Recovery Actions */}
        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <button
            onClick={handleReload}
            type="button"
            className="px-5 py-2.5 rounded-lg bg-courtroom text-paper font-semibold text-xs shadow-sm hover:bg-courtroom-deep active:scale-[0.99] transition-all flex items-center gap-2 cursor-pointer"
          >
            <RotateCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>पुनः लोड करें / Reload Chamber</span>
          </button>
          <button
            onClick={handleReturnHome}
            type="button"
            className="px-5 py-2.5 rounded-lg bg-paper text-ink border border-line hover:bg-ivory hover:border-courtroom/30 text-xs font-semibold transition-all flex items-center gap-2 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>मुख्य पृष्ठ / Return to Dashboard</span>
          </button>
        </div>

        {/* Privilege & Confidentiality Guarantee */}
        <div className="pt-4 border-t border-line-soft text-left bg-ivory/70 rounded-xl p-4 border border-line">
          <div className="flex items-center gap-2 text-[11.5px] text-courtroom font-semibold mb-1">
            <ShieldCheck className="w-4 h-4 text-success shrink-0" aria-hidden="true" />
            Chamber Privilege &amp; Confidentiality Protected
          </div>
          <p className="text-[11.5px] text-muted leading-relaxed">
            All judicial records, client-counsel communications, and active case files remain private, encrypted, and strictly protected under legal privilege.
          </p>
        </div>
      </div>
    </div>
  );
};

export default ErrorPage;
