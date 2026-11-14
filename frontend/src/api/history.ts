import { request, toPage, withQuery } from "./client";
import type { HistoryEntry, Paginated } from "./types";

/** GET /history?page=&page_size=&case_id= → HistoryEntry[] | envelope */
export const historyApi = {
  async list(
    params: { page?: number; pageSize?: number; caseId?: string; signal?: AbortSignal } = {}
  ): Promise<Paginated<HistoryEntry>> {
    const { signal, page = 1, pageSize = 30, caseId } = params;
    const data = await request<unknown>(withQuery("/history", { page, page_size: pageSize, case_id: caseId }), { signal });
    return toPage<HistoryEntry>(data, { page, pageSize });
  },
};
