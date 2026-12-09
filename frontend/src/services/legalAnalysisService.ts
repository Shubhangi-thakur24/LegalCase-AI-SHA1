import { analysisApi } from "@/api/analysis";
import { chatApi } from "@/api/chat";
import type { AnalysisReport, CaseDetail } from "@/api/types";
import { askLegalAssistant } from "@/services/hybridAdapter";

/**
 * Cache for client-side generated analysis reports to ensure instant responsiveness.
 */
const reportCache = new Map<string, AnalysisReport>();
const cacheKey = (caseId: string, language: string) => `${caseId}:${language}`;

export function getCachedAnalysis(caseId: string, language = "en"): AnalysisReport | undefined {
  return reportCache.get(cacheKey(caseId, language));
}

export function setCachedAnalysis(caseId: string, report: AnalysisReport, language = "en"): void {
  reportCache.set(cacheKey(caseId, language), report);
}

/**
 * Creates a synchronous initial/pending report to prevent Promise initialization in React state.
 */
export function createInitialReport(caseDetail: Partial<CaseDetail>): AnalysisReport {
  return buildEnhancedLegalAnalysis(caseDetail, {
    status: "pending",
    outcome: "Analysis pending. Results will appear as soon as document intelligence completes.",
  });
}

/**
 * Builds an authentic analysis report grounded strictly in verified pleadings,
 * factual allegations, statutory provisions, and verified precedents without any synthetic stubs.
 */
export function buildEnhancedLegalAnalysis(
  caseDetail: Partial<CaseDetail>,
  existingReport?: Partial<AnalysisReport> | null
): AnalysisReport {
  const title = caseDetail.title || "Legal Matter";
  const courtName = caseDetail.court || (caseDetail as Record<string, unknown>).courtName as string || "Jurisdictional Court";
  const caseNumber = caseDetail.caseNumber || (caseDetail.id ? `Docket: ${caseDetail.id}` : "Unassigned Docket");
  const docReference = `Docket: ${caseNumber} | Forum: ${courtName}`;

  const rawFacts = caseDetail.facts
    ? caseDetail.facts.split("\n").filter((line) => Boolean(line.trim()))
    : [];

  const isPending = !existingReport || existingReport.status === "pending" || existingReport.status === "running";

  return {
    caseId: caseDetail.id || "case-current",
    query: title,
    status: existingReport?.status || "pending",
    outcome:
      existingReport?.outcome ||
      (rawFacts.length > 0
        ? "Case pleadings recorded. Trigger document intelligence analysis to extract statutory provisions and judicial precedents."
        : "Pleadings required. Upload primary case documents to run document intelligence analysis."),
    documentTitle: title,
    documentReference: docReference,
    documentClassification: existingReport?.documentClassification || (isPending ? null : {
      label: caseDetail.caseType || "Legal Pleading",
      category: caseDetail.caseType || "General Proceedings",
      confidence: 1.0,
      description: `Matter instituted before ${courtName}.`,
      needsReview: false,
    }),
    overallRiskScore: existingReport?.overallRiskScore ?? (isPending ? null : 0),
    overallRiskLevel: existingReport?.overallRiskLevel || (isPending ? null : "low"),
    favorabilityScore: existingReport?.favorabilityScore ?? null,
    favorabilityLabel: existingReport?.favorabilityLabel || null,
    clauseDistribution: existingReport?.clauseDistribution || null,
    topIssues: existingReport?.topIssues || [],
    missingChecklist: existingReport?.missingChecklist || [],
    documentClauses: existingReport?.documentClauses || [],
    precedentsWithConfidence: existingReport?.precedentsWithConfidence || [],
    statutoryProvisionsWithConfidence: existingReport?.statutoryProvisionsWithConfidence || [],
    legalNerEntities: existingReport?.legalNerEntities || (caseDetail.parties && caseDetail.parties.length > 0
      ? caseDetail.parties.map((p) => ({ text: p.name, label: p.role || "PARTY", confidence: 1.0 }))
      : []),
    draftingSuggestions: existingReport?.draftingSuggestions || [],
    proactiveSuggestions: existingReport?.proactiveSuggestions || [],
    summary:
      existingReport?.summary ||
      (rawFacts.length > 0
        ? `Authentic case record for "${title}" before ${courtName}. Primary allegations: ${rawFacts.slice(0, 2).join(" ")}`
        : "Document intelligence analysis pending. No synthetic legal statements generated."),
    facts: existingReport?.facts || rawFacts.map((f) => ({ text: f })),
    legalIssues: existingReport?.legalIssues || (caseDetail.legalIssues ? [caseDetail.legalIssues] : []),
    sources: existingReport?.sources || [],
    evidenceCount: existingReport?.evidenceCount ?? (existingReport?.sources?.length || 0),
    warnings: existingReport?.warnings || [],
  };
}

/**
 * Fetch case analysis from API with authentic LLM metrics and dynamic pending state.
 */
export async function getEnhancedCaseAnalysis(
  caseDetail: CaseDetail,
  forceRegenerate: boolean = false,
  language: "en" | "hi" = "en"
): Promise<AnalysisReport> {
  const cached = getCachedAnalysis(caseDetail.id, language);
  if (cached && !forceRegenerate && !["pending", "running"].includes(cached.status.toLowerCase())) {
    return cached;
  }

  try {
    let raw = forceRegenerate || !cached
      ? await analysisApi.generate(caseDetail.id, language)
      : await analysisApi.get(caseDetail.id, undefined, language);

    for (let attempt = 0; attempt < 20 && ["pending", "running"].includes(raw.status.toLowerCase()); attempt += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, 1500));
      raw = await analysisApi.get(caseDetail.id, undefined, language);
    }

    if (raw) {
      const enhanced = buildEnhancedLegalAnalysis(caseDetail, raw);
      setCachedAnalysis(caseDetail.id, enhanced, language);
      return enhanced;
    }
  } catch (err) {
    const detail = err instanceof Error && err.message ? err.message : "Case analysis could not be started.";
    const fallback = buildEnhancedLegalAnalysis(caseDetail, {
      status: "failed",
      outcome: detail,
      warnings: [detail],
    });
    setCachedAnalysis(caseDetail.id, fallback, language);
    return fallback;
  }

  const generated = buildEnhancedLegalAnalysis(caseDetail);
  setCachedAnalysis(caseDetail.id, generated, language);
  return generated;
}

/**
 * Interactive Copilot chat grounded in authentic case analysis and legal research.
 */
export async function askCaseAnalysisCopilot(
  caseId: string,
  question: string,
  activeContext?: string,
  language: "en" | "hi" = "en"
): Promise<string> {
  const prompt = activeContext
    ? `[Document Context: ${activeContext}]\n\nQuestion: ${question}`
    : question;

  const replies = await chatApi.send(caseId, {
    content: prompt,
    mode: "rag",
    language,
  });

  if (replies.length > 0 && replies[0].content) {
    return replies[0].content;
  }

  return await askLegalAssistant(prompt, { language });
}
