import type { AICaseDraft } from "@/api/cases";

export type DraftFormField =
  | "title"
  | "description"
  | "caseType"
  | "court"
  | "caseNumber"
  | "partiesText"
  | "facts"
  | "legalIssues"
  | "filingDate"
  | "incidentDate";

export interface ConversationTurn {
  role: "user" | "assistant";
  content: string;
}

export function buildCaseDraftSource(messages: ConversationTurn[]): string {
  return messages
    .filter((message) => message.role === "user")
    .map((message) => `<user_message>\n${message.content.trim()}\n</user_message>`)
    .join("\n\n");
}

export function getCaseDraftSuggestions(draft: AICaseDraft): Partial<Record<DraftFormField, string>> {
  const suggestions: Partial<Record<DraftFormField, string>> = {};
  const fields: Array<[DraftFormField, string | null | undefined]> = [
    ["title", draft.title],
    ["description", draft.description],
    ["caseType", draft.caseType],
    ["court", draft.courtName],
    ["caseNumber", draft.caseNumber],
    ["partiesText", draft.parties],
    ["facts", draft.facts],
    ["legalIssues", draft.legalIssues],
    ["filingDate", draft.filingDate],
    ["incidentDate", draft.incidentDate],
  ];
  for (const [field, value] of fields) {
    if (typeof value === "string" && value.trim()) suggestions[field] = value.trim();
  }
  return suggestions;
}

export function nextUnaskedMissingField(
  missingFields: string[],
  askedFields: Set<string>
): string | null {
  return missingFields.find((field) => {
    const normalized = field.trim().toLocaleLowerCase();
    return normalized.length > 0 && !askedFields.has(normalized);
  }) ?? null;
}

export function normalizeMissingField(field: string): string {
  return field.trim().toLocaleLowerCase();
}

export function isSafeHttpUrl(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}
