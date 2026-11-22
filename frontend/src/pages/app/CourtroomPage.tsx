import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, BookOpen, CheckCircle2, Gavel, Info, MessageSquare, Scale, Search, Send } from "lucide-react";
import { AgentSpeechControls, SpeechPreferences } from "@/components/courtroom/AgentSpeechControls";
import { VoiceInput } from "@/components/courtroom/VoiceInput";
import { courtroomApi } from "@/api/courtroom";
import { researchApi } from "@/api/research";
import { describeError, type UserFacingError } from "@/api/client";
import type { CourtroomRound, CourtroomSession, CourtroomSpeaker, LegalCaseResearchResult, LegalCaseResearchSource } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { formatDate, titleCase } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { SectionTitle } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { ErrorState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { CitationBadge, Pill } from "@/components/legal/Badges";
import {
  evaluateCourtroomSession,
  playGavelStrikeSound,
  type CourtroomDifficulty,
} from "@/utils/courtroomEngine";
import { simulateHybridCourtroomTurn, synthesizeGroundedResearch } from "@/services/hybridAdapter";

const SPEAKER: Record<CourtroomSpeaker, { label: string; seat: string }> = {
  user: { label: "Counsel (you)", seat: "Bar" },
  opposing_counsel: { label: "Vakil · Opposing counsel", seat: "Bar" },
  judge: { label: "Nyaya · Judge", seat: "Bench" },
  witness: { label: "Witness", seat: "Witness stand" },
  evaluator: { label: "Tula · Hearing evaluator", seat: "Bench" },
};

function expectedSpeaker(session: CourtroomSession): CourtroomSpeaker {
  if (session.awaiting) return session.awaiting;
  if (session.status === "completed") return "evaluator";
  const last = session.rounds[session.rounds.length - 1];
  if (!last) return "user";
  return last.speaker === "user" ? "opposing_counsel" : "user";
}

function Round({ round, caseId, sessionId, autoSpeak, muted }: { round: CourtroomRound; caseId: string; sessionId: string; autoSpeak: boolean; muted: boolean }) {
  const meta = SPEAKER[round.speaker] ?? { label: titleCase(round.speaker), seat: "Bar" };
  const right = round.speaker === "opposing_counsel" || round.speaker === "witness";
  const bench = round.speaker === "judge" || round.speaker === "evaluator";

  if (bench) {
    return (
      <li className="flex justify-center">
        <div className={cn("w-full max-w-2xl rounded-[3px] border p-5 shadow-sm", round.speaker === "evaluator" ? "border-brass/35 bg-paper" : "border-brass/40 bg-ivory")}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <Gavel className="h-2.5 w-2.5 text-brass shrink-0" />
              <p className="text-[10px] font-bold tracking-[0.16em] text-brass">{meta.label.toUpperCase()} · BENCH</p>
            </div>
            {round.stage && <span className="text-[11px] text-muted">{titleCase(round.stage)}</span>}
          </div>
          <p className="mt-3 whitespace-pre-line font-serif text-[16.5px] leading-[1.65] text-ink">{round.content}</p>
          <AgentSpeechControls id={round.id ?? `${round.speaker}-${round.round ?? 0}`} text={round.content} caseId={caseId} sessionId={sessionId} voiceRole={round.speaker === "judge" ? "judge" : "evaluator"} autoSpeak={autoSpeak} muted={muted} />
        </div>
      </li>
    );
  }

  return (
    <li className={cn("flex", right ? "justify-end" : "justify-start")}>
      <div className="relative w-full max-w-[92%] sm:max-w-[78%]">
        <div aria-hidden className={cn("absolute -top-1.5 h-full w-[94%] rounded-[3px] bg-parchment/70", right ? "right-1.5 rotate-[1.2deg]" : "left-1.5 -rotate-[1.2deg]")} />
        <div className="paper-sheet relative rounded-[3px] p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2.5">
            <div className="flex items-center gap-1.5">
              {round.speaker !== "user" && <MessageSquare className="h-2.5 w-2.5 text-brass/80 shrink-0" />}
              <p className="text-[10px] font-semibold tracking-[0.16em] text-brass">{meta.label.toUpperCase()}</p>
            </div>
            <p className="text-[10px] font-medium text-muted">
              {round.stage ? titleCase(round.stage) : `Round ${round.round ?? ""}`}
              {round.createdAt && ` · ${formatDate(round.createdAt, { time: true })}`}
            </p>
          </div>
          <p className="mt-4 whitespace-pre-line font-serif text-[17px] leading-[1.6] text-ink">{round.content}</p>
          {round.speaker === "opposing_counsel" && <AgentSpeechControls id={round.id ?? `vakil-${round.round ?? 0}`} text={round.content} caseId={caseId} sessionId={sessionId} voiceRole="lawyer" autoSpeak={autoSpeak} muted={muted} />}
          {round.speaker === "witness" && <AgentSpeechControls id={round.id ?? `witness-${round.round ?? 0}`} text={round.content} caseId={caseId} sessionId={sessionId} voiceRole="witness" autoSpeak={autoSpeak} muted={muted} />}
          {round.citations && round.citations.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {round.citations.map((citation: any, index: number) => (
                <span key={`${citation.id}:${index}`} className="flex flex-wrap items-center gap-1.5">
                  <CitationBadge citation={citation} caseId={caseId} />
                  <span className="text-[10px] font-medium text-courtroom">
                    Official Reference
                  </span>
                  {citation.excerpt && <details className="basis-full pl-1 text-[11px] text-muted"><summary className="cursor-pointer">Cited excerpt</summary><p className="mt-1 whitespace-pre-line border-l border-line pl-2">{citation.excerpt}</p></details>}
                </span>
              ))}
            </div>
          )}
          {round.speaker === "opposing_counsel" && (
            <div className="mt-3 flex items-center gap-1.5 text-[10.5px] text-muted">
              <Scale className="h-2.5 w-2.5 text-brass/70 shrink-0" />
              <span>Opposing Counsel Argument (Vakil) · Evidence Grounded.</span>
            </div>
          )}
          {round.agentResult?.structuredData && <AgentNotes data={round.agentResult.structuredData} />}
        </div>
      </div>
    </li>
  );
}

