import { ApiError, requestRefresh, readCookie } from "@/services/apiClient";
import { tokenStorage } from "@/services/tokenStorage";
import { request, withQuery } from "./client";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/+$/, "");

export type PageSizePreset = "A4" | "Letter" | "Legal" | "Custom";
export type PageOrientation = "portrait" | "landscape";
export type MarginPreset = "normal" | "narrow" | "moderate" | "wide" | "court_filing" | "custom";
export type PageNumberFormat = "decimal" | "roman_lower" | "roman_upper";

export interface PageMarginsMm {
  top: number;
  bottom: number;
  left: number;
  right: number;
}

export interface PageBorderConfig {
  enabled: boolean;
  color: string;
  widthPx: number;
  style: "solid" | "double" | "dashed";
}

export interface PageSettings {
  size: PageSizePreset;
  widthMm: number;
  heightMm: number;
  orientation: PageOrientation;
  marginPreset: MarginPreset;
  marginsMm: PageMarginsMm;
  background: string;
  border: PageBorderConfig;
  pageGapPx: number;
}

export interface HeaderConfig {
  enabled: boolean;
  contentHtml: string;
  align: "left" | "center" | "right";
  logoDataUrl: string | null;
  documentTitleText: string;
  courtOrOrgName: string;
  differentFirstPage: boolean;
  differentOddEven: boolean;
  firstPageHtml: string;
  evenPageHtml: string;
  heightPx: number;
}

export interface FooterConfig {
  enabled: boolean;
  contentHtml: string;
  align: "left" | "center" | "right";
  documentReference: string;
  dateText: string;
  showPageNumber: boolean;
  pageNumberPosition: "top" | "bottom";
  pageNumberAlign: "left" | "center" | "right";
  pageNumberFormat: PageNumberFormat;
  startNumber: number;
  hideFirstPageNumber: boolean;
  differentFirstPage: boolean;
  differentOddEven: boolean;
  firstPageHtml: string;
  evenPageHtml: string;
  heightPx: number;
}

export interface LegalDocumentSummary {
  id: string;
  userId: string;
  caseId: string | null;
  caseTitle: string | null;
  title: string;
  documentType: string;
  language: "en" | "hi" | "bilingual";
  preview: string;
  pageCount: number;
  autosaveEnabled: boolean;
  version: number;
  lastSavedStatus: string;
  accessRole: string;
  createdAt: string;
  updatedAt: string;
  lastOpenedAt: string | null;
}

export interface LegalDocumentRecord extends LegalDocumentSummary {
  content: string;
  contentHtml: string | null;
  editorJson: Record<string, unknown> | null;
  pageSettings: PageSettings;
  headerConfig: HeaderConfig;
  footerConfig: FooterConfig;
}

