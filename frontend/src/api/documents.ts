import { request, toList, withQuery } from "./client";
import { ApiError } from "@/services/apiClient";
import type { CaseDocument, DocumentDetail, ImportantFactsResponse, ProcessingStatusValue } from "./types";

const PROCESSING_STATUSES: ProcessingStatusValue[] = ["queued", "processing", "processed", "failed", "needs_review"];

function requireDocument(value: CaseDocument, caseId: string): CaseDocument {
  if (
    !value
    || typeof value.id !== "string"
    || !value.id.trim()
    || typeof value.name !== "string"
    || !value.name.trim()
    || !PROCESSING_STATUSES.includes(value.status)
    || (value.caseId && value.caseId !== caseId)
  ) {
    throw new ApiError("The document service returned an incomplete document record.", {
      status: 502,
      code: "unexpected_response",
    });
  }
  const language = value.language && ["en", "hi", "mixed"].includes(value.language) ? value.language : undefined;
  const pages = typeof value.pages === "number" && Number.isFinite(value.pages) && value.pages >= 0 ? value.pages : undefined;
  const sizeBytes = typeof value.sizeBytes === "number" && Number.isFinite(value.sizeBytes) && value.sizeBytes >= 0 ? value.sizeBytes : undefined;
  const type = typeof value.type === "string" && value.type.trim() ? value.type : undefined;
  const caseTitle = typeof value.caseTitle === "string" && value.caseTitle.trim() ? value.caseTitle : undefined;
  const uploadedAt = typeof value.uploadedAt === "string" ? value.uploadedAt : undefined;
  const processedAt = typeof value.processedAt === "string" ? value.processedAt : undefined;
  return { ...value, caseId, language, pages, sizeBytes, type, caseTitle, uploadedAt, processedAt };
}

function requireDocumentDetail(value: DocumentDetail, caseId: string, documentId: string): DocumentDetail {
  const base = requireDocument(value, caseId);
  if (base.id !== documentId) {
    throw new ApiError("The document response does not belong to the requested document.", {
      status: 403,
      code: "forbidden",
    });
  }
  const pagesText = Array.isArray(value.pagesText)
    ? value.pagesText.filter((page) => page && Number.isFinite(page.page) && typeof page.text === "string")
    : undefined;
  const entities = Array.isArray(value.entities)
    ? value.entities.filter((entity) => entity && typeof entity.type === "string" && typeof entity.value === "string")
    : undefined;
  const evidence = Array.isArray(value.evidence)
    ? value.evidence.filter((item) =>
        item
        && typeof item.id === "string"
        && typeof item.excerpt === "string"
        && (!item.documentId || item.documentId === documentId)
      )
    : undefined;
  const metadata = value.metadata && typeof value.metadata === "object" && !Array.isArray(value.metadata)
    ? value.metadata
    : undefined;
  const extractedText = typeof value.extractedText === "string" ? value.extractedText : undefined;
  return { ...base, extractedText, pagesText, entities, evidence, metadata };
}

/**
 * GET  /cases/{id}/documents
 * POST /cases/{id}/documents            multipart: file, language?
 * GET  /cases/{id}/documents/{docId}
 * GET  /documents?status=failed,needs_review&page_size=   (across the user's cases)
 */
export const documentsApi = {
  async getViewUrl(caseId: string, documentId: string): Promise<string> {
    const data = await request<{ viewUrl?: string; view_url?: string }>(
      `/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(documentId)}/view`,
      { method: "GET" }
    );
    return data.viewUrl ?? data.view_url ?? "";
  },
  async list(caseId: string, signal?: AbortSignal): Promise<CaseDocument[]> {
    const data = await request<unknown>(`/cases/${encodeURIComponent(caseId)}/documents`, { signal });
    return toList<CaseDocument>(data).map((document) => requireDocument(document, caseId));
  },

  process(caseId: string, documentId: string): Promise<CaseDocument> {
    return request<CaseDocument>(
      `/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(documentId)}/process`,
      { method: "POST", timeoutMs: 120_000 }
    ).then((document) => requireDocument(document, caseId));
  },

  retry(caseId: string, documentId: string): Promise<CaseDocument> {
    return request<CaseDocument>(
      `/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(documentId)}/retry`,
      { method: "POST", timeoutMs: 120_000 }
    ).then((document) => requireDocument(document, caseId));
  },

  get(caseId: string, documentId: string, signal?: AbortSignal): Promise<DocumentDetail> {
    return request<DocumentDetail>(
      `/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(documentId)}`,
      { signal }
    ).then((document) => requireDocumentDetail(document, caseId, documentId));
  },

  upload(caseId: string, file: File, sourceUrl?: string): Promise<CaseDocument> {
    const form = new FormData();
    form.append("file", file, file.name);
    if (sourceUrl) form.append("source_url", sourceUrl);
    return request<CaseDocument>(`/cases/${encodeURIComponent(caseId)}/documents`, {
      method: "POST",
      body: form,
      timeoutMs: 120_000,
    }).then((document) => requireDocument(document, caseId));
  },

  uploadBatch(caseId: string, files: Array<{ file: File; kind: "document_upload" | "image_upload" | "camera_capture" }>, batchId: string) {
    const form = new FormData();
    files.forEach(({ file, kind }) => { form.append("files", file, file.name); form.append("intake_kinds", kind); });
    form.append("batch_id", batchId);
    return request<{
      batchId: string;
      items: Array<{ order: number; filename: string; existing: boolean; document?: CaseDocument; error?: string }>;
      successCount: number;
      failureCount: number;
      partialSuccess: boolean;
    }>(`/cases/${encodeURIComponent(caseId)}/documents/batch`, { method: "POST", body: form, timeoutMs: 180_000 });
  },

  async listAcrossCases(
    params: { status?: ProcessingStatusValue[]; pageSize?: number } = {},
    signal?: AbortSignal
  ): Promise<CaseDocument[]> {
    const data = await request<unknown>(withQuery("/documents", { status: params.status, page_size: params.pageSize }), { signal });
    return toList<CaseDocument>(data);
  },
};

export const importantFactsApi = {
  async extract(caseId: string, documentId: string): Promise<ImportantFactsResponse> {
    return request<ImportantFactsResponse>(
      `/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(documentId)}/important-facts`,
      { method: "POST", timeoutMs: 120_000 }
    );
  },
};