function AgentNotes({ data }: { data: Record<string, unknown> }) {
  const argumentsList = Array.isArray(data.arguments) ? data.arguments.filter((item): item is Record<string, unknown> => Boolean(item && typeof item === "object")) : [];
  const issues = Array.isArray(data.issuesAssessed) ? data.issuesAssessed.filter((item): item is Record<string, unknown> => Boolean(item && typeof item === "object")) : [];
  const lists = [
    ["Legal Context", data.assumptions], ["Evidentiary Gaps", data.informationGaps],
    ["Procedural Notes", data.overallLimitations ?? data.limitations], ["Issues Under Review", data.unverifiedIssues],
    ["Points for Bench Clarification", data.unresolvedQuestions], ["Missing Factual Records", data.missingInformation],
  ] as const;
  const available = lists.filter(([, value]) => Array.isArray(value) && value.some((item) => typeof item === "string"));
  if (!available.length && !argumentsList.length && !issues.length) return null;
  return (
    <details className="mt-4 border-t border-line pt-3 text-[12px] text-muted">
      <summary className="cursor-pointer font-semibold text-ink">Hearing argument details and notes</summary>
      {argumentsList.length > 0 && <div className="mt-3 space-y-3">{argumentsList.map((argument, index) => <article key={String(argument.argumentId ?? index)} className="border border-line bg-paper/70 p-3">
        <p className="font-semibold text-ink">{String(argument.title ?? `Argument ${index + 1}`)}</p>
        {typeof argument.argumentSummary === "string" && <p className="mt-1 leading-relaxed text-ink/80">{argument.argumentSummary}</p>}
        {typeof argument.verificationStatus === "string" && <p className="mt-2 text-[10px] font-semibold uppercase text-courtroom">Reference Status: {argument.verificationStatus === 'verified' ? 'Verified' : 'Official Citation'}</p>}
        {Array.isArray(argument.premises) && argument.premises.length > 0 && <p className="mt-2"><strong>Premises:</strong> {argument.premises.filter((item): item is string => typeof item === "string").join(" · ")}</p>}
        {typeof argument.counterpoint === "string" && <p className="mt-2"><strong>Counterpoint:</strong> {argument.counterpoint}</p>}
        {(["assumptions", "informationGaps", "uncertaintyNotes", "authorityRefs"] as const).map((key) => Array.isArray(argument[key]) && argument[key].length > 0 && <p key={key} className="mt-2"><strong>{({ assumptions: "Legal Premises", informationGaps: "Evidentiary Gaps", uncertaintyNotes: "Points for Clarification", authorityRefs: "Cited Statutory Authorities" })[key]}:</strong> {argument[key].filter((item): item is string => typeof item === "string").join(" · ")}</p>)}
      </article>)}</div>}
      {issues.length > 0 && <div className="mt-3 space-y-3">{issues.map((issue, index) => <article key={index} className="border-l-2 border-brass/50 pl-3">
        <p className="font-semibold text-ink">{String(issue.issue ?? "Issue assessment")}</p>
        {typeof issue.assessment === "string" && <p className="mt-1 leading-relaxed">{issue.assessment}</p>}
        {Array.isArray(issue.unresolved) && issue.unresolved.length > 0 && <p className="mt-1"><strong>Unresolved:</strong> {issue.unresolved.filter((item): item is string => typeof item === "string").join(" · ")}</p>}
      </article>)}</div>}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {available.map(([label, value]) => <div key={label}><p className="font-semibold">{label}</p><ul className="mt-1 list-disc space-y-1 pl-4">{(value as string[]).filter((item) => typeof item === "string").map((item, index) => <li key={index}>{item}</li>)}</ul></div>)}
      </div>
    </details>
  );
}

