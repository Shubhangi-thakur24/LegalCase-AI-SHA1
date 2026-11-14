import { Link, useParams } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowLeft } from "lucide-react";
import { courtroomApi } from "@/api/courtroom";
import { useResource } from "@/hooks/useResource";
import { formatDate, titleCase, toRatio } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { NumberedSection } from "@/components/layout/PageHeader";
import { EASE } from "@/components/ui/Motion";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { Pill } from "@/components/legal/Badges";

const SPEAKER_LABEL: Record<string, string> = { user: "Counsel (you)", opposing_counsel: "Opposing counsel", judge: "Judge", evaluator: "Hearing evaluator" };

export default function CourtroomScorecardPage() {
  const detail = useCase();
  const { sessionId = "" } = useParams();
  const reduce = useReducedMotion();
  const resource = useResource((signal) => courtroomApi.getSession(detail.id, sessionId, signal), [detail.id, sessionId], { subject: "this hearing" });

  return (
    <div>
      <Link to={`/cases/${detail.id}/courtroom`} className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
        Courtroom
      </Link>

      <div className="mt-4">
        <ResourceBoundary resource={resource} loadingLabel="Opening scorecard">
          {(session) => {
            const evaluation = session.evaluation;
            const criteria = (evaluation?.criteria ?? []).filter((criterion) => criterion.score !== null && criterion.score !== undefined);
            const overallRatio = evaluation?.overall != null ? toRatio(evaluation.overallMax ? evaluation.overall / evaluation.overallMax : evaluation.overall) : null;

            return (
              <>
                <header className="border-b border-line pb-5">
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
                    <div>
                      <p className="eyebrow">Post-hearing review</p>
                      <h2 className="display mt-2 text-[1.7rem] sm:text-[2.1rem]">
                        Hearing as {session.position ? titleCase(session.position) : "counsel"}.
                      </h2>
                      <p className="mt-2 text-[12.5px] text-muted">
                        {session.rounds.length} {session.rounds.length === 1 ? "round" : "rounds"} · {formatDate(session.completedAt ?? session.createdAt, { time: true })}
                      </p>
                    </div>
                    <Pill tone={session.status === "completed" ? "success" : "neutral"}>{titleCase(session.status)}</Pill>
                  </div>
                </header>

                {!evaluation && (
                  <div className="mt-6">
                    {session.status === "completed" ? (
                      <EmptyState title="No evaluation was returned" description="The hearing concluded, but the service did not provide feedback for it." />
                    ) : (
                      <InlineNotice
                        tone="warning"
                        action={
                          <ButtonLink to={`/cases/${detail.id}/courtroom`} size="sm" variant="secondary">
                            Return to the hearing
                          </ButtonLink>
                        }
                      >
                        This hearing is still in progress. The scorecard is prepared once the evaluator has reviewed it.
                      </InlineNotice>
                    )}
                  </div>
                )}

                {evaluation && (
                  <div className="mt-2">
                    {(overallRatio !== null || evaluation.summary) && (
                      <NumberedSection numeral="I" title="Evaluation" description="Feedback on reasoning — structure, grounding and responsiveness.">
                        <div className="grid gap-6 md:grid-cols-12">
                          {overallRatio !== null && (
                            <div className="md:col-span-4">
                              <p className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">Overall</p>
                              <p className="mt-1 font-serif text-[3rem] leading-none text-ink">
                                {evaluation.overallMax ? `${evaluation.overall}` : `${Math.round(overallRatio * 100)}%`}
                                {evaluation.overallMax && <span className="text-[1.2rem] text-muted"> / {evaluation.overallMax}</span>}
                              </p>
                            </div>
                          )}
                          {evaluation.summary && (
                            <p className="font-serif text-[17px] leading-relaxed text-ink/90 md:col-span-8">{evaluation.summary}</p>
                          )}
                        </div>
                      </NumberedSection>
                    )}

                    {criteria.length > 0 && (
                      <NumberedSection numeral="II" title="Criteria" description="Only the dimensions the evaluator reported are shown.">
                        <ul className="max-w-2xl space-y-5">
                          {criteria.map((criterion, index) => {
                            const ratio = toRatio(criterion.max ? (criterion.score as number) / criterion.max : (criterion.score as number)) ?? 0;
                            return (
                              <li key={criterion.key}>
                                <div className="flex items-baseline justify-between gap-4 text-[13px]">
                                  <span className="font-semibold text-ink">{criterion.label}</span>
                                  <span className="text-muted">{criterion.max ? `${criterion.score} / ${criterion.max}` : `${Math.round(ratio * 100)}%`}</span>
                                </div>
                                <div className="mt-1.5 h-[3px] w-full bg-indigo-ai/15">
                                  <motion.div
                                    className="h-full origin-left bg-indigo-ai"
                                    initial={reduce ? false : { scaleX: 0 }}
                                    whileInView={{ scaleX: ratio }}
                                    viewport={{ once: true }}
                                    transition={{ duration: 0.9, ease: EASE, delay: index * 0.1 }}
                                    style={{ width: "100%" }}
                                  />
                                </div>
                                {criterion.feedback && <p className="mt-2 text-[13.5px] leading-relaxed text-muted">{criterion.feedback}</p>}
                              </li>
                            );
                          })}
                        </ul>
                      </NumberedSection>
                    )}

                    {((evaluation.strengths?.length ?? 0) > 0 || (evaluation.improvements?.length ?? 0) > 0) && (
                      <NumberedSection numeral="III" title="Observations">
                        <div className="grid gap-8 md:grid-cols-2">
                          {evaluation.strengths && evaluation.strengths.length > 0 && (
                            <div>
                              <p className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-success">What worked</p>
                              <ul className="mt-3 space-y-2.5 border-l-2 border-success/50 pl-4">
                                {evaluation.strengths.map((item, index) => (
                                  <li key={index} className="text-[14.5px] leading-relaxed text-ink/85">
                                    {item}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {evaluation.improvements && evaluation.improvements.length > 0 && (
                            <div>
                              <p className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-warning">To strengthen</p>
                              <ul className="mt-3 space-y-2.5 border-l-2 border-warning/60 pl-4">
                                {evaluation.improvements.map((item, index) => (
                                  <li key={index} className="text-[14.5px] leading-relaxed text-ink/85">
                                    {item}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      </NumberedSection>
                    )}
                  </div>
                )}

                <details className="mt-2 border-t border-line py-6">
                  <summary className="cursor-pointer font-serif text-[1.25rem] font-medium text-ink">Transcript</summary>
                  {session.rounds.length === 0 ? (
                    <p className="mt-3 text-[13.5px] text-muted">No arguments were recorded.</p>
                  ) : (
                    <ol className="mt-5 space-y-5">
                      {session.rounds.map((round, index) => (
                        <li key={round.id ?? index} className="grid gap-2 sm:grid-cols-12 sm:gap-6">
                          <div className="sm:col-span-3">
                            <p className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-brass">{SPEAKER_LABEL[round.speaker] ?? titleCase(round.speaker)}</p>
                            {round.stage && <p className="text-[12px] text-muted">{titleCase(round.stage)}</p>}
                          </div>
                          <p className="whitespace-pre-line font-serif text-[16px] leading-relaxed text-ink/90 sm:col-span-9">{round.content}</p>
                        </li>
                      ))}
                    </ol>
                  )}
                </details>

                <InlineNotice className="mt-2">Educational feedback on legal reasoning. It is not a prediction of any court's decision and is not legal advice.</InlineNotice>
              </>
            );
          }}
        </ResourceBoundary>
      </div>
    </div>
  );
}
