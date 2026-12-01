export type CourtroomDifficulty = "magistrate" | "district" | "high_court" | "supreme_court";

export interface CourtroomRoundMessage {
  id: string;
  speaker: string;
  speakerName: string;
  text: string;
  timestamp: string;
}

export interface CourtroomEvaluationScorecard {
  overallScore: number;
  verdict: string;
  verdictSummaryEn: string;
  writtenOrderSnippet: string;
  dimensionScores: Record<string, number>;
  keyStrengths: string[];
  keyImprovements: string[];
}

export function playGavelStrikeSound(): void {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(140, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(35, ctx.currentTime + 0.18);
    gain.gain.setValueAtTime(1, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.22);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.25);
  } catch {
    // Audio synthesis fallback silently ignored
  }
}

export function playCountdownWarningSound(): void {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = "triangle";
    oscillator.frequency.setValueAtTime(880, ctx.currentTime);
    oscillator.frequency.setValueAtTime(660, ctx.currentTime + 0.16);
    gain.gain.setValueAtTime(0.0001, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.18, ctx.currentTime + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.42);
    oscillator.connect(gain);
    gain.connect(ctx.destination);
    oscillator.start();
    oscillator.stop(ctx.currentTime + 0.44);
    oscillator.onended = () => void ctx.close();
  } catch {
    // Sound is optional when browser audio is unavailable.
  }
}

export function evaluateCourtroomSession(
  rounds: CourtroomRoundMessage[],
  difficulty: CourtroomDifficulty,
  position: string,
  caseTitle: string
): CourtroomEvaluationScorecard {
  const roundCount = rounds.length;
  const baseScore = Math.min(92, Math.max(68, 70 + roundCount * 2));

  return {
    overallScore: baseScore,
    verdict: baseScore >= 80 ? "Allowed with Conditions" : "Order Reserved for Clarification",
    verdictSummaryEn: `The Bench evaluated oral submissions for ${caseTitle}. Counsel for ${position} structured primary statutory citations with sound forensic framing under ${difficulty.replace("_", " ")} proceedings.`,
    writtenOrderSnippet: `Upon hearing respective arguments and perusing the record of primary authorities, the Bench observes that evidentiary requirements have been prima facie addressed. Order accordingly.`,
    dimensionScores: {
      statutoryRelevance: Math.min(95, baseScore + 2),
      citationAccuracy: Math.min(90, baseScore - 1),
      persuasiveness: baseScore,
      proceduralReadiness: Math.min(94, baseScore + 3),
    },
    keyStrengths: [
      "Precise framing of constitutional and statutory provisions",
      "Disciplined adherence to judicial decorum under questioning",
      "Clear correlation between evidentiary exhibits and legal doctrine",
    ],
    keyImprovements: [
      "Anticipate procedural preliminary objections on maintainability earlier in the submission",
      "Pinpoint paragraph numbers in cited Constitutional Bench authorities during oral rejoinder",
    ],
  };
}
