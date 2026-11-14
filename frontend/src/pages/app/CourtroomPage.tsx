import { useState } from "react";
import { Link } from "react-router-dom";
import { Send } from "lucide-react";
import { courtroomApi } from "@/api/courtroom";
import { describeError, type UserFacingError } from "@/api/client";
import type { CourtroomRound, CourtroomSession, CourtroomSpeaker } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { formatDate, titleCase } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { SectionTitle } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { ErrorState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { CitationBadge, Pill } from "@/components/legal/Badges";

const SPEAKER: Record<CourtroomSpeaker, { label: string; seat: string }> = {
  user: { label: "Counsel (you)", seat: "Bar" },
  opposing_counsel: { label: "Opposing counsel", seat: "Bar" },
  judge: { label: "Judge", seat: "Bench" },
  evaluator: { label: "Hearing evaluator", seat: "Bench" },
};

function expectedSpeaker(session: CourtroomSession): CourtroomSpeaker {
  if (session.awaiting) return session.awaiting;
  if (session.status === "completed") return "evaluator";
  const last = session.rounds[session.rounds.length - 1];
  if (!last) return "user";
  return last.speaker === "user" ? "opposing_counsel" : "user";
}

function Round({ round, caseId }: { round: CourtroomRound; caseId: string }) {
  const meta = SPEAKER[round.speaker] ?? { label: titleCase(round.speaker), seat: "Bar" };
  const right = round.speaker === "opposing_counsel";
  const bench = round.speaker === "judge" || round.speaker === "evaluator";

  if (bench) {
    return (
      <li className="flex justify-center">
        <div className={cn("w-full max-w-2xl rounded-[3px] border p-5", round.speaker === "evaluator" ? "border-indigo-ai/30 bg-indigo-soft/70" : "border-brass/40 bg-ivory")}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className={cn("text-[10px] font-bold tracking-[0.16em]", round.speaker === "evaluator" ? "text-indigo-ai" : "text-brass")}>{meta.label.toUpperCase()} · BENCH</p>
            {round.stage && <span className="text-[11px] text-muted">{titleCase(round.stage)}</span>}
          </div>
          <p className="mt-3 whitespace-pre-line font-serif text-[16.5px] leading-[1.65] text-ink">{round.content}</p>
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
            <p className="text-[10px] font-semibold tracking-[0.16em] text-brass">{meta.label.toUpperCase()}</p>
            <p className="text-[10px] font-medium text-muted">
              {round.stage ? titleCase(round.stage) : `Round ${round.round ?? ""}`}
              {round.createdAt && ` · ${formatDate(round.createdAt, { time: true })}`}
            </p>
          </div>
          <p className="mt-4 whitespace-pre-line font-serif text-[17px] leading-[1.6] text-ink">{round.content}</p>
          {round.citations && round.citations.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {round.citations.map((citation) => (
                <CitationBadge key={citation.id} citation={citation} caseId={caseId} />
              ))}
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

function HearingRoom({ session, caseId, onUpdate }: { session: CourtroomSession; caseId: string; onUpdate: (next: CourtroomSession) => void }) {
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState<"argue" | "conclude" | null>(null);
  const [failure, setFailure] = useState<UserFacingError | null>(null);
  const awaiting = expectedSpeaker(session);
  const live = session.status === "in_progress" || session.status === "setup";
  const yourTurn = live && awaiting === "user";

  const submit = async () => {
    const content = draft.trim();
    if (!content || busy) return;
    setBusy("argue");
    setFailure(null);
    try {
      onUpdate(await courtroomApi.submitArgument(caseId, session.id, { content }));
      setDraft("");
    } catch (error) {
      setFailure(describeError(error, "your argument"));
    } finally {
      setBusy(null);
    }
  };

  const conclude = async () => {
    setBusy("conclude");
    setFailure(null);
    try {
      onUpdate(await courtroomApi.concludeSession(caseId, session.id));
    } catch (error) {
      setFailure(describeError(error, "the evaluation"));
    } finally {
      setBusy(null);
    }
  };

  const seats: { key: CourtroomSpeaker; role: string; who: string }[] = [
    { key: "user", role: "Counsel", who: session.position ? `You · ${titleCase(session.position)}` : "You" },
    { key: "judge", role: "Judge / Evaluator", who: "Bench · AI" },
    { key: "opposing_counsel", role: "Opposing counsel", who: "AI" },
  ];

  return (
    <div className="rounded-[4px] border border-navy bg-navy text-ivory">
      {/* Bench */}
      <div className="grid grid-cols-3 border-b border-ivory/10">
        {seats.map((seat) => {
          const active = awaiting === seat.key || (seat.key === "judge" && awaiting === "evaluator");
          return (
            <div key={seat.key} className={cn("relative px-3 py-4 text-center transition-colors duration-500 sm:px-4 sm:py-5", seat.key === "judge" && "border-x border-ivory/10 bg-walnut-deep/30", active && "bg-walnut-deep/60")}>
              <p className={cn("text-[9px] font-semibold tracking-[0.18em]", active ? "text-brass-light" : "text-ivory/40")}>{seat.who.toUpperCase()}</p>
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

      {/* Transcript */}
      <div className="space-y-5 p-4 sm:p-6">
        {session.rounds.length === 0 ? (
          <p className="py-6 text-center font-serif text-[16px] italic text-ivory/70">No arguments yet. Open with your position and the evidence it rests on.</p>
        ) : (
          <ol className="space-y-5 text-ink">
            {session.rounds.map((round, index) => (
              <Round key={round.id ?? index} round={round} caseId={caseId} />
            ))}
          </ol>
        )}
      </div>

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
            <textarea
              id="argument"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              rows={4}
              disabled={!yourTurn || busy !== null}
              placeholder={yourTurn ? "Set out your position and point to the passages it rests on…" : "Please wait for the other side."}
              className="mt-2 w-full resize-y rounded-[3px] border border-line bg-paper px-4 py-3 font-serif text-[16px] leading-relaxed text-ink outline-none placeholder:italic placeholder:text-muted/70 focus:border-brass disabled:cursor-not-allowed disabled:opacity-70"
            />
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
  );
}

export default function CourtroomPage() {
  const detail = useCase();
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
          <h2 className="mt-2 font-serif text-[1.7rem] font-medium leading-tight text-ink">Argue this case before a simulated bench.</h2>
          <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-muted">
            Opening argument → counterargument → rebuttal → evaluation. Arguments are grounded in this case's documents; feedback concerns reasoning, not outcome.
          </p>
        </div>
        <Pill tone="neutral">Educational · not a prediction</Pill>
      </div>

      <div className="mt-6">
        <ResourceBoundary resource={sessions} loadingLabel="Preparing the courtroom">
          {(items) => {
            const live = items.find((session) => session.status === "in_progress" || session.status === "setup");
            const past = items.filter((session) => session !== live);
            return (
              <div className="space-y-10">
                {live ? (
                  <HearingRoom session={live} caseId={detail.id} onUpdate={replace} />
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
                      <p className="text-[12px] text-ivory/60">An AI opposing counsel and evaluator join automatically.</p>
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
