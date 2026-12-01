import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, BookOpen, Gavel, MessageSquare, Scale, Search, Send, ShieldCheck, X } from "lucide-react";
import { AgentSpeechControls, SpeechPreferences } from "@/components/courtroom/AgentSpeechControls";
import { CourtroomChamber3D } from "@/components/courtroom/CourtroomChamber3D";
import { VoiceInput } from "@/components/courtroom/VoiceInput";
import { CourtroomOathModal } from "@/components/courtroom/CourtroomOathModal";
import { CourtroomMediaBar } from "@/components/courtroom/CourtroomMediaBar";
import { CourtroomEvaluationReport } from "@/components/courtroom/CourtroomEvaluationReport";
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
import { ResearchResultView, formatResearchError } from "@/components/research/ResearchResultView";
import {
  evaluateCourtroomSession,
  playCountdownWarningSound,
  playGavelStrikeSound,
  type CourtroomDifficulty,
} from "@/utils/courtroomEngine";
import { motion, useReducedMotion } from "framer-motion";
import { EASE } from "@/components/ui/Motion";

const ROUND_SECONDS = 180;
const LIVE_AGENT_IDS = ["judge", "opposing_counsel", "witness", "legal_research"] as const;

const ROUND_FOCUS = [
  {
    title: "Opening Submissions",
    brief: "Establish maintainability, jurisdiction, and your core framing in three structured parts.",
  },
  {
    title: "Evidentiary Scrutiny",
    brief: "Anchor every factual claim in case exhibits and cite BNS, BNSS & BSA provisions accurately.",
  },
  {
    title: "Closing Prayers",
    brief: "Answer the Bench's hardest point directly and state the narrowest relief that preserves your position.",
  },
] as const;

