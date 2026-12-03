/**
 * Hybrid Resilient Adapter
 * Dynamically switches between the FastAPI Backend (Connected Mode)
 * and the Puter.js Client Engine (Standalone Preview Mode).
 */

import { callPuterAI, isPuterAvailable } from "./puter/puterClient";
import { apiUrl } from "@/utils/apiUrl";

export type ExecutionMode = "connected" | "standalone-puter";

let detectedMode: ExecutionMode = "standalone-puter";
let probePromise: Promise<ExecutionMode> | null = null;

export async function detectExecutionMode(): Promise<ExecutionMode> {
  if (probePromise) return probePromise;

  probePromise = (async () => {
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 1500);
      const res = await fetch(apiUrl("/api/v1/health"), { signal: controller.signal });
      clearTimeout(timer);
      if (res.ok) {
        detectedMode = "connected";
        return "connected";
      }
    } catch {
      // Backend not running or timeout; fall back to standalone Puter mode
    }

    detectedMode = "standalone-puter";
    return "standalone-puter";
  })();

  return probePromise;
}

export function getExecutionMode(): ExecutionMode {
  return detectedMode;
}

export function isStandalonePreview(): boolean {
  return detectedMode === "standalone-puter";
}

/**
 * Ask Legal Assistant with bilingual Indian legal context.
 */
export async function askLegalAssistant(
  prompt: string,
  options: {
    context?: string;
    language?: "en" | "hi";
    caseTitle?: string;
  } = {}
): Promise<string> {
  const lang = options.language === "hi" ? "Hindi (Devanagari)" : "English";
  const systemPrompt = `You are Nyaya AI, an advanced, highly authoritative Indian Legal Intelligence Agent designed specifically for advocates, litigators, judges, and corporate legal counsel.

CRITICAL INSTRUCTIONS FOR AUTHENTICITY AND ACCURACY:
1. Ground all analysis strictly in authentic statutory law:
   - Constitution of India
   - Enacted Criminal Laws (Bharatiya Nyaya Sanhita - BNS 2023, Bharatiya Nagarik Suraksha Sanhita - BNSS 2023, Bharatiya Sakshya Adhiniyam - BSA 2023)
   - Indian Penal Code (IPC), Code of Criminal Procedure (CrPC), Indian Evidence Act, 1872
   - Indian Contract Act, 1872; Arbitration & Conciliation Act, 1996; Specific Relief Act, 1963; Limitation Act, 1963; Negotiable Instruments Act, 1881; Commercial Courts Act, 2015
2. Always cite landmark, genuine Supreme Court of India and High Court precedents with accurate case names, years, and ratio decidendi.
   - For arrest/bail: Arnesh Kumar (2014) 8 SCC 273, Satender Kumar Antil (2022) 10 SCC 51, Lalita Kumari (2014) 2 SCC 1, DK Basu (1997) 1 SCC 416.
   - For post-employment non-compete: Percept D'Mark v. Zaheer Khan (2006) 4 SCC 227, Niranjan Shankar Golikari (1967) 2 SCR 378.
   - For arbitration: Perkins Eastman (2020) 20 SCC 760, Vidya Drolia (2021) 2 SCC 1.
   - For electronic records: Arjun Panditrao Khotkar (2020) 7 SCC 1.
3. NEVER fabricate citations or invent fake case titles. If citing an analogous principle where the volume number is not memorized, clearly note '(Subject to official reporter verification in SCC/AIR)'.
4. Provide confidence scores for statutory applicability (e.g. [Confidence: 95% - Direct Precedent]).
5. Offer practical, strategic legal drafting suggestions where relevant (e.g. prayer amendments, protective covenants).
6. Always end your response with a dedicated section:
---
**Suggested Next Steps:**
- [Actionable follow-up question or drafting task 1]
- [Actionable follow-up question or drafting task 2]
- [Actionable follow-up question or drafting task 3]

Respond in ${lang}.
${options.context ? `\nCase Context:\n${options.context}` : ""}`;

  if (isPuterAvailable()) {
    return await callPuterAI(prompt, { systemPrompt });
  }

  throw new Error(
    "Live AI backend and in-browser AI provider are unavailable. Please connect to the backend service for real-time legal intelligence."
  );
}

/**
 * Interactive Courtroom Turn simulation in hybrid mode.
 */
export interface CourtroomTurnInput {
  difficulty: "district" | "high_court" | "supreme_court";
  userPosition: "petitioner" | "respondent";
  argument: string;
  caseTitle: string;
  facts?: string;
  language?: "en" | "hi";
}

export interface CourtroomTurnResult {
  opposingCounselResponse: string;
  judgeQuestionOrRuling: string;
  judgeInterventionType: "question" | "admonition" | "ruling" | "observation";
  scoreImprovementTip: string;
}

export async function simulateHybridCourtroomTurn(
  input: CourtroomTurnInput
): Promise<CourtroomTurnResult> {
  const diffLabel =
    input.difficulty === "supreme_court"
      ? "Supreme Court Constitutional Bench (Extremely rigorous, focusing on fundamental rights, constitutional validity, and doctrine of proportionality)"
      : input.difficulty === "high_court"
      ? "High Court Appellate Division (Strict procedural compliance, statutory interpretation, admissibility of evidence)"
      : "District & Sessions Court (Focus on FIR facts, bail conditions, prima facie ingredients, witness credibility)";

  const lang = input.language === "hi" ? "Hindi (Devanagari)" : "English";

  const prompt = `Case: ${input.caseTitle}
Facts: ${input.facts || "Standard judicial proceeding"}
Court Level: ${diffLabel}
Advocate Role: ${input.userPosition === "petitioner" ? "Petitioner Counsel" : "Respondent Counsel"}
Advocate's Argument:
"${input.argument}"

Generate a structured courtroom reaction JSON with exact keys:
1. "opposingCounselResponse": Counter-argument or legal objection raised by opposing counsel.
2. "judgeQuestionOrRuling": Incisive question, remark, or ruling from the presiding Judge.
3. "judgeInterventionType": One of "question", "ruling", "observation", "admonition".
4. "scoreImprovementTip": Practical advice to improve the advocate's legal argument (citing specific BNS/IPC/BNSS sections or procedural grounds).

Format strictly as JSON. Respond in ${lang}.`;

  const systemPrompt = `You are presiding as a real Indian Court simulation engine. Respond strictly with valid JSON.`;

  const raw = await callPuterAI(prompt, { systemPrompt });
  const cleanJson = raw.replace(/```json/gi, "").replace(/```/g, "").trim();
  const parsed = JSON.parse(cleanJson);
  return {
    opposingCounselResponse: parsed.opposingCounselResponse || "Opposing counsel reserves objection.",
    judgeQuestionOrRuling: parsed.judgeQuestionOrRuling || "The Bench notes your submission. Proceed to your next point.",
    judgeInterventionType: parsed.judgeInterventionType || "question",
    scoreImprovementTip: parsed.scoreImprovementTip || "Anchor your submission on specific statutory provisions.",
  };
}
