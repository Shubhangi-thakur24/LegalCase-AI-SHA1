import type { CaseSummary } from "@/api/types";

export interface RecentCaseChatSummary {
  caseId: string;
  caseTitle: string;
  messageCount: number;
  lastSnippet: string;
  lastTimestamp?: string;
}

export interface RecentResearchSession {
  query: string;
  mode: string;
  time?: string;
  caseId?: string;
  href: string;
}

/** Read real persisted case chat threads for the user's known cases (never fabricates threads). */
export function readRecentCaseChats(cases: ReadonlyArray<CaseSummary>, limit = 4): RecentCaseChatSummary[] {
  if (typeof window === "undefined" || !window.localStorage) return [];
  const chats: RecentCaseChatSummary[] = [];

  for (const item of cases) {
    try {
      const raw = window.localStorage.getItem(`case_chat_thread_${item.id}`);
      if (!raw) continue;
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed) || parsed.length === 0) continue;
      const last = parsed[parsed.length - 1] as { content?: unknown; createdAt?: unknown };
      const content = typeof last?.content === "string" ? last.content.replace(/\s+/g, " ").trim() : "";
      chats.push({
        caseId: item.id,
        caseTitle: item.title,
        messageCount: parsed.length,
        lastSnippet: content ? content.slice(0, 120) : "Conversation recorded in this matter.",
        lastTimestamp: typeof last?.createdAt === "string" ? last.createdAt : undefined,
      });
    } catch {
      /* Ignore malformed localStorage entries */
    }
    if (chats.length >= limit) break;
  }

  return chats;
}

/** Read real persisted legal research queries from local workspace storage. */
export function readRecentResearchSessions(
  activeCaseId: string | null | undefined,
  cases: ReadonlyArray<CaseSummary>,
  limit = 5
): RecentResearchSession[] {
  if (typeof window === "undefined" || !window.localStorage) return [];

  const keys = new Set<string>(["global"]);
  if (activeCaseId) keys.add(activeCaseId);
  for (const c of cases.slice(0, 5)) keys.add(c.id);

  const seen = new Set<string>();
  const sessions: RecentResearchSession[] = [];

  for (const scope of keys) {
    try {
      const raw = window.localStorage.getItem(`legal_research_history_${scope}`);
      if (!raw) continue;
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) continue;
      for (const entry of parsed) {
        const query = typeof entry?.query === "string" ? entry.query.trim() : "";
        if (!query || seen.has(query.toLowerCase())) continue;
        seen.add(query.toLowerCase());
        const caseId = scope !== "global" ? scope : undefined;
        sessions.push({
          query,
          mode: typeof entry?.mode === "string" ? entry.mode : "ai",
          time: typeof entry?.time === "string" ? entry.time : undefined,
          caseId,
          href: `/research?q=${encodeURIComponent(query)}${caseId ? `&caseId=${encodeURIComponent(caseId)}` : ""}`,
        });
        if (sessions.length >= limit) return sessions;
      }
    } catch {
      /* Ignore malformed localStorage entries */
    }
  }

  return sessions;
}
