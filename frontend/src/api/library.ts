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
  copyright_license?: string | null;
  verification_status: string;
  completeness_status: string;
  excerpt?: string;
  full_text?: string | null;
  metadata?: OpenLawMetadata;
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
  const token =
    typeof window !== "undefined"
      ? window.localStorage.getItem("access_token") || window.localStorage.getItem("token")
      : null;
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  };
}

export async function searchOpenLawCatalog(
  query: string,
  options?: {
    category?: string;
    court?: string;
    year?: number;
    limit?: number;
    offset?: number;
  }
): Promise<{ total: number; items: LegalCatalogItem[] }> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (options?.category && options.category !== "all") params.set("category", options.category);
  if (options?.court) params.set("court", options.court);
  if (options?.year) params.set("year", String(options.year));
  params.set("limit", String(options?.limit ?? 24));
  params.set("offset", String(options?.offset ?? 0));

  const res = await fetch(`${API_BASE}/api/v1/library/content/open-law/search?${params.toString()}`, {
    headers: authHeaders({ Accept: "application/json" }),
  });
  if (!res.ok) {
    throw new Error(`Open India Law search failed (${res.status})`);
  }
  const data = await res.json();
  const items: LegalCatalogItem[] = (data.items || []).map((item: LegalCatalogItem) => ({
    ...item,
    neutral_citation: item.neutral_citation ?? item.citation_or_number ?? null,
  }));
  return { total: data.total ?? items.length, items };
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