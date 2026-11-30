import { request } from "./client";
import type { QARunRequest, QARunResponse } from "./types";

const base = "/api/qa";

export const qaApi = {
  getStatus(): Promise<QARunResponse> {
    return request<QARunResponse>(`${base}/status`);
  },
  run(payload?: QARunRequest): Promise<QARunResponse> {
    return request<QARunResponse>(`${base}/run`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    });
  },
  rerunCheck(checkId: string): Promise<QARunResponse> {
    return request<QARunResponse>(`${base}/run/${encodeURIComponent(checkId)}`, {
      method: "POST",
    });
  },
  getHistory(): Promise<QARunResponse> {
    return request<QARunResponse>(`${base}/history`);
  },
};
