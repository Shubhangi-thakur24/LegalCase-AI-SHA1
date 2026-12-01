import type { CaseDetail, CaseDocument } from "@/api/types";

export type TimelineStage =
  | "incident"
  | "filing"
  | "evidence"
  | "hearing"
  | "order"
  | "general";

export interface CaseTimelineEvent {
  id: string;
  title: string;
  description: string;
  occurredAt: string;
  stage: TimelineStage;
  stageLabel: string;
  source: {
    label: string;
    href: string;
  };
}

export interface CaseTimeline {
  events: CaseTimelineEvent[];
  missingDateCount: number;
  incidentDate?: string | null;
  filingDate?: string | null;
  nextHearingDate?: string | null;
}

function parseTimestamp(value: string | null | undefined): number | null {
  if (typeof value !== "string" || !value.trim()) return null;
  const datePart = /^(\d{4}-\d{2}-\d{2})(?:$|T)/i.exec(value)?.[1];
  if (datePart) {
    const date = new Date(`${datePart}T00:00:00.000Z`);
    if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== datePart) return null;
  }
  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp) ? timestamp : null;
}

function caseEvent(
  caseId: string,
  id: string,
  title: string,
  description: string,
  value: string | null | undefined,
  stage: TimelineStage = "general",
  stageLabel = "Procedural Milestone"
): CaseTimelineEvent | null {
  const occurredAt = value?.trim();
  if (parseTimestamp(occurredAt) === null || !occurredAt) return null;
  return {
    id,
    title,
    description,
    occurredAt,
    stage,
    stageLabel,
    source: { label: "Open case record", href: `/cases/${encodeURIComponent(caseId)}` },
  };
}

function documentEvent(
  caseId: string,
  document: CaseDocument,
  id: string,
  title: string,
  description: string,
  value: string | null | undefined,
  stage: TimelineStage = "general",
  stageLabel = "Document Record"
): CaseTimelineEvent | null {
  const occurredAt = value?.trim();
  if (parseTimestamp(occurredAt) === null || !occurredAt) return null;
  return {
    id,
    title,
    description,
    occurredAt,
    stage,
    stageLabel,
    source: {
      label: "Open document",
      href: `/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(document.id)}`,
    },
  };
}

function classifyDocumentStage(name: string): { stage: TimelineStage; stageLabel: string } {
  const lower = name.toLowerCase();
  if (/\b(order|judgment|decree|stay|interim|ruling)\b/.test(lower)) {
    return { stage: "order", stageLabel: "Judicial Order & Ruling" };
  }
  if (/\b(petition|plaint|affidavit|vakalatnama|written statement|appeal|application)\b/.test(lower)) {
    return { stage: "filing", stageLabel: "Pleading & Filing" };
  }
  if (/\b(evidence|annexure|exhibit|proof|statement|witness|inspection)\b/.test(lower)) {
    return { stage: "evidence", stageLabel: "Evidentiary Deposit" };
  }
  return { stage: "general", stageLabel: "Document Entry" };
}

export function buildCaseTimeline(
  caseRecord: CaseDetail,
  documents: CaseDocument[]
): CaseTimeline {
  const events: CaseTimelineEvent[] = [];
  let missingDateCount = 0;
  const createdAt = parseTimestamp(caseRecord.createdAt);
  const updatedAt = parseTimestamp(caseRecord.updatedAt);

  // 1. Cause of Action / Incident
  if (caseRecord.incidentDate) {
    const incident = caseEvent(
      caseRecord.id,
      "case-incident-date",
      "Cause of Action / Incident Date",
      "Date of primary incident or cause of action recorded for this matter.",
      caseRecord.incidentDate,
      "incident",
      "Incident & Cause"
    );
    if (incident) events.push(incident);
    else missingDateCount += 1;
  }

  // 2. Formal Court Filing
  if (caseRecord.filingDate) {
    const filing = caseEvent(
      caseRecord.id,
      "case-filing-date",
      "Matter Filed in Court",
      `Formally filed before ${caseRecord.court || "the competent judicial bench"}.`,
      caseRecord.filingDate,
      "filing",
      "Court Filing"
    );
    if (filing) events.push(filing);
    else missingDateCount += 1;
  }

  // 3. Digital Intake Record
  const created = caseEvent(
    caseRecord.id,
    "case-created",
    "Digital Matter Initialized",
    "Case docket initialized in LegalCase AI workspace.",
    caseRecord.createdAt,
    "general",
    "Intake & Onboarding"
  );
  if (created) events.push(created);
  else missingDateCount += 1;

  // 4. Next Hearing / Scheduled Date
  if (caseRecord.nextHearing) {
    const nextH = caseEvent(
      caseRecord.id,
      "case-next-hearing",
      "Scheduled Court Hearing",
      `Listing scheduled before ${caseRecord.court || "court bench"}.`,
      caseRecord.nextHearing,
      "hearing",
      "Court Hearing"
    );
    if (nextH) events.push(nextH);
  }

  // 5. Recent Modification (if distinct from creation)
  if (caseRecord.updatedAt && updatedAt !== null && createdAt !== null && updatedAt - createdAt > 60_000) {
    const updated = caseEvent(
      caseRecord.id,
      "case-updated",
      "Matter Record Synchronized",
      "Case details, court status, or party records updated.",
      caseRecord.updatedAt,
      "general",
      "Record Sync"
    );
    if (updated) events.push(updated);
  }

  // 6. Documents & Evidence
  for (const document of documents) {
    if (document.caseId !== caseRecord.id) continue;
    const { stage, stageLabel } = classifyDocumentStage(document.name);

    const docDate = document.uploadedAt;
    const uploaded = documentEvent(
      caseRecord.id,
      document,
      `document-uploaded-${document.id}`,
      document.name,
      `Filed under ${stageLabel.toLowerCase()}. Document status: ${document.status.replace("_", " ")}.`,
      docDate,
      stage,
      stageLabel
    );
    if (uploaded) events.push(uploaded);
    else missingDateCount += 1;
  }

  events.sort((a, b) => Date.parse(a.occurredAt) - Date.parse(b.occurredAt));

  return {
    events,
    missingDateCount,
    incidentDate: caseRecord.incidentDate,
    filingDate: caseRecord.filingDate,
    nextHearingDate: caseRecord.nextHearing,
  };
}