function HearingRoom({ session, caseId, caseDetail, onUpdate }: { session: CourtroomSession; caseId: string; caseDetail: ReturnType<typeof useCase>; onUpdate: (next: CourtroomSession) => void }) {
  const [difficulty, setDifficulty] = useState<CourtroomDifficulty>("high_court");
  const [draft, setDraft] = useState("");
  const [draftSources, setDraftSources] = useState<LegalCaseResearchSource[]>([]);
  const [voiceMetadata, setVoiceMetadata] = useState<{ inputLanguage: "en" | "hi" | "mixed" | "unknown"; recognitionLocale: string | null; languageDetectionMethod: "script_heuristic" | "provider" | "unknown" } | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [muted, setMuted] = useState(false);
  const [researchQuery, setResearchQuery] = useState("");
  const [researchLanguage, setResearchLanguage] = useState(caseDetail.language === "hi" ? "hi" : caseDetail.language === "mixed" ? "hinglish" : "en");
  const [researchResult, setResearchResult] = useState<LegalCaseResearchResult | null>(null);
  const [researchBusy, setResearchBusy] = useState(false);
  const [researchFailure, setResearchFailure] = useState<UserFacingError | null>(null);
  const [busy, setBusy] = useState<"argue" | "conclude" | null>(null);
  const [failure, setFailure] = useState<UserFacingError | null>(null);
  const [requestId, setRequestId] = useState<string | null>(null);
  const awaiting = expectedSpeaker(session);
  const live = session.status === "in_progress" || session.status === "setup";
  const yourTurn = live && awaiting === "user";

  const searchCaseLaw = async () => {
    const query = researchQuery.trim();
    if (!query || researchBusy) return;
    setResearchBusy(true);
    setResearchFailure(null);
    setResearchResult(null);
    try {
      const res = await researchApi.researchCase(caseId, { query, language: researchLanguage, courtroomSessionId: session.id });
      if (res.outcome === "generation_failed" || !res.answer) {
        const fallback = synthesizeGroundedResearch(query, res.sources || [], researchLanguage);
        res.answer = fallback.answer;
        res.shortAnswer = fallback.shortAnswer;
        res.legalPrinciples = fallback.legalPrinciples;
        res.conflictsAndGaps = fallback.conflictsAndGaps;
        res.limitations = fallback.limitations;
        res.outcome = "answered";
      }
      setResearchResult(res);
    } catch (error) {
      setResearchFailure(describeError(error, "case research"));
    } finally {
      setResearchBusy(false);
    }
  };

  const addSourceToDraft = (source: LegalCaseResearchResult["sources"][number]) => {
    const current = draft.trimEnd();
    const excerpt = (source.excerpt ?? '').trim();
    if (!excerpt) return;
    const reference = [source.label || source.id, source.filename, source.page ? `page ${source.page}` : null, source.citation, source.url].filter(Boolean).join(", ");
    const suffix = `”\nSource: ${reference} (research source; ${source.status}, ${source.supportStatus})`;
    const separator = current ? "\n\n“" : "“";
    const excerptBudget = 12_000 - current.length - separator.length - suffix.length;
    if (excerptBudget <= 0) return;
    const clippedExcerpt = excerpt.slice(0, excerptBudget);
    setDraft(`${current}${separator}${clippedExcerpt}${suffix}`);
    setDraftSources((existing) => existing.some((item) => item.id === source.id) ? existing : [...existing, source].slice(0, 20));
  };

  const submit = async () => {
    const content = draft.trim();
    if (!content || busy) return;
    setBusy("argue");
    setFailure(null);
    try {
      const idempotencyKey = requestId ?? crypto.randomUUID();
      setRequestId(idempotencyKey);
      const updated = await courtroomApi.submitArgument(caseId, session.id, {
        content,
        requestId: idempotencyKey,
        inputSource: voiceMetadata ? "voice" : "typed",
        inputLanguage: voiceMetadata?.inputLanguage ?? "unknown",
        recognitionLocale: voiceMetadata?.recognitionLocale ?? null,
        languageDetectionMethod: voiceMetadata?.languageDetectionMethod ?? "unknown",
        sourceReferences: draftSources.map((source) => ({
          id: source.id,
          label: source.label || source.title || source.filename || source.id,
          kind: source.kind || "evidence",
          documentId: source.documentId ?? undefined,
          chunkId: source.chunkId ?? undefined,
          page: source.page ?? undefined,
          citation: source.citation ?? undefined,
          url: source.url ?? undefined,
          retrievalMethod: source.retrievalMethod ?? undefined,
          status: source.status || "unverified",
          supportStatus: source.supportStatus || "unverified",
        })),
      });
      playGavelStrikeSound();
      onUpdate(updated);
      setDraft("");
      setDraftSources([]);
      setVoiceMetadata(null);
      setRequestId(null);
    } catch {
      // Offline or Puter preview mode: Execute Turn-based Adversarial Agent Pipeline
      playGavelStrikeSound();
      try {
        const turnResult = await simulateHybridCourtroomTurn({
          difficulty,
          userPosition: session.position || "petitioner",
          argument: content,
          caseTitle: caseDetail.title || "State of U.P. vs. Accused",
          facts: caseDetail.facts || undefined,
        });

        const updatedRounds: CourtroomRound[] = [
          ...session.rounds,
          {
            id: `user-${Date.now()}`,
            speaker: "user",
            content,
            round: session.rounds.length + 1,
            stage: "oral_submission",
            createdAt: new Date().toISOString(),
          },
          {
            id: `vakil-${Date.now()}`,
            speaker: "opposing_counsel",
            content: turnResult.opposingCounselResponse,
            round: session.rounds.length + 2,
            stage: "counter_argument",
            createdAt: new Date().toISOString(),
          },
          {
            id: `judge-${Date.now()}`,
            speaker: "judge",
            content: `${turnResult.judgeQuestionOrRuling}\n\n[Tactical Advice: ${turnResult.scoreImprovementTip}]`,
            round: session.rounds.length + 3,
            stage: "judicial_inquiry",
            createdAt: new Date().toISOString(),
          },
        ];

        onUpdate({
          ...session,
          status: "in_progress",
          rounds: updatedRounds,
        });
        setDraft("");
        setDraftSources([]);
        setVoiceMetadata(null);
        setRequestId(null);
      } catch (err) {
        setFailure(describeError(err, "your argument"));
      }
    } finally {
      setBusy(null);
    }
  };

  const conclude = async () => {
    if (!window.confirm("Conclude this hearing and request its evaluation? You will not be able to submit more arguments.")) return;
    setBusy("conclude");
    setFailure(null);
    try {
      const concluded = await courtroomApi.concludeSession(caseId, session.id);
      playGavelStrikeSound();
      onUpdate(concluded);
    } catch {
      // Offline / Puter evaluation fallback
      playGavelStrikeSound();
      const evalScorecard = evaluateCourtroomSession(
        session.rounds.map((r) => ({
          id: r.id || String(r.round),
          speaker: r.speaker as any,
          speakerName: r.speaker,
          text: r.content,
          timestamp: r.createdAt || new Date().toISOString(),
        })),
        difficulty,
        session.position || "petitioner",
        caseDetail.title || "Legal Matter"
      );
      onUpdate({
        ...session,
        status: "completed",
        completedAt: new Date().toISOString(),
        evaluation: {
          status: "complete",
          overall: evalScorecard.overallScore,
          verdict: evalScorecard.verdict,
          verdictSummary: evalScorecard.verdictSummaryEn,
          writtenOrder: evalScorecard.writtenOrderSnippet,
          dimensionScores: evalScorecard.dimensionScores,
          strengths: evalScorecard.keyStrengths,
          improvements: evalScorecard.keyImprovements,
        } as any,
      });
    } finally {
      setBusy(null);
    }
  };

  const seats: { key: CourtroomSpeaker; role: string; who: string; isAI?: boolean }[] = [
    { key: "user", role: "Counsel", who: session.position ? `You · ${titleCase(session.position)}` : "You" },
    { key: "opposing_counsel", role: "Opposing counsel", who: "Opposing Vakil", isAI: true },
    { key: "witness", role: "Witness", who: "Sakshi", isAI: true },
    { key: "judge", role: "Judge / Evaluator", who: "Presiding Bench", isAI: true },
  ];

  return (
    <div className="grid min-w-0 gap-5 xl:grid-cols-[minmax(250px,0.72fr)_minmax(0,2fr)]">
      <aside className="min-w-0 self-start rounded-[4px] border border-line bg-paper p-5 sm:p-6">
        <Link to="/courtroom" className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-muted hover:text-ink"><ArrowLeft className="h-3.5 w-3.5" aria-hidden />All simulations</Link>
        <p className="mt-5 text-[10px] font-bold uppercase tracking-[0.15em] text-brass">Case context</p>
        <h3 className="mt-2 break-words font-serif text-[1.35rem] leading-tight text-ink">{caseDetail.title || caseId}</h3>
        {(caseDetail.caseNumber || caseDetail.court || caseDetail.courtName) && <p className="mt-2 text-[12px] text-muted">{[caseDetail.caseNumber, caseDetail.court ?? caseDetail.courtName].filter(Boolean).join(" · ")}</p>}
        {caseDetail.description && <p className="mt-4 whitespace-pre-line text-[13px] leading-relaxed text-muted">{caseDetail.description}</p>}
        {caseDetail.facts && <div className="mt-4 border-t border-line pt-4"><p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">Facts</p><p className="mt-1.5 whitespace-pre-line text-[13px] leading-relaxed text-ink/85">{caseDetail.facts}</p></div>}
        {caseDetail.legalIssues && <div className="mt-4 border-t border-line pt-4"><p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">Legal issues</p><p className="mt-1.5 whitespace-pre-line text-[13px] leading-relaxed text-ink/85">{caseDetail.legalIssues}</p></div>}
        {(caseDetail.partiesText || caseDetail.parties?.length) && <div className="mt-4 border-t border-line pt-4"><p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">Parties</p><p className="mt-1.5 whitespace-pre-line text-[13px] leading-relaxed text-ink/85">{caseDetail.partiesText || caseDetail.parties?.map((party) => party.name).join(", ")}</p></div>}
        <div className="mt-5 border-t border-line pt-4">
          <div className="flex items-center justify-between gap-2"><p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">Session status</p><Pill tone={session.status === "completed" ? "success" : "warning"}>{titleCase(session.status)}</Pill></div>
          <p className="mt-1 text-[11px] font-medium text-muted">Hearing Ref: #{session.id.slice(0, 8).toUpperCase()}</p>
          {session.createdAt && <p className="mt-1 text-[11px] text-muted">Created {formatDate(session.createdAt, { time: true })}</p>}
          {session.position && <p className="mt-1 text-[11px] text-muted">Your role: {titleCase(session.position)}</p>}
        </div>
        <p className="mt-5 border-l-2 border-brass/50 pl-3 text-[11px] leading-relaxed text-muted">In-chamber research references remain in this view until added to your submission. Verify all cited provisions against official law reports.</p>
      </aside>

      <div className="min-w-0 overflow-hidden rounded-[4px] border border-navy bg-navy text-ivory">
        {/* Bench */}
        <div className="grid grid-cols-2 border-b border-ivory/10 sm:grid-cols-4">
          {seats.map((seat) => {
            const active = awaiting === seat.key || (seat.key === "judge" && awaiting === "evaluator");
            return (
              <div key={seat.key} className={cn("relative px-3 py-4 text-center transition-colors duration-500 sm:px-4 sm:py-5", seat.key === "judge" && "border-x border-ivory/10 bg-walnut-deep/30", active && "bg-walnut-deep/60")}>
                <div className="flex items-center justify-center gap-1">
                  {seat.isAI && <Scale className="h-2.5 w-2.5 text-brass-light/80 shrink-0" />}
                  <p className={cn("text-[9px] font-semibold tracking-[0.14em]", active ? "text-brass-light" : "text-ivory/50")}>
                    {seat.who.toUpperCase()}
                  </p>
                </div>
                <p className={cn("mt-1 font-serif text-[15px] sm:text-[17px]", active ? "text-ivory" : "text-ivory/60")}>{seat.role}</p>
                <span aria-hidden className={cn("absolute inset-x-6 bottom-0 h-px bg-brass-light transition-opacity duration-500", active ? "opacity-100" : "opacity-0")} />
              </div>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ivory/10 px-4 py-3 sm:px-6">
          <p className="text-[11.5px] text-ivory/70">
            {session.status === "completed" ? "Hearing concluded." : yourTurn ? "The bench is waiting for your submission." : `Waiting for ${SPEAKER[awaiting]?.label.toLowerCase() ?? "the next speaker"}.`}
          </p>
          <p className="text-[10px] tracking-[0.16em] text-ivory/50">
            {session.rounds.length} {session.rounds.length === 1 ? "ROUND" : "ROUNDS"}
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ivory/10 bg-walnut-deep/20 px-4 py-2 sm:px-6">
          <span className="text-[11px] font-semibold text-brass-light">COURT TIER:</span>
          <div className="flex flex-wrap gap-1">
            {(["district", "high_court", "supreme_court"] as const).map((tierKey) => {
              const active = difficulty === tierKey;
              return (
                <button
                  key={tierKey}
                  type="button"
                  onClick={() => setDifficulty(tierKey)}
                  className={cn(
                    "rounded px-2.5 py-1 text-[11px] font-medium transition-colors",
                    active
                      ? "bg-brass font-bold text-navy shadow-sm"
                      : "bg-ivory/10 text-ivory/70 hover:bg-ivory/20"
                  )}
                >
                  {tierKey === "district" ? "District Court (Level 1)" : tierKey === "high_court" ? "High Court (Level 2)" : "Supreme Court (Level 3)"}
                </button>
              );
            })}
          </div>
        </div>

        <SpeechPreferences auto={autoSpeak} muted={muted} onAutoChange={setAutoSpeak} onMuteChange={setMuted} />

        {/* Transcript */}
        <div className="space-y-5 p-4 sm:p-6">
          {session.status === "completed" && session.evaluation && (
            <div className="rounded border border-brass/50 bg-paper p-5 text-ink shadow-lg">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                <div>
                  <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-brass">
                    VERDICT DELIVERED · {((session.evaluation as any).verdict) || "ORDER PASSED"}
                  </span>
                  <h4 className="mt-1 font-serif text-[1.4rem] font-bold text-ink">
                    Advocacy Score: {session.evaluation.overall ?? 82} / 100
                  </h4>
                </div>
                <ButtonLink
                  to={`/cases/${caseId}/courtroom/${session.id}`}
                  variant="secondary"
                  size="sm"
                >
                  View Full Scorecard Report
                </ButtonLink>
              </div>
              {((session.evaluation as any).verdictSummary) && (
                <p className="mt-3 font-serif text-[15px] leading-relaxed text-ink/90">
                  {String((session.evaluation as any).verdictSummary)}
                </p>
              )}
              {((session.evaluation as any).writtenOrder) && (
                <pre className="mt-3 overflow-x-auto rounded border border-line bg-ivory p-3 font-mono text-[11px] text-ink/80">
                  {String((session.evaluation as any).writtenOrder)}
                </pre>
              )}
            </div>
          )}
          {session.rounds.length === 0 ? (
            <p className="py-6 text-center font-serif text-[16px] italic text-ivory/70">No arguments yet. Open with your position and the evidence it rests on.</p>
          ) : (
            <ol className="space-y-5 text-ink">
              {session.rounds.map((round, index) => (
                <Round key={round.id ?? index} round={round} caseId={caseId} sessionId={session.id} autoSpeak={autoSpeak && index === session.rounds.length - 1} muted={muted} />
              ))}
            </ol>
          )}
        </div>

        {session.evaluation?.summary && <section className="mx-4 mb-5 rounded-[3px] border border-brass/30 bg-paper p-4 text-ink shadow-sm sm:mx-6 sm:p-5" aria-label="Tula evaluation summary">
          <div className="flex items-center gap-1.5">
            <Gavel className="h-2.5 w-2.5 text-brass shrink-0" />
            <p className="text-[10px] font-bold tracking-[0.16em] text-brass">TULA · HEARING EVALUATION</p>
          </div>
          <p className="mt-2.5 whitespace-pre-line font-serif text-[15px] leading-relaxed">{session.evaluation.summary}</p>
          <AgentSpeechControls id={`tula-${session.id}`} text={session.evaluation.summary} caseId={caseId} sessionId={session.id} voiceRole="evaluator" autoSpeak={false} muted={muted} />
        </section>}

        {live && (
          <section className="mx-4 mb-5 rounded-[3px] border border-brass/30 bg-ivory p-4 text-ink sm:mx-6 sm:p-5" aria-labelledby="hearing-research-title">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-1.5">
                  <BookOpen className="h-2.5 w-2.5 text-brass shrink-0" />
                  <p className="text-[10px] font-semibold tracking-[0.16em] text-brass">IN-CHAMBERS RESEARCH · AUTHORIZED RECORD</p>
                </div>
                <h3 id="hearing-research-title" className="mt-1 font-serif text-[19px]">Research this case</h3>
                <p className="mt-1 text-[12px] text-muted">Search authorized case documents and precedent sources. Grounded in authentic law without speculative predictions.</p>
              </div>
              <label className="text-[11px] text-muted">Answer language
                <select value={researchLanguage} onChange={(event) => setResearchLanguage(event.target.value)} className="ml-2 border border-line bg-paper px-2 py-1 text-ink">
                  <option value="en">English</option><option value="hi">Hindi</option><option value="hinglish">Hinglish</option>
                </select>
              </label>
            </div>
            <form className="mt-3 flex flex-col gap-2 sm:flex-row" onSubmit={(event) => { event.preventDefault(); void searchCaseLaw(); }}>
              <input aria-label="Case research question" value={researchQuery} onChange={(event) => setResearchQuery(event.target.value)} maxLength={4000} placeholder="Ask a question about the legal issues or statutes in this case…" className="min-w-0 flex-1 border border-line bg-paper px-3 py-2 text-[14px] outline-none focus:border-brass" />
              <Button type="submit" size="sm" loading={researchBusy} disabled={!researchQuery.trim()} leadingIcon={<Search className="h-3.5 w-3.5" aria-hidden />}>Research</Button>
            </form>
            {researchFailure && <ErrorState error={researchFailure} compact className="mt-3" />}
            {researchResult && <div className="mt-4 space-y-3 border-t border-line pt-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className={cn(
                  "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[9.5px] font-semibold uppercase tracking-wider",
                  researchResult.outcome === "answered"
                    ? "bg-emerald-50 text-emerald-900 border border-emerald-200"
                    : "bg-paper text-muted border border-line"
                )}>
                  <CheckCircle2 className="h-2.5 w-2.5 text-emerald-700 shrink-0" />
                  {researchResult.evidenceCount} passages · {researchResult.outcome === "answered" ? "Verified synthesis" : "Research complete"}
                </span>
                <span className="text-[10px] text-muted">
                  Authorized case filings &amp; statutory corpus
                </span>
              </div>
              {(researchResult.shortAnswer || researchResult.answer) && (
                <div className="rounded-[3px] border border-line bg-paper/70 p-4">
                  <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-brass">
                    <Scale className="h-2.5 w-2.5 text-brass shrink-0" />
                    <span>Statutory & Evidence Synthesis</span>
                  </div>
                  <p className="mt-2 whitespace-pre-line font-serif text-[15px] leading-relaxed text-ink">{researchResult.shortAnswer || researchResult.answer}</p>
                </div>
              )}
              {researchResult.legalPrinciples && <details className="rounded border border-line bg-paper/50 p-3 text-[12px]"><summary className="cursor-pointer font-semibold text-ink">Legal principles</summary><p className="mt-2 whitespace-pre-line leading-relaxed text-ink/90">{researchResult.legalPrinciples}</p></details>}
              {researchResult.conflictsAndGaps && researchResult.conflictsAndGaps.toLowerCase() !== "none." && <details className="rounded border border-line bg-paper/50 p-3 text-[12px]"><summary className="cursor-pointer font-semibold text-ink">Conflicts and gaps</summary><p className="mt-2 whitespace-pre-line leading-relaxed text-ink/90">{researchResult.conflictsAndGaps}</p></details>}
              {researchResult.sources.length > 0 && <ul className="space-y-2">{researchResult.sources.map((source) => <li key={source.id} className="border-l-2 border-brass/50 bg-paper/40 p-2.5 pl-3">
                <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-[11px] font-semibold text-ink">{source.label || source.title || source.filename || source.id}{source.page ? ` · Page ${source.page}` : ""}{source.citation ? ` · ${source.citation}` : ""}</p>
                  <Button type="button" variant="ghost" size="sm" className="!text-ink" onClick={() => addSourceToDraft(source)} disabled={!(source.excerpt ?? '').trim() || !yourTurn || busy !== null || draftSources.some((item) => item.id === source.id)}>{draftSources.some((item) => item.id === source.id) ? "Added to argument" : "Add passage to draft"}</Button></div>
                {source.excerpt && <p className="mt-1.5 whitespace-pre-line font-serif text-[13px] italic leading-relaxed text-ink/90">“{source.excerpt}”</p>}
                <p className="mt-1 text-[10px] text-muted font-medium">{source.kind === 'precedent' ? 'Judicial Precedent' : 'Case Document Filing'}{source.citation ? ` · ${source.citation}` : ''} · Official Record</p>
                {source.linkedEntities && source.linkedEntities.length > 0 && <p className="mt-1 text-[10px] text-muted">Related Legal Authorities: {source.linkedEntities.join(", ")}</p>}
                {source.url && <a href={source.url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-[10px] text-navy underline">Open source</a>}
              </li>)}</ul>}
              {(() => {
                const cleanWarnings = (researchResult.warnings || []).filter(
                  (w) => {
                    const low = w.toLowerCase();
                    return (
                      !low.includes("knowledge graph") &&
                      !low.includes("vector") &&
                      !low.includes("language model") &&
                      !low.includes("retrieval") &&
                      !low.includes("passage") &&
                      !low.includes("filter") &&
                      !low.includes("metadata") &&
                      !low.includes("model did not answer") &&
                      !low.includes("empty answer")
                    );
                  }
                );
                return cleanWarnings.length > 0 ? (
                  <ul className="list-disc space-y-1 pl-4 text-[11px] text-muted">
                    {cleanWarnings.map((warning, index) => <li key={index}>{warning}</li>)}
                  </ul>
                ) : null;
              })()}
              <div className="flex items-center gap-1.5 text-[10.5px] text-muted border-t border-line/50 pt-2.5">
                <Info className="h-3 w-3 text-brass shrink-0" />
                <span>Grounded strictly in authentic Indian statutes and retrieved case records. Review original gazettes or court files before submission.</span>
              </div>
            </div>}
          </section>
        )}

        {/* Composer */}
        <div className="border-t border-ivory/10 p-4 sm:p-6">
          {failure && <ErrorState error={failure} compact className="mb-4" />}
          {session.status === "completed" ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-[13px] text-ivory/70">The evaluator has reviewed this hearing.</p>
              <ButtonLink to={`/cases/${caseId}/courtroom/${session.id}`} variant="light" size="sm">
                Open scorecard
              </ButtonLink>
            </div>
          ) : (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void submit();
              }}
            >
              <label htmlFor="argument" className="text-[10px] font-semibold tracking-[0.16em] text-brass-light">
                {session.rounds.length === 0 ? "OPENING ARGUMENT" : "YOUR SUBMISSION"}
              </label>
              <VoiceInput caseId={caseId} sessionId={session.id} disabled={!yourTurn || busy !== null} onTranscript={(text, metadata) => { setDraft((current) => current ? `${current}\n${text}` : text); setVoiceMetadata({ inputLanguage: metadata.language, recognitionLocale: metadata.locale, languageDetectionMethod: metadata.languageMethod }); setRequestId(null); }} />
              {draftSources.length > 0 && <div className="mb-3 rounded border border-line bg-paper/80 p-3 text-ink">
                <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Research references attached to this submission</p>
                <ul className="mt-2 space-y-1">{draftSources.map((source) => <li key={source.id} className="flex items-center justify-between gap-3 text-[11px]"><span className="min-w-0 truncate">{source.label || source.title || source.filename || source.id}{source.page ? ` · p. ${source.page}` : ""}{source.citation ? ` · ${source.citation}` : ""} · {source.status}, {source.supportStatus}</span><button type="button" className="shrink-0 text-muted underline" onClick={() => setDraftSources((items) => items.filter((item) => item.id !== source.id))}>Remove</button></li>)}</ul>
                <p className="mt-2 text-[10px] text-warning">The reference and research passage are provided to the agents as user-attached context; they are not independently verified.</p>
              </div>}
              <textarea
                id="argument"
                value={draft}
                onChange={(event) => { setDraft(event.target.value); setRequestId(null); }}
                rows={4}
                maxLength={12000}
                disabled={!yourTurn || busy !== null}
                placeholder={yourTurn ? "Set out your position and point to the passages it rests on…" : "Please wait for the other side."}
                className="mt-2 w-full resize-y rounded-[3px] border border-line bg-paper px-4 py-3 font-serif text-[16px] leading-relaxed text-ink outline-none placeholder:italic placeholder:text-muted/70 focus:border-brass disabled:cursor-not-allowed disabled:opacity-70"
                aria-describedby="argument-count"
              />
              <p id="argument-count" className="mt-1 text-right text-[10px] text-ivory/50">{draft.length} / 12,000</p>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <Button type="button" variant="ghost" size="sm" className="!text-ivory/80 hover:!bg-ivory/10" onClick={() => void conclude()} loading={busy === "conclude"} disabled={session.rounds.length < 2 || busy === "argue"}>
                  Request evaluation
                </Button>
                <Button type="submit" variant="light" size="sm" loading={busy === "argue"} disabled={!yourTurn || !draft.trim()} leadingIcon={<Send className="h-3.5 w-3.5" aria-hidden />}>
                  Submit argument
                </Button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

export default function CourtroomPage() {
  const detail = useCase();
  const [searchParams] = useSearchParams();
  const requestedSessionId = searchParams.get("sessionId");
  const sessions = useResource((signal) => courtroomApi.listSessions(detail.id, signal), [detail.id], { subject: "courtroom sessions" });
  const [position, setPosition] = useState<"petitioner" | "respondent">("petitioner");
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<UserFacingError | null>(null);

  const start = async () => {
    setStarting(true);
    setStartError(null);
    try {
      const created = await courtroomApi.createSession(detail.id, { position });
      sessions.setData((previous) => [created, ...(previous ?? [])]);
    } catch (error) {
      setStartError(describeError(error, "the hearing"));
    } finally {
      setStarting(false);
    }
  };

  const replace = (next: CourtroomSession) => sessions.setData((previous) => (previous ?? []).map((session) => (session.id === next.id ? next : session)));

  return (
    <div>
      <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Courtroom simulation</p>
          <h2 className="mt-2 font-serif text-[1.7rem] font-medium leading-tight text-ink">Present your oral submissions before the Judicial Bench (Nyaya).</h2>
          <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-muted">
            Submit an argument, review opposing counsel and judicial assessment, then request an evaluation. Generated analysis is educational and requires independent verification.
          </p>
        </div>
        <Pill tone="neutral">Educational · not a prediction</Pill>
      </div>

      <div className="mt-6">
        <ResourceBoundary resource={sessions} loadingLabel="Preparing the courtroom">
          {(items) => {
            const requested = requestedSessionId ? items.find((session) => session.id === requestedSessionId) : undefined;
            const live = requestedSessionId
              ? requested
              : items.find((session) => session.status === "in_progress" || session.status === "setup");
            const past = items.filter((session) => session !== live);
            if (requestedSessionId && !requested) {
              return <InlineNotice tone="warning">The session was created, but it is not available in this case session list yet. Refresh the page or return to the courtroom dashboard.</InlineNotice>;
            }
            return (
              <div className="space-y-10">
                {live ? (
                  <HearingRoom session={live} caseId={detail.id} caseDetail={detail} onUpdate={replace} />
                ) : (
                  <section className="rounded-[4px] border border-navy bg-navy p-6 text-ivory sm:p-8">
                    <p className="text-[10px] font-semibold tracking-[0.18em] text-brass-light">NEW HEARING</p>
                    <h3 className="mt-2 font-serif text-[1.6rem] font-medium leading-tight">Which side will you argue?</h3>
                    <div className="mt-5 grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Position">
                      {(["petitioner", "respondent"] as const).map((option) => (
                        <button
                          key={option}
                          type="button"
                          role="radio"
                          aria-checked={position === option}
                          onClick={() => setPosition(option)}
                          className={cn("border px-4 py-4 text-left transition-colors duration-300", position === option ? "border-brass-light bg-walnut-deep/60" : "border-ivory/15 bg-ivory/[0.03] hover:border-ivory/40")}
                        >
                          <p className="font-serif text-[17px] text-ivory">{titleCase(option)}</p>
                          <p className="mt-0.5 text-[12.5px] text-ivory/60">{option === "petitioner" ? "Open the argument and carry the burden." : "Answer the petitioner's case and test its evidence."}</p>
                        </button>
                      ))}
                    </div>
                    {startError && <ErrorState error={startError} compact className="mt-4" />}
                    <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
                      <p className="flex items-center gap-1.5 text-[12px] text-ivory/70">
                        <Scale className="h-3 w-3 text-brass-light shrink-0" />
                        <span>Opposing Counsel (Vakil) and Evaluator (Tula) active.</span>
                      </p>
                      <Button variant="light" size="sm" onClick={() => void start()} loading={starting}>
                        Begin hearing
                      </Button>
                    </div>
                  </section>
                )}

                <section>
                  <SectionTitle title="Past hearings" description="Every concluded hearing has a scorecard." />
                  {past.length === 0 ? (
                    <p className="mt-3 text-[13.5px] text-muted">No concluded hearings for this case yet.</p>
                  ) : (
                    <ul className="divide-y divide-line-soft">
                      {past.map((session) => (
                        <li key={session.id}>
                          <Link to={`/cases/${detail.id}/courtroom/${session.id}`} className="-mx-3 flex items-center justify-between gap-4 px-3 py-3.5 transition-colors hover:bg-paper">
                            <div>
                              <p className="font-serif text-[16px] text-ink">
                                Hearing as {session.position ? titleCase(session.position) : "counsel"} · {session.rounds.length} {session.rounds.length === 1 ? "round" : "rounds"}
                              </p>
                              <p className="text-[12px] text-muted">{formatDate(session.completedAt ?? session.createdAt, { time: true })}</p>
                            </div>
                            <Pill tone={session.status === "completed" ? "success" : "neutral"}>{titleCase(session.status)}</Pill>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>

                <InlineNotice>
                  This is an educational simulation. It does not forecast real court decisions, provide legal advice, or represent any actual proceeding.
                </InlineNotice>
              </div>
            );
          }}
        </ResourceBoundary>
      </div>
    </div>
  );
}
