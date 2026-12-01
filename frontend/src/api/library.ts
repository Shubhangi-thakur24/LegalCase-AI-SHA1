import { tokenStorage } from "@/services/tokenStorage";

export interface OpenLawMetadata {
  license?: string;
  attribution?: string;
  content_mode?: "FULL_TEXT" | "METADATA_ONLY";
  act_id?: string | null;
  chapter?: string | null;
  section_number?: string | null;
  section_title?: string | null;
  judges?: string[];
  acts_referenced?: string[];
  cases_cited?: string[];
  pdf_url?: string | null;
  mirror_url?: string | null;
  section_type?: string | null;
  section_priority?: number | null;
  forum?: string | null;
  bench?: string | null;
  case_number?: string | null;
  decision_date?: string | null;
  source_provider?: string | null;
  cnr?: string | null;
  act_key?: string | null;
}

export interface LegalCatalogItem {
  doc_id: string;
  title: string;
  category: string;
  sub_category?: string | null;
  court_or_authority?: string | null;
  citation_or_number?: string | null;
  neutral_citation?: string | null;
  publication_date?: string | null;
  source_url?: string | null;
  official_reference_url?: string | null;
  copyright_license?: string | null;
  verification_status: string;
  completeness_status: string;
  source_classification?: string | null;
  retrieval_status?: string | null;
  availability_message?: string | null;
  has_readable_document?: boolean;
  has_original_file?: boolean;
  mime_type?: string | null;
  page_count?: number | null;
  excerpt?: string;
  full_text?: string | null;
  metadata?: OpenLawMetadata;
}

export interface PersonalLibraryUpload {
  id: string;
  doc_id: string;
  title: string;
  category: "research_paper" | "book" | "case";
  filename: string;
  mime_type: string;
  file_size: number;
  page_count?: number | null;
  truncated?: boolean;
  created_at?: string | null;
  excerpt: string;
  full_text?: string;
  completeness_status?: string;
  verification_status?: string;
}