export interface LegalDocumentPage {
  items: LegalDocumentSummary[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

export const DEFAULT_PAGE_SETTINGS: PageSettings = {
  size: "A4",
  widthMm: 210,
  heightMm: 297,
  orientation: "portrait",
  marginPreset: "normal",
  marginsMm: { top: 25.4, bottom: 25.4, left: 25.4, right: 25.4 },
  background: "#ffffff",
  border: { enabled: false, color: "#cbd5e1", widthPx: 1, style: "solid" },
  pageGapPx: 28,
};

export const DEFAULT_HEADER_CONFIG: HeaderConfig = {
  enabled: false,
  contentHtml: "",
  align: "center",
  logoDataUrl: null,
  documentTitleText: "",
  courtOrOrgName: "",
  differentFirstPage: false,
  differentOddEven: false,
  firstPageHtml: "",
  evenPageHtml: "",
  heightPx: 48,
};

export const DEFAULT_FOOTER_CONFIG: FooterConfig = {
  enabled: true,
  contentHtml: "",
  align: "right",
  documentReference: "",
  dateText: "",
  showPageNumber: true,
  pageNumberPosition: "bottom",
  pageNumberAlign: "right",
  pageNumberFormat: "decimal",
  startNumber: 1,
  hideFirstPageNumber: false,
  differentFirstPage: false,
  differentOddEven: false,
  firstPageHtml: "",
  evenPageHtml: "",
  heightPx: 44,
};

export const DOCUMENT_TYPE_LABELS: Record<string, string> = {
  blank: "Blank Document",
  bail: "Regular Bail Application",
  anticipatory_bail: "Anticipatory Bail",
  quashing: "Quashing Petition",
  appeal: "Criminal Appeal",
  writ: "Writ Petition",
  civil_suit: "Civil Suit / Plaint",
  legal_notice: "Legal Notice",
  affidavit: "Affidavit",
  contract: "Contract / Agreement",
  memo: "Legal Memorandum",
  petition: "Petition / Application",
};

function mapSummary(raw: any): LegalDocumentSummary {
  return {
    id: String(raw.id),
    userId: String(raw.user_id),
    caseId: raw.case_id ? String(raw.case_id) : null,
    caseTitle: raw.case_title ?? null,
    title: String(raw.title || "Untitled Document"),
    documentType: String(raw.document_type || "blank"),
    language: (raw.language || "en") as "en" | "hi" | "bilingual",
    preview: String(raw.preview || ""),
    pageCount: Number(raw.page_count || 1),
    autosaveEnabled: raw.autosave_enabled !== false,
    version: Number(raw.version || 1),
    lastSavedStatus: String(raw.last_saved_status || "SAVED"),
    accessRole: String(raw.access_role || "OWNER"),
    createdAt: String(raw.created_at),
    updatedAt: String(raw.updated_at),
    lastOpenedAt: raw.last_opened_at ? String(raw.last_opened_at) : null,
  };
}

function mapDetail(raw: any): LegalDocumentRecord {
  return {
    ...mapSummary(raw),
    content: String(raw.content || ""),
    contentHtml: raw.content_html ?? null,
    editorJson: raw.editor_json ?? null,
    pageSettings: { ...DEFAULT_PAGE_SETTINGS, ...(raw.page_settings || {}) },
    headerConfig: { ...DEFAULT_HEADER_CONFIG, ...(raw.header_config || {}) },
    footerConfig: { ...DEFAULT_FOOTER_CONFIG, ...(raw.footer_config || {}) },
  };
}

function mapList(raw: any): LegalDocumentPage {
  return {
    items: Array.isArray(raw?.items) ? raw.items.map(mapSummary) : [],
    total: Number(raw?.total ?? 0),
    page: Number(raw?.page ?? 1),
    pageSize: Number(raw?.page_size ?? 20),
    totalPages: Number(raw?.total_pages ?? 1),
  };
}

export interface ListDocumentsParams {
  q?: string;
  documentType?: string;
  caseId?: string;
  sort?: "recent_modified" | "recent_created" | "recent_opened" | "alphabetical";
  page?: number;
  pageSize?: number;
  signal?: AbortSignal;
}

export const legalEditorApi = {
  async createDocument(payload: {
    title: string;
    documentType?: string;
    language?: "en" | "hi" | "bilingual";
    caseId?: string | null;
    content?: string;
    contentHtml?: string | null;
    editorJson?: Record<string, unknown> | null;
    autosaveEnabled?: boolean;
  }): Promise<LegalDocumentRecord> {
    const data = await request<any>("/editor/documents", {
      method: "POST",
      raw: true,
      body: {
        title: payload.title,
        document_type: payload.documentType ?? "blank",
        language: payload.language ?? "en",
        case_id: payload.caseId || null,
        content: payload.content ?? "",
        content_html: payload.contentHtml ?? null,
        editor_json: payload.editorJson ?? null,
        autosave_enabled: payload.autosaveEnabled ?? true,
      },
    });
    return mapDetail(data);
  },

  async listDocuments(params: ListDocumentsParams = {}): Promise<LegalDocumentPage> {
    const path = withQuery("/editor/documents", {
      q: params.q,
      document_type: params.documentType,
      case_id: params.caseId,
      sort: params.sort,
      page: params.page,
      page_size: params.pageSize,
    });
    const data = await request<any>(path, { raw: true, signal: params.signal });
    return mapList(data);
  },

  async listRecentDocuments(params: ListDocumentsParams = {}): Promise<LegalDocumentPage> {
    const path = withQuery("/editor/documents/recent", {
      q: params.q,
      document_type: params.documentType,
      case_id: params.caseId,
      sort: params.sort,
      page: params.page,
      page_size: params.pageSize ?? 12,
    });
    const data = await request<any>(path, { raw: true, signal: params.signal });
    return mapList(data);
  },

  async getDocument(documentId: string, options: { touch?: boolean; signal?: AbortSignal } = {}): Promise<LegalDocumentRecord> {
    const path = withQuery(`/editor/documents/${encodeURIComponent(documentId)}`, {
      touch: options.touch ?? true,
    });
    const data = await request<any>(path, { raw: true, signal: options.signal });
    return mapDetail(data);
  },

  async updateDocument(
    documentId: string,
    payload: {
      title?: string;
      documentType?: string;
      language?: "en" | "hi" | "bilingual";
      caseId?: string | null;
      clearCase?: boolean;
      pageSettings?: PageSettings;
      headerConfig?: HeaderConfig;
      footerConfig?: FooterConfig;
      autosaveEnabled?: boolean;
      expectedVersion?: number;
    }
  ): Promise<LegalDocumentRecord> {
    const data = await request<any>(`/editor/documents/${encodeURIComponent(documentId)}`, {
      method: "PATCH",
      raw: true,
      body: {
        title: payload.title,
        document_type: payload.documentType,
        language: payload.language,
        case_id: payload.caseId,
        clear_case: payload.clearCase ?? false,
        page_settings: payload.pageSettings,
        header_config: payload.headerConfig,
        footer_config: payload.footerConfig,
        autosave_enabled: payload.autosaveEnabled,
        expected_version: payload.expectedVersion,
      },
    });
    return mapDetail(data);
  },

  async saveDocument(
    documentId: string,
    payload: {
      title?: string;
      documentType?: string;
      language?: "en" | "hi" | "bilingual";
      content: string;
      contentHtml: string;
      editorJson: Record<string, unknown>;
      pageSettings: PageSettings;
      headerConfig: HeaderConfig;
      footerConfig: FooterConfig;
      pageCount: number;
      autosaveEnabled: boolean;
      expectedVersion?: number;
      forceOverwrite?: boolean;
    },
    signal?: AbortSignal
  ): Promise<LegalDocumentRecord> {
    const data = await request<any>(`/editor/documents/${encodeURIComponent(documentId)}/save`, {
      method: "POST",
      raw: true,
      signal,
      body: {
        title: payload.title,
        document_type: payload.documentType,
        language: payload.language,
        content: payload.content,
        content_html: payload.contentHtml,
        editor_json: payload.editorJson,
        page_settings: payload.pageSettings,
        header_config: payload.headerConfig,
        footer_config: payload.footerConfig,
        page_count: payload.pageCount,
        autosave_enabled: payload.autosaveEnabled,
        expected_version: payload.expectedVersion,
        force_overwrite: payload.forceOverwrite ?? false,
      },
    });
    return mapDetail(data);
  },

  async duplicateDocument(documentId: string, title?: string): Promise<LegalDocumentRecord> {
    const data = await request<any>(`/editor/documents/${encodeURIComponent(documentId)}/duplicate`, {
      method: "POST",
      raw: true,
      body: title ? { title } : {},
    });
    return mapDetail(data);
  },

  async deleteDocument(documentId: string): Promise<void> {
    await request(`/editor/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
      raw: true,
    });
  },

  async uploadImageAsset(file: File): Promise<{ assetId: string; mimeType: string; width: number; height: number; dataUrl: string }> {
    const form = new FormData();
    form.append("file", file);
    const data = await request<any>("/editor/assets", {
      method: "POST",
      raw: true,
      body: form,
    });
    return {
      assetId: String(data.asset_id),
      mimeType: String(data.mime_type),
      width: Number(data.width),
      height: Number(data.height),
      dataUrl: String(data.data_url),
    };
  },

  async exportDocument(
    documentId: string,
    format: "docx" | "pdf" | "html" | "txt",
    includeAuthoritiesIndex = false
  ): Promise<{ blob: Blob; filename: string; warnings: string[] }> {
    const execute = async (token: string | null) =>
      fetch(`${BASE_URL}/editor/documents/${encodeURIComponent(documentId)}/export`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          format,
          include_authorities_index: includeAuthoritiesIndex,
        }),
      });

    let response = await execute(tokenStorage.get());
    if (response.status === 401 && readCookie("csrf_token")) {
      const refreshed = await requestRefresh();
      if (refreshed) response = await execute(refreshed);
    }

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new ApiError(errData.detail || `Export failed (${response.status})`, { status: response.status });
    }

    const disposition = response.headers.get("content-disposition") || "";
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : `legal-document.${format}`;

    let warnings: string[] = [];
    const warningsHeader = response.headers.get("x-export-warnings");
    if (warningsHeader) {
      try {
        const parsed = JSON.parse(warningsHeader);
        if (Array.isArray(parsed)) warnings = parsed.map(String);
      } catch {
        // ignore header parse issue
      }
    }

    const blob = await response.blob();
    return { blob, filename, warnings };
  },

  async aiTransform(payload: {
    selectedText: string;
    transformType: string;
    language: "en" | "hi";
    draftType?: string;
    caseId?: string | null;
    fullDocumentText?: string;
  }): Promise<string> {
    const data = await request<any>("/editor/ai/transform", {
      method: "POST",
      raw: true,
      body: {
        selected_text: payload.selectedText,
        transform_type: payload.transformType,
        language: payload.language,
        draft_type: payload.draftType || "blank",
        case_id: payload.caseId || null,
        full_document_text: payload.fullDocumentText,
      },
    });
    return String(data.transformed_text || "");
  },

  async verifyCitations(payload: {
    draftText: string;
    language: "en" | "hi";
    caseId?: string | null;
  }): Promise<any> {
    return request<any>("/editor/ai/verify-citations", {
      method: "POST",
      raw: true,
      body: {
        draft_text: payload.draftText,
        language: payload.language,
        case_id: payload.caseId || null,
      },
    });
  },
};

/* ------------------------------------------------------------------ */
/* Offline / interruption local recovery snapshots                    */
/* ------------------------------------------------------------------ */

export interface RecoverySnapshot {
  documentId: string;
  title: string;
  content: string;
  contentHtml: string;
  editorJson: Record<string, unknown>;
  pageSettings: PageSettings;
  headerConfig: HeaderConfig;
  footerConfig: FooterConfig;
  baseVersion: number;
  savedAt: string;
}

const RECOVERY_PREFIX = "legalcase:editor:recovery:";

export function saveRecoverySnapshot(snapshot: RecoverySnapshot): void {
  try {
    window.localStorage.setItem(`${RECOVERY_PREFIX}${snapshot.documentId}`, JSON.stringify(snapshot));
  } catch {
    // localStorage quota exceeded or disabled
  }
}

export function loadRecoverySnapshot(documentId: string): RecoverySnapshot | null {
  try {
    const raw = window.localStorage.getItem(`${RECOVERY_PREFIX}${documentId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as RecoverySnapshot;
    if (!parsed || parsed.documentId !== documentId) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function clearRecoverySnapshot(documentId: string): void {
  try {
    window.localStorage.removeItem(`${RECOVERY_PREFIX}${documentId}`);
  } catch {
    // ignore
  }
}
