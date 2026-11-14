import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  Calendar,
  Clock,
  FileText,
  Gavel,
  Landmark,
  Scale,
} from "lucide-react";
import { documentsApi } from "@/api/documents";
import { useResource } from "@/hooks/useResource";
import { SectionTitle } from "@/components/layout/PageHeader";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { formatDate } from "@/utils/format";
import { buildCaseTimeline, type TimelineStage } from "@/utils/caseTimeline";

function formatTimelineDate(value: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return formatDate(value, { time: true });
  const date = new Date(`${value}T00:00:00.000Z`);
  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

function getStageIcon(stage: TimelineStage) {
  switch (stage) {
    case "incident":
      return <Clock className="h-4 w-4" aria-hidden />;
    case "filing":
      return <Landmark className="h-4 w-4" aria-hidden />;
    case "evidence":
      return <FileText className="h-4 w-4" aria-hidden />;
    case "hearing":
      return <Calendar className="h-4 w-4" aria-hidden />;
    case "order":
      return <Gavel className="h-4 w-4" aria-hidden />;
    default:
      return <Scale className="h-4 w-4" aria-hidden />;
  }
}

function getStageBadgeClasses(stage: TimelineStage): string {
  switch (stage) {
    case "incident":
      return "border-amber-500/30 bg-amber-500/10 text-amber-900";
    case "filing":
      return "border-navy/30 bg-navy/10 text-navy";
    case "evidence":
      return "border-sky-500/30 bg-sky-500/10 text-sky-900";
    case "hearing":
      return "border-brass/40 bg-brass/10 text-brass-dark";
    case "order":
      return "border-purple-500/30 bg-purple-500/10 text-purple-900";
    default:
      return "border-line bg-paper text-muted";
  }
}

export default function CaseTimelinePage() {
  const caseRecord = useCase();
  const documents = useResource(
    (signal) => documentsApi.list(caseRecord.id, signal),
    [caseRecord.id],
    { subject: "documents for this case" }
  );

  const timeline = buildCaseTimeline(caseRecord, documents.data ?? []);

  return (
    <section aria-labelledby="case-timeline-title">
      <SectionTitle
        title={<span id="case-timeline-title">Procedural Timeline</span>}
        description="Chronological view of filings, hearings, orders, and evidence for this matter."
      />

      {/* Quick Milestone Summary Bar */}
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-line bg-paper p-3.5 shadow-xs">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
            Filing Date
          </p>
          <p className="mt-1 font-serif text-[15px] font-medium text-ink">
            {timeline.filingDate ? formatTimelineDate(timeline.filingDate) : "Not recorded"}
          </p>
        </div>

        <div className="rounded-lg border border-line bg-paper p-3.5 shadow-xs">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
            Cause of Action
          </p>
          <p className="mt-1 font-serif text-[15px] font-medium text-ink">
            {timeline.incidentDate ? formatTimelineDate(timeline.incidentDate) : "Not recorded"}
          </p>
        </div>

        <div className="rounded-lg border border-line bg-paper p-3.5 shadow-xs">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
            Next Scheduled Hearing
          </p>
          <p className="mt-1 font-serif text-[15px] font-medium text-brass">
            {timeline.nextHearingDate ? formatTimelineDate(timeline.nextHearingDate) : "Awaiting listing"}
          </p>
        </div>
      </div>

      <div className="mt-6">
        {documents.status === "loading" && <LoadingState label="Loading procedural timeline" />}

        {documents.status === "error" && (
          <ErrorState error={documents.error} onRetry={documents.reload} />
        )}

        {documents.status === "success" && timeline.events.length === 0 && (
          <EmptyState
            title="No dated procedural events yet"
            description="Add filing dates, court notices, or upload case pleadings and orders to build the procedural record."
          />
        )}

        {documents.status === "success" && timeline.events.length > 0 && (
          <div className="space-y-4">
            <ol aria-label="Chronological case milestones" className="relative ml-3 border-l-2 border-line">
              {timeline.events.map((event) => (
                <li key={event.id} className="relative mb-6 pl-8 last:mb-0">
                  {/* Track Node Icon */}
                  <span
                    className={`absolute -left-[17px] top-1 flex h-8 w-8 items-center justify-center rounded-full border shadow-xs ${getStageBadgeClasses(
                      event.stage
                    )}`}
                    aria-hidden
                  >
                    {getStageIcon(event.stage)}
                  </span>

                  {/* Milestone Card */}
                  <div className="rounded-lg border border-line bg-paper p-4 shadow-xs transition-all hover:border-brass/50 hover:shadow-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wider ${getStageBadgeClasses(
                            event.stage
                          )}`}
                        >
                          {event.stageLabel}
                        </span>
                        <time
                          dateTime={event.occurredAt}
                          className="text-[12px] font-medium text-muted"
                        >
                          {formatTimelineDate(event.occurredAt)}
                        </time>
                      </div>

                      <Link
                        to={event.source.href}
                        className="inline-flex items-center gap-1 text-[11.5px] font-semibold text-brass transition-colors hover:text-ink hover:underline"
                      >
                        {event.source.label}
                        <ArrowUpRight className="h-3 w-3" aria-hidden />
                      </Link>
                    </div>

                    <h3 className="mt-2 font-serif text-[16px] font-semibold leading-snug text-ink">
                      {event.title}
                    </h3>

                    <p className="mt-1 text-[13px] leading-relaxed text-muted">
                      {event.description}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </section>
  );
}