export async function fetchPersonalLibraryUploads(): Promise<PersonalLibraryUpload[]> {
  const res = await fetch(`${API_BASE}/api/v1/library/uploads`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(`Could not load My Library (${res.status}).`);
  return res.json();
}

export async function uploadPersonalLibraryDocument(
  file: File,
  category: PersonalLibraryUpload["category"],
  title: string,
): Promise<PersonalLibraryUpload> {
  const form = new FormData();
  form.append("file", file);
  form.append("category", category);
  if (title.trim()) form.append("title", title.trim());
  const res = await fetch(`${API_BASE}/api/v1/library/uploads`, {
    method: "POST",
    credentials: "include",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not upload document (${res.status}).`);
  }
  return res.json();
}

export async function fetchPersonalLibraryUpload(id: string): Promise<PersonalLibraryUpload> {
  const res = await fetch(`${API_BASE}/api/v1/library/uploads/${encodeURIComponent(id)}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(`Could not open document (${res.status}).`);
  return res.json();
}

export interface VerifiedStatuteSection {
  actId: string;
  actTitle: string;
  sectionNumber: string;
  sectionTitle: string;
  text: string;
  sourceUrl: string;
  corpus: string;
  verificationStatus: string;
}

export async function fetchVerifiedStatuteSection(actId: string, section: string): Promise<VerifiedStatuteSection> {
  const res = await fetch(`${API_BASE}/api/v1/library/content/acts/${encodeURIComponent(actId)}/sections/${encodeURIComponent(section)}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(res.status === 404 ? "This verified statute section is not available in the library." : `Could not load statute section (${res.status}).`);
  return res.json();
}

export interface LibraryHighlightItem {
  id: string;
  doc_id: string;
  color: "yellow" | "green" | "pink" | "blue" | string;
  selected_text: string;
  anchor?: Record<string, unknown> | null;
  page?: number | null;
  paragraph?: number | null;
  created_at?: string;
}

export interface LibraryNoteItem {
  id: string;
  doc_id: string;
  highlight_id?: string | null;
  title?: string | null;
  content: string;
  selected_text?: string | null;
  tags?: string[] | null;
  created_at?: string;
  updated_at?: string;
}

export interface UploadedNoteImage {
  url: string;
  filename: string;
  width: number;
  height: number;
  size_bytes: number;
  markdown: string;
}

const API_BASE = (import.meta as { env?: Record<string, string> }).env?.VITE_API_URL || "";

function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = tokenStorage.get();
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  };
}

export async function searchOpenLawCatalog(
  query: string,
  options?: {
    category?: string;
    subject?: string;
    source?: "all" | "open_india_law" | "ijfmr" | "ecourtsindia";
    court?: string;
    year?: number;
    limit?: number;
    offset?: number;
    signal?: AbortSignal;
  }
): Promise<{ total: number; items: LegalCatalogItem[]; warnings: string[] }> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (options?.category && options.category !== "all") params.set("category", options.category);
  if (options?.subject?.trim()) params.set("subject", options.subject.trim());
  if (options?.source && options.source !== "all") params.set("source", options.source);
  if (options?.court) params.set("court", options.court);
  if (options?.year) params.set("year", String(options.year));
  params.set("limit", String(options?.limit ?? 24));
  params.set("offset", String(options?.offset ?? 0));

  const res = await fetch(`${API_BASE}/api/v1/library/content/open-law/search?${params.toString()}`, {
    headers: authHeaders({ Accept: "application/json" }),
    signal: options?.signal,
  });
  if (!res.ok) {
    throw new Error(`Open India Law search failed (${res.status})`);
  }
  const data = await res.json();
  const items: LegalCatalogItem[] = (data.items || []).map((item: LegalCatalogItem) => ({
    ...item,
    neutral_citation: item.neutral_citation ?? item.citation_or_number ?? null,
  }));
  return { total: data.total ?? items.length, items, warnings: data.warnings ?? [] };
}

export async function fetchDocumentHighlights(docId: string): Promise<LibraryHighlightItem[]> {
  const res = await fetch(
    `${API_BASE}/api/v1/library/highlights?doc_id=${encodeURIComponent(docId)}`,
    { headers: authHeaders({ Accept: "application/json" }) }
  );
  if (!res.ok) return [];
  return res.json();
}

export async function createDocumentHighlight(payload: {
  doc_id: string;
  color: string;
  selected_text: string;
  anchor?: Record<string, unknown>;
}): Promise<LibraryHighlightItem> {
  const res = await fetch(`${API_BASE}/api/v1/library/highlights`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Failed to save highlight (${res.status})`);
  }
  return res.json();
}

export async function fetchDocumentNotes(docId: string): Promise<LibraryNoteItem[]> {
  const res = await fetch(
    `${API_BASE}/api/v1/library/notes?doc_id=${encodeURIComponent(docId)}`,
    { headers: authHeaders({ Accept: "application/json" }) }
  );
  if (!res.ok) return [];
  return res.json();
}

export async function createDocumentNote(payload: {
  doc_id: string;
  highlight_id?: string | null;
  title?: string;
  content: string;
  selected_text?: string | null;
  tags?: string[];
}): Promise<LibraryNoteItem> {
  const res = await fetch(`${API_BASE}/api/v1/library/notes`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Failed to save note (${res.status})`);
  }
  return res.json();
}

export async function uploadLibraryNoteImage(file: File): Promise<UploadedNoteImage> {
  const form = new FormData();
  form.append("file", file);

  const res = await fetch(`${API_BASE}/api/v1/library/notes/upload-image`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) {
    throw new Error(`Image upload failed (${res.status})`);
  }
  return res.json();
}

export async function fetchDraftTemplates(
  query = "",
  category?: string
): Promise<{ total: number; items: LegalCatalogItem[] }> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (category && category !== "all" && category !== "draft_templates") {
    params.set("category", category);
  }
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/api/v1/library/content/templates${qs ? `?${qs}` : ""}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(`Template library error (${res.status})`);
  return res.json();
}

export async function fetchECourtsCaseDetail(cnr: string): Promise<LegalCatalogItem> {
  const res = await fetch(`${API_BASE}/api/v1/library/content/ecourts/case/${encodeURIComponent(cnr)}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(`Could not load eCourts case (${res.status})`);
  return res.json();
}

export async function fetchECourtsActSection(key: string, number: string): Promise<{ full_text: string; source_url?: string | null }> {
  const res = await fetch(`${API_BASE}/api/v1/library/content/ecourts/act/${encodeURIComponent(key)}/section/${encodeURIComponent(number)}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(`Could not load statutory section (${res.status})`);
  return res.json();
}

export interface IntegratedLibraryDocument {
  doc_id: string;
  title: string;
  category: string;
  court?: string | null;
  citation?: string | null;
  case_number?: string | null;
  judgment_date?: string | null;
  bench?: string | null;
  source_domain?: string | null;
  original_url?: string | null;
  resolved_document_url?: string | null;
  source_classification: string;
  retrieval_status: string;
  availability_message?: string | null;
  verification_status?: string | null;
  completeness_status?: string | null;
  mime_type?: string | null;
  page_count?: number | null;
  language?: string | null;
  full_text: string;
  pages_text: Array<{ page_number: number; text: string; method?: string }>;
  provisions?: string[];
  extraction_method?: string | null;
  ocr_used?: boolean;
  truncated?: boolean;
  has_readable_document: boolean;
  has_original_file: boolean;
  file_url?: string | null;
  reader_url?: string | null;
  saved_to_library: boolean;
  saved_at?: string | null;
  excerpt?: string | null;
  processing_errors?: string[];
}

export interface DocumentAskResponse {
  doc_id: string;
  title?: string;
  citation?: string | null;
  source_url?: string | null;
  grounded: boolean;
  retrieval_status: string;
  answer: string;
  citations: Array<{
    document: string;
    doc_id: string;
    page_number: number;
    passage: string;
    method: string;
    citation_link?: string | null;
  }>;
  graph_context?: string[];
}

export async function fetchIntegratedLibraryDocument(docId: string): Promise<IntegratedLibraryDocument> {
  const res = await fetch(`${API_BASE}/api/v1/library/documents/${encodeURIComponent(docId)}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) throw new Error(`Could not load document (${res.status}).`);
  return res.json();
}

export async function resolveLegalDocumentUrl(url: string, title?: string): Promise<IntegratedLibraryDocument> {
  const res = await fetch(`${API_BASE}/api/v1/library/documents/resolve`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json", Accept: "application/json" }),
    body: JSON.stringify({ url, title }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not resolve document (${res.status}).`);
  }
  return res.json();
}

export async function saveDocumentToLegalLibrary(
  docId: string,
  payload?: { notes?: string; category?: string }
): Promise<{ saved: boolean; doc_id: string; bookmark_id: string; title: string; reader_url: string }> {
  const res = await fetch(`${API_BASE}/api/v1/library/documents/${encodeURIComponent(docId)}/save`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json", Accept: "application/json" }),
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not save to Legal Library (${res.status}).`);
  }
  return res.json();
}

export async function fetchSavedLibraryDocuments(): Promise<IntegratedLibraryDocument[]> {
  const res = await fetch(`${API_BASE}/api/v1/library/saved`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) return [];
  return res.json();
}

export async function askLibraryDocumentQuestion(
  docId: string,
  question: string,
  language = "en"
): Promise<DocumentAskResponse> {
  const res = await fetch(`${API_BASE}/api/v1/library/documents/${encodeURIComponent(docId)}/ask`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json", Accept: "application/json" }),
    body: JSON.stringify({ question, language }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Document Q&A failed (${res.status}).`);
  }
  return res.json();
}

export async function summarizeLibraryDocument(
  docId: string,
  language = "en"
): Promise<{ doc_id: string; title: string; retrieval_status: string; summary: string }> {
  const res = await fetch(`${API_BASE}/api/v1/library/documents/${encodeURIComponent(docId)}/summarize`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json", Accept: "application/json" }),
    body: JSON.stringify({ language }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Summarization failed (${res.status}).`);
  }
  return res.json();
}

export async function fetchLibraryDocumentFileBlob(fileUrl: string): Promise<{ blob: Blob; contentType: string }> {
  const url = fileUrl.startsWith("http") ? fileUrl : `${API_BASE}${fileUrl}`;
  const res = await fetch(url, { headers: authHeaders(), credentials: "include" });
  if (!res.ok) throw new Error(`Could not fetch original file (${res.status}).`);
  const contentType = res.headers.get("content-type") || "application/octet-stream";
  return { blob: await res.blob(), contentType };
}

export async function addDocumentToCase(
  docId: string,
  caseId: string
): Promise<{
  added: boolean;
  duplicate: boolean;
  document_id: string;
  case_id: string;
  title: string;
  chunks_indexed?: number;
}> {
  const res = await fetch(`${API_BASE}/api/v1/library/documents/${encodeURIComponent(docId)}/add-to-case`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json", Accept: "application/json" }),
    body: JSON.stringify({ case_id: caseId }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not attach document to case (${res.status}).`);
  }
  return res.json();
}