const SADAR_STAGES = [
  { n: 1, label: "Matter" },
  { n: 2, label: "Analysis" },
  { n: 3, label: "Side & Oath" },
  { n: 4, label: "In Chambers" },
  { n: 5, label: "Evaluation" },
] as const;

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
  const reduce = useReducedMotion();
  const meta = SPEAKER[round.speaker] ?? { label: titleCase(round.speaker), seat: "Bar" };
  const right = round.speaker === "opposing_counsel" || round.speaker === "witness";
  const bench = round.speaker === "judge" || round.speaker === "evaluator";

  if (bench) {
    return (
      <motion.li
        initial={reduce ? false : { opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: reduce ? 0 : 0.3, ease: EASE }}
        className="flex justify-center"
      >
        <div className={cn("w-full max-w-2xl rounded-[3px] border p-5 shadow-sm", round.speaker === "evaluator" ? "border-brass/35 bg-paper" : "border-brass/40 bg-ivory")}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <Gavel className="h-3 w-3 text-brass shrink-0" aria-hidden />
              <p className="text-xs font-medium text-brass">{meta.label} · Bench</p>
            </div>
            {round.stage && <span className="text-[11px] text-muted">{titleCase(round.stage)}</span>}
          </div>
          <p className="mt-3 whitespace-pre-line font-serif text-[16.5px] leading-[1.65] text-ink">{round.content}</p>
          <AgentSpeechControls id={round.id ?? `${round.speaker}-${round.round ?? 0}`} text={round.content} caseId={caseId} sessionId={sessionId} voiceRole={round.speaker === "judge" ? "judge" : "evaluator"} autoSpeak={autoSpeak} muted={muted} />
        </div>
      </motion.li>
    );
  }

  return (
    <motion.li
      initial={reduce ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduce ? 0 : 0.3, ease: EASE }}
      className={cn("flex", right ? "justify-end" : "justify-start")}
    >
      <div className="relative w-full max-w-[92%] sm:max-w-[78%]">
        <div aria-hidden className={cn("absolute -top-1.5 h-full w-[94%] rounded-[3px] bg-parchment/70", right ? "right-1.5 rotate-[1.2deg]" : "left-1.5 -rotate-[1.2deg]")} />
        <div className="paper-sheet relative rounded-[3px] p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2.5">
            <div className="flex items-center gap-1.5">
              {round.speaker !== "user" && <MessageSquare className="h-3 w-3 text-brass/80 shrink-0" aria-hidden />}
              <p className="text-xs font-medium text-brass">{meta.label}</p>
            </div>
            <p className="text-xs font-medium tabular-nums text-muted">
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
    </motion.li>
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
  const [showOathModal, setShowOathModal] = useState(false);
  const [oath, setOath] = useState<{ accepted: boolean; name: string }>({ accepted: false, name: "Counsel" });
  const [remainingSeconds, setRemainingSeconds] = useState(ROUND_SECONDS);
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
  const [researchOpen, setResearchOpen] = useState(false);
  const [transcriptSearch, setTranscriptSearch] = useState("");
  const [speakerFilter, setSpeakerFilter] = useState<string>("all");
  const [autoFollow, setAutoFollow] = useState(true);
  const transcriptBoxRef = useRef<HTMLDivElement | null>(null);
  const [busy, setBusy] = useState<"argue" | "conclude" | null>(null);
  const [failure, setFailure] = useState<UserFacingError | null>(null);
  const [requestId, setRequestId] = useState<string | null>(null);
  const [agentActivities, setAgentActivities] = useState<Record<string, "working" | "complete">>({});
  const liveTextSender = useRef<((text: string) => boolean) | null>(null);
  const awaiting = expectedSpeaker(session);
  const live = session.status === "in_progress" || session.status === "setup";
  const yourTurn = live && awaiting === "user";
  const roundNumber = Math.max(1, Math.min(3, Math.ceil(Math.max(1, session.rounds.length) / 2)));
  const roundFocus = ROUND_FOCUS[roundNumber - 1] ?? ROUND_FOCUS[0];

  useEffect(() => {
    if (!autoFollow || !transcriptBoxRef.current) return;
    transcriptBoxRef.current.scrollTop = transcriptBoxRef.current.scrollHeight;
  }, [session.rounds.length, autoFollow]);

  const exportTranscript = () => {
    const lines = session.rounds.map((r, i) =>
      `[${i + 1}] ${SPEAKER[r.speaker]?.label ?? r.speaker} (${r.stage || "Hearing"}):\n${r.content}\n`
    );
    const blob = new Blob([`${caseDetail.title || "Courtroom Simulation"} — Educational Hearing Transcript\n\n${lines.join("\n")}`], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `courtroom-transcript-${session.id.slice(0, 8)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  useEffect(() => {
    setRemainingSeconds(ROUND_SECONDS);
  }, [roundNumber, session.id]);

  useEffect(() => {
    if (!live || busy) return;
    const timer = window.setInterval(() => {
      setRemainingSeconds((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [live, busy]);

  useEffect(() => {
    if (live && remainingSeconds === 10) playCountdownWarningSound();
  }, [live, remainingSeconds]);

  useEffect(() => {
    if (!LIVE_AGENT_IDS.every((id) => agentActivities[id] === "complete")) return;
    setBusy(null);
    setDraft("");
    setDraftSources([]);
    setVoiceMetadata(null);
    setRequestId(null);
  }, [agentActivities]);

  const searchCaseLaw = async () => {
    const query = researchQuery.trim();
    if (!query || researchBusy) return;
    setResearchBusy(true);
    setResearchFailure(null);
    setResearchResult(null);
    try {
      try {
        const live = await researchApi.webResearchCase(caseId, { query, language: researchLanguage === "hi" ? "hi" : "en" });
        setResearchResult({
          caseId: live.caseId,
          courtroomSessionId: session.id,
          requestId: live.requestId,
          query: live.query,
          language: live.language,
          status: live.status,
          outcome: live.outcome,
          userMessage: live.userMessage,
          answer: live.answer,
          shortAnswer: live.shortAnswer,
          legalPrinciples: live.legalPrinciples,
          supportingSources: live.supportingSources,
          conflictsAndGaps: live.conflictsAndGaps,
          limitations: live.limitations,
          sources: live.sources.map((source) => ({
            id: source.id,
            label: source.label,
            title: source.title,
            kind: source.kind,
            excerpt: source.excerpt,
            url: source.url,
            status: source.status,
            supportStatus: source.supportStatus,
          })),
          evidenceCount: live.evidenceCount,
          warnings: live.warnings,
        });
      } catch (error) {
        // PRIVATE cases must remain workspace-only. Keep their existing case-file research path.
        if ((error as { status?: number })?.status !== 403) throw error;
        const internal = await researchApi.researchCase(caseId, { query, language: researchLanguage, courtroomSessionId: session.id });
        setResearchResult(internal);
      }
    } catch (error) {
      const formatted = formatResearchError(error);
      const base = describeError(error, "case research");
      setResearchFailure({ ...base, title: formatted.title, detail: formatted.detail });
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
    if (!draftSources.length && !voiceMetadata && liveTextSender.current?.(content)) {
      setDraft("");
      setRequestId(null);
      return;
    }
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
    } catch (err) {
      setFailure(describeError(err, "your argument"));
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
          <Link to={`/cases/${caseId}/documents`} className="mt-3 inline-flex text-[11px] font-semibold text-walnut underline decoration-brass/60 underline-offset-2 hover:text-ink">Upload or review case documents</Link>
        </div>
        <p className="mt-5 border-l-2 border-brass/50 pl-3 text-[11px] leading-relaxed text-muted">In-chamber research references remain in this view until added to your submission. Verify all cited provisions against official law reports.</p>
      </aside>

      <div className="min-w-0 overflow-hidden rounded-[4px] border border-navy bg-navy text-ivory">
        {/* Bench Header */}
        <div className="flex flex-wrap items-center justify-between px-3.5 py-2 border-b border-ivory/15 bg-navy/80 text-xs">
          <span className="text-[10px] font-semibold tracking-wider text-ivory/70 uppercase">
            Oral Hearing Simulation · Indian Courtroom
          </span>
        </div>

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
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setShowOathModal(true)}
              className={cn(
                "inline-flex items-center gap-1 rounded border px-2.5 py-1 text-[11px] font-semibold transition",
                oath.accepted
                  ? "border-success/50 bg-success/15 text-ivory hover:bg-success/25"
                  : "border-brass/50 bg-brass/15 text-brass-light hover:bg-brass/25"
              )}
            >
              <ShieldCheck className="h-3 w-3 text-brass" />
              <span>{oath.accepted ? `Affirmed · ${oath.name}` : "Take Solemn Oath"}</span>
            </button>
            <p className="text-[10px] tracking-[0.16em] text-ivory/50">
              {session.rounds.length} {session.rounds.length === 1 ? "ROUND" : "ROUNDS"}
            </p>
          </div>
        </div>

        <CourtroomOathModal
          isOpen={showOathModal}
          side={session.position === "respondent" ? "respondent" : "petitioner"}
          caseTitle={caseDetail.title || "Legal Matter"}
          onConfirm={(counselName) => {
            setOath({ accepted: true, name: counselName || "Counsel" });
            setShowOathModal(false);
          }}
          onCancel={() => setShowOathModal(false)}
        />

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

        <CourtroomChamber3D
          caseId={caseId}
          sessionId={session.id}
          side={session.position === "respondent" ? "respondent" : "petitioner"}
          activeSpeaker={busy ? "judge" : session.rounds[session.rounds.length - 1]?.speaker}
          liveEnabled={live}
          muted={muted}
          roundNumber={roundNumber}
          maxRounds={3}
          roundTitle={roundFocus.title}
          remainingSeconds={remainingSeconds}
          totalRoundSeconds={ROUND_SECONDS}
          speakingOverlay={
            busy
              ? { label: "The Bench", text: "Justice Nyaya is considering your submission…" }
              : session.rounds.length > 0 && session.rounds[session.rounds.length - 1]?.speaker !== "user"
              ? {
                  label: SPEAKER[session.rounds[session.rounds.length - 1].speaker]?.label ?? "Chamber",
                  text: session.rounds[session.rounds.length - 1].content,
                }
              : null
          }
          onLiveTurnCompleted={() => {
            setBusy(null);
            void courtroomApi.getSession(caseId, session.id).then(onUpdate).catch(() => {});
          }}
          onSendLiveTextReady={(sendFn) => { liveTextSender.current = sendFn; }}
          onLiveInputStarted={() => setBusy("argue")}
          onAgentActivity={(agentId, state) => setAgentActivities((current) => ({ ...current, [agentId]: state }))}
        />

        <div className="grid grid-cols-2 gap-px border-b border-ivory/10 bg-ivory/10 sm:grid-cols-4" aria-live="polite" aria-label="Live courtroom agent activity">
          {[['judge', 'Nyaya · Judge'], ['opposing_counsel', 'Vakil · Counsel'], ['witness', 'Sakshi · Witness'], ['legal_research', 'Research Agent']].map(([id, label]) => {
            const state = agentActivities[id];
            return <div key={id} className="bg-navy px-3 py-2 text-[10px]">
              <p className="font-semibold text-ivory/85">{label}</p>
              <p className={cn("mt-0.5", state === "working" ? "text-brass-light" : state === "complete" ? "text-emerald-300" : "text-ivory/45")}>
                {state === "working" ? "Working now…" : state === "complete" ? "Response ready · waiting for you" : "Ready"}
              </p>
            </div>;
          })}
        </div>

        <div className="border-b border-ivory/10 bg-navy/60 px-4 py-2.5 text-xs text-ivory/80 sm:px-6">
          <span className="font-semibold text-brass-light">Round {roundNumber} Focus ({roundFocus.title}): </span>
          <span>{roundFocus.brief}</span>
        </div>

        <CourtroomMediaBar
          roundNumber={roundNumber}
          maxRounds={3}
          stageName={roundFocus.title}
        />

        <SpeechPreferences auto={autoSpeak} muted={muted} onAutoChange={setAutoSpeak} onMuteChange={setMuted} />

        {/* Transcript Toolbar + Bounded Single-Screen Viewport */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ivory/10 bg-navy/40 px-4 py-2 text-[11px] sm:px-6">
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="search"
              value={transcriptSearch}
              onChange={(e) => setTranscriptSearch(e.target.value)}
              placeholder="Search transcript…"
              aria-label="Search hearing transcript"
              className="w-40 rounded border border-ivory/20 bg-ink/60 px-2.5 py-1 text-[11px] text-ivory placeholder:text-ivory/45 focus:border-brass focus:outline-none"
            />
            <select
              value={speakerFilter}
              onChange={(e) => setSpeakerFilter(e.target.value)}
              aria-label="Filter transcript by speaker"
              className="rounded border border-ivory/20 bg-ink/60 px-2 py-1 text-[11px] text-ivory"
            >
              <option value="all">All speakers</option>
              <option value="user">You (Counsel)</option>
              <option value="judge">Judge Nyaya</option>
              <option value="opposing_counsel">Opposing Counsel</option>
              <option value="witness">Witness</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setAutoFollow((v) => !v)}
              className="rounded border border-ivory/20 px-2 py-1 text-[10.5px] text-ivory/80 hover:border-brass"
            >
              {autoFollow ? "Auto-follow: On" : "Auto-follow: Paused"}
            </button>
            <button
              type="button"
              onClick={exportTranscript}
              disabled={session.rounds.length === 0}
              className="rounded border border-brass/40 px-2 py-1 text-[10.5px] text-brass-light hover:bg-brass/15 disabled:opacity-40"
            >
              Export
            </button>
          </div>
        </div>

        <div ref={transcriptBoxRef} className="max-h-[340px] overflow-y-auto space-y-5 p-4 sm:p-6">
          {session.status === "completed" && session.evaluation && (
            <CourtroomEvaluationReport
              evaluation={session.evaluation as any}
              caseTitle={caseDetail.title || "Courtroom Session"}
              rounds={session.rounds.map((r) => ({
                speaker: r.speaker,
                content: r.content,
                stage: r.stage,
                createdAt: r.createdAt,
              }))}
            />
          )}
          {session.rounds.length === 0 ? (
            <p className="py-6 text-center font-serif text-[16px] text-ivory/75">No arguments yet. Open with your position and the evidence it rests on.</p>
          ) : (
            <ol className="space-y-5 text-ink">
              {session.rounds
                .filter((round) => speakerFilter === "all" || round.speaker === speakerFilter)
                .filter((round) => !transcriptSearch.trim() || round.content.toLowerCase().includes(transcriptSearch.trim().toLowerCase()))
                .map((round, index) => (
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
          <>
            <button
              type="button"
              onClick={() => setResearchOpen((open) => !open)}
              aria-expanded={researchOpen}
              aria-label="Toggle In-Chambers Research"
              title="In-Chambers Research"
              className="fixed bottom-6 right-6 z-40 inline-flex items-center gap-2 rounded-full border border-brass/60 bg-navy px-4 py-3 text-[12px] font-semibold tracking-[0.08em] text-ivory shadow-xl transition hover:bg-walnut focus:outline-none focus:ring-2 focus:ring-brass"
            >
              <BookOpen className="h-4 w-4 text-brass shrink-0" aria-hidden />
              <span>Research</span>
              {researchResult && <span className="h-2 w-2 rounded-full bg-brass" aria-hidden />}
            </button>

            {researchOpen && (
              <section
                className="fixed bottom-20 right-6 z-40 w-[min(92vw,34rem)] max-h-[75vh] overflow-y-auto rounded-[4px] border border-brass/40 bg-ivory p-4 text-ink shadow-2xl sm:p-5"
                aria-labelledby="hearing-research-title"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-1.5">
                      <BookOpen className="h-3 w-3 text-brass shrink-0" aria-hidden />
                      <p className="text-[10px] font-semibold tracking-[0.16em] text-brass">IN-CHAMBERS RESEARCH · AUTHORIZED RECORD</p>
                    </div>
                    <h3 id="hearing-research-title" className="mt-1 font-serif text-[19px]">Research this case</h3>
                    <p className="mt-1 text-[12px] text-muted">Search authorized case documents and precedent sources. Grounded in authentic law without speculative predictions.</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <label className="text-[11px] text-muted">Language
                      <select value={researchLanguage} onChange={(event) => setResearchLanguage(event.target.value)} className="ml-1.5 border border-line bg-paper px-2 py-1 text-ink">
                        <option value="en">English</option><option value="hi">Hindi</option><option value="hinglish">Hinglish</option>
                      </select>
                    </label>
                    <button
                      type="button"
                      onClick={() => setResearchOpen(false)}
                      aria-label="Close research panel"
                      className="rounded p-1 text-muted transition hover:bg-paper hover:text-ink"
                    >
                      <X className="h-4 w-4" aria-hidden />
                    </button>
                  </div>
                </div>
                <form className="mt-3 flex flex-col gap-2 sm:flex-row" onSubmit={(event) => { event.preventDefault(); void searchCaseLaw(); }}>
                  <input aria-label="Case research question" value={researchQuery} onChange={(event) => setResearchQuery(event.target.value)} maxLength={4000} placeholder="Ask a question about the legal issues or statutes in this case…" className="min-w-0 flex-1 border border-line bg-paper px-3 py-2 text-[14px] outline-none focus:border-brass" />
                  <Button type="submit" size="sm" loading={researchBusy} disabled={!researchQuery.trim()} leadingIcon={<Search className="h-3.5 w-3.5" aria-hidden />}>Research</Button>
                </form>
                {researchFailure && <ErrorState error={researchFailure} compact className="mt-3" />}
                {researchResult && (
                  <div className="mt-4 border-t border-line pt-3">
                    <ResearchResultView
                      result={researchResult}
                      caseId={caseId}
                      compact
                      onAddSourceToDraft={addSourceToDraft}
                      draftSources={draftSources}
                      canAddToDraft={yourTurn && busy === null}
                    />
                  </div>
                )}
              </section>
            )}
          </>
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
              {/* Bench Initialization Protocol prompt */}
              {session.rounds.length === 1 && session.rounds[0].speaker === "judge" && (
                <div className="mb-3.5 rounded border border-brass/45 bg-ivory p-3.5 text-ink shadow-sm">
                  <div className="flex items-center gap-1.5 text-brass">
                    <Gavel className="h-3.5 w-3.5" />
                    <span className="text-[10.5px] font-bold uppercase tracking-wider">
                      Presiding Bench Protocol · Initialization
                    </span>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-ink/80">
                    Justice Nyaya has established the rules of procedure (3 rounds, decorum, statutory grounding) and asked if you are ready to start.
                  </p>
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setDraft(
                          `May it please this Hon'ble Bench. Counsel appears for the ${session.position || "petitioner"} and is fully prepared to commence oral submissions. We respectfully formulate our primary contentions on merits...`
                        )
                      }
                      className="rounded bg-brass px-3 py-1 text-xs font-semibold text-navy transition hover:bg-brass-light shadow-sm"
                    >
                      “Ready to proceed, My Lord”
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setDraft(
                          `May it please the Court. Under Section 482 CrPC (now Section 528 BNSS), Counsel submits that the impugned FIR is fundamentally non-maintainable and constitutes a manifest abuse of judicial process...`
                        )
                      }
                      className="rounded border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink transition hover:border-brass"
                    >
                      “Open on Section 482 CrPC / BNSS”
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setDraft(
                          `May it please this Hon'ble Court. Counsel submits that fundamental constitutional protections under Article 21 and the principles of natural justice have been breached...`
                        )
                      }
                      className="rounded border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink transition hover:border-brass"
                    >
                      “Open on Article 21 Grounds”
                    </button>
                  </div>
                </div>
              )}

              <div className="flex items-center justify-between">
                <label htmlFor="argument" className="text-[10px] font-semibold tracking-[0.16em] text-brass-light">
                  {session.rounds.length <= 1 ? "OPENING ARGUMENT" : "YOUR SUBMISSION"}
                </label>
              </div>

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

  const activeStage = sessions.data?.some((s) => s.status === "completed") && !sessions.data?.some((s) => s.status === "in_progress" || s.status === "setup")
    ? 5
    : sessions.data?.some((s) => s.status === "in_progress" || s.status === "setup")
    ? 4
    : 3;

  return (
    <div>
      <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Sadar Adalat · Chamber of Argument</p>
          <h2 className="mt-2 font-serif text-[1.7rem] font-medium leading-tight text-ink">Present your oral submissions before the Judicial Bench (Nyaya).</h2>
          <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-muted">
            Submit an argument, review opposing counsel and judicial assessment, then request an evaluation. Generated analysis is educational and requires independent verification.
          </p>
        </div>
        <div className="flex flex-col items-start gap-2 sm:items-end">
          <nav aria-label="Sadar Adalat stages" className="flex flex-wrap items-center gap-1.5">
            {SADAR_STAGES.map((st) => {
              const isDone = activeStage > st.n;
              const isCurrent = activeStage === st.n;
              return (
                <span
                  key={st.n}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-[3px] border px-2 py-1 text-[10.5px] font-medium",
                    isCurrent
                      ? "border-brass bg-navy text-ivory"
                      : isDone
                      ? "border-brass/40 bg-ivory text-ink"
                      : "border-line bg-paper text-muted"
                  )}
                >
                  <span className="font-mono text-[9.5px] opacity-75">{String(st.n).padStart(2, "0")}</span>
                  <span>{st.label}</span>
                </span>
              );
            })}
          </nav>
          <Pill tone="neutral">Educational · not a prediction</Pill>
        </div>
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
                        <Scale className="h-3.5 w-3.5 text-brass-light shrink-0" aria-hidden />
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
