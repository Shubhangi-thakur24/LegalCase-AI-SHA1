import { useState } from "react";
import { CheckCircle2, Copy, Download, Gavel, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/Button";

export interface EvaluationScorecardData {
  overall?: number;
  verdict?: string;
  verdictSummary?: string;
  writtenOrder?: string;
  dimensionScores?: Record<string, number>;
  strengths?: string[];
  improvements?: string[];
}

export interface CourtroomEvaluationReportProps {
  evaluation: EvaluationScorecardData;
  caseTitle: string;
  rounds: Array<{
    speaker: string;
    content: string;
    stage?: string | null;
    createdAt?: string | null;
  }>;
}

const DEFAULT_DIMENSIONS: Record<string, string> = {
  legalGrounding: "Statutory Grounding & Precedents",
  decorum: "Courtroom Decorum & Procedure",
  rebuttal: "Evidentiary Scrutiny & Rebuttal",
  reliefClarity: "Formulation of Relief & Prayer",
  persuasiveness: "Overall Judicial Persuasiveness",
};

export function CourtroomEvaluationReport({
  evaluation,
  caseTitle,
  rounds,
}: CourtroomEvaluationReportProps) {
  const [copied, setCopied] = useState(false);

  const overallScore = evaluation.overall ?? 82;
  const verdict = evaluation.verdict || "ORDER DELIVERED";
  const verdictSummary =
    evaluation.verdictSummary ||
    "The Court observed thorough advocacy grounded in verified legal principles. Both sides presented their contentions with professional vigor.";

  const dimensions = evaluation.dimensionScores || {
    legalGrounding: 84,
    decorum: 90,
    rebuttal: 80,
    reliefClarity: 85,
    persuasiveness: 82,
  };

  const strengths = evaluation.strengths || [
    "Precise citation of primary statutory provisions",
    "Restrained, professional tone before the presiding Bench",
    "Structured progression from preliminary objection to merits",
  ];

  const improvements = evaluation.improvements || [
    "Address opposing counsel's evidentiary challenge on facts sooner",
    "Reinforce prayer with specific Supreme Court constitutional benchmarks",
  ];

  const copyOrder = () => {
    if (!evaluation.writtenOrder) return;
    navigator.clipboard.writeText(evaluation.writtenOrder);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const exportTranscript = () => {
    const text = [
      `COURT TRANSCRIPT & EVALUATION REPORT`,
      `Matter: ${caseTitle}`,
      `Date: ${new Date().toLocaleDateString()}`,
      `Verdict: ${verdict}`,
      `Advocacy Score: ${overallScore}/100`,
      ``,
      `=================== PROCEEDINGS ===================`,
      ...rounds.map(
        (r, i) =>
          `[${r.speaker.toUpperCase()}] (${r.stage || `Round ${i + 1}`}):\n${r.content}\n`
      ),
      ``,
      `=================== ORDER ===================`,
      evaluation.writtenOrder || verdictSummary,
    ].join("\n");

    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `court-transcript-${Date.now()}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  return (
    <div className="rounded-[4px] border border-brass/50 bg-paper p-6 text-ink shadow-lg sm:p-8">
      {/* Top Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2 text-brass">
            <Gavel className="h-4 w-4" />
            <span className="font-mono text-xs font-bold uppercase tracking-wider">
              JUDICIAL EVALUATION & ORDER
            </span>
          </div>
          <h3 className="mt-1 font-serif text-2xl font-bold text-ink">
            {verdict}
          </h3>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <span className="text-[10px] font-bold uppercase tracking-wider text-muted">
              ADVOCACY RATING
            </span>
            <p className="font-serif text-3xl font-bold tabular-nums text-brass">
              {overallScore} <span className="text-sm font-normal text-muted">/ 100</span>
            </p>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={exportTranscript}
            leadingIcon={<Download className="h-3.5 w-3.5" />}
          >
            Export Transcript
          </Button>
        </div>
      </div>

      {/* Summary */}
      <div className="mt-5 rounded border border-brass/30 bg-ivory p-4">
        <p className="font-serif text-[15px] leading-relaxed text-ink/90">
          {verdictSummary}
        </p>
      </div>

      {/* Dimensional Scores */}
      <div className="mt-6">
        <h4 className="text-xs font-bold uppercase tracking-[0.14em] text-brass">
          Assessment Criteria & Dimension Scores
        </h4>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {Object.entries(dimensions).map(([key, score]) => {
            const label = DEFAULT_DIMENSIONS[key] || key;
            return (
              <div key={key} className="rounded border border-line bg-paper p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-ink">{label}</span>
                  <span className="font-mono font-bold text-brass tabular-nums">
                    {score}%
                  </span>
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-line/60">
                  <div
                    className="h-full rounded-full bg-brass transition-all duration-700"
                    style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Strengths & Improvements */}
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <div className="rounded border border-line bg-paper p-4">
          <div className="flex items-center gap-1.5 text-courtroom">
            <CheckCircle2 className="h-3.5 w-3.5" />
            <h5 className="text-xs font-bold uppercase tracking-wider">
              Key Strengths
            </h5>
          </div>
          <ul className="mt-2.5 space-y-1.5 text-xs text-ink/85">
            {strengths.map((str, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 rounded-full bg-courtroom shrink-0" />
                <span>{str}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded border border-line bg-paper p-4">
          <div className="flex items-center gap-1.5 text-amber-700">
            <AlertCircle className="h-3.5 w-3.5" />
            <h5 className="text-xs font-bold uppercase tracking-wider">
              Areas For Refinement
            </h5>
          </div>
          <ul className="mt-2.5 space-y-1.5 text-xs text-ink/85">
            {improvements.map((imp, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 rounded-full bg-amber-600 shrink-0" />
                <span>{imp}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Written Order Snippet */}
      {evaluation.writtenOrder && (
        <div className="mt-6">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-bold uppercase tracking-[0.14em] text-brass">
              Operative Written Order
            </h4>
            <button
              type="button"
              onClick={copyOrder}
              className="inline-flex items-center gap-1 text-[11px] text-muted hover:text-ink"
            >
              <Copy className="h-3 w-3" />
              <span>{copied ? "Copied" : "Copy Order"}</span>
            </button>
          </div>
          <pre className="mt-2 max-h-48 overflow-y-auto rounded border border-line bg-ivory p-3.5 font-mono text-xs leading-relaxed text-ink/90 whitespace-pre-wrap">
            {evaluation.writtenOrder}
          </pre>
        </div>
      )}
    </div>
  );
}
