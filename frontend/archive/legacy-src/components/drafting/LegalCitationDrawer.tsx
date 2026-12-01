import { useState, useMemo, useEffect } from "react";
import {
  BookMarked,
  BookOpen,
  Check,
  ExternalLink,
  Plus,
  Scale,
  Search,
  X,
} from "lucide-react";
interface LegalCitationDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onInsertText: (text: string) => void;
}

interface LegalCatalogRecord {
  doc_id: string;
  title: string;
  citation_or_number?: string | null;
  court_or_authority?: string | null;
  source_url?: string | null;
  excerpt?: string;
  full_text?: string | null;
  metadata?: { section_number?: string; section_title?: string };
}

interface ActRecord {
  id: string;
  title: string;
  source_url?: string | null;
}

interface ActSection {
  id: string;
  sectionNumber: string;
  titleEn: string;
  textEn: string;
  actTitle: string;
  actSourceUrl?: string | null;
}

const API_BASE = (import.meta as { env?: Record<string, string> }).env?.VITE_API_URL || "";
const authHeaders = () => {
  const token = window.localStorage.getItem("access_token") || window.localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
};

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { headers: authHeaders() });
  if (!response.ok) throw new Error(`Library request failed (${response.status})`);
  return response.json();
}

export function LegalCitationDrawer({
  isOpen,
  onClose,
  onInsertText,
}: LegalCitationDrawerProps) {
  const [activeTab, setActiveTab] = useState<"statutes" | "precedents">("statutes");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedActId, setSelectedActId] = useState("");
  const [insertedId, setInsertedId] = useState<string | null>(null);
  const [acts, setActs] = useState<ActRecord[]>([]);
  const [sections, setSections] = useState<ActSection[]>([]);
  const [precedents, setPrecedents] = useState<LegalCatalogRecord[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);

  const selectedAct = useMemo(
    () => acts.find((act) => act.id === selectedActId),
    [acts, selectedActId]
  );

  useEffect(() => {
    if (!isOpen) return;
    fetchJson<ActRecord[]>("/api/v1/library/content/acts")
      .then((items) => {
        setActs(items);
        setSelectedActId((current) => current || items[0]?.id || "");
        setApiError(null);
      })
      .catch((error: Error) => setApiError(error.message));
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !selectedActId) return;
    fetchJson<{ title: string; sections: Array<{ number: string; title: string; text: string; source_url?: string }> }>(
      `/api/v1/library/content/acts/${encodeURIComponent(selectedActId)}`
    )
      .then((act) => {
        setSections(act.sections.map((section) => ({
          id: `${selectedActId}:${section.number}`,
          sectionNumber: `Section ${section.number}`,
          titleEn: section.title || "",
          textEn: section.text || "",
          actTitle: act.title,
          actSourceUrl: section.source_url,
        })));
        setApiError(null);
      })
      .catch((error: Error) => setApiError(error.message));
  }, [isOpen, selectedActId]);

  useEffect(() => {
    if (!isOpen || activeTab !== "precedents") return;
    const query = new URLSearchParams({ limit: "50" });
    if (searchQuery.trim()) query.set("q", searchQuery.trim());
    Promise.all(["supreme_court", "high_courts"].map((category) =>
      fetchJson<{ items: LegalCatalogRecord[] }>(
        `/api/v1/library/content/open-law/search?${new URLSearchParams({ ...Object.fromEntries(query), category })}`
      )
    ))
      .then((pages) => {
        setPrecedents(pages.flatMap((page) => page.items));
        setApiError(null);
      })
      .catch((error: Error) => setApiError(error.message));
  }, [activeTab, isOpen, searchQuery]);

  const filteredSections = useMemo(() => {
    if (!searchQuery.trim()) return sections;
    const q = searchQuery.toLowerCase();
    return sections.filter(
      (s) =>
        s.sectionNumber.toLowerCase().includes(q) ||
        s.titleEn.toLowerCase().includes(q) ||
        s.textEn.toLowerCase().includes(q)
    );
  }, [sections, searchQuery]);

  const filteredPrecedents = useMemo(() => {
    if (!searchQuery.trim()) return precedents;
    const q = searchQuery.toLowerCase();
    return precedents.filter(
      (p) =>
        p.title.toLowerCase().includes(q) ||
        (p.citation_or_number && p.citation_or_number.toLowerCase().includes(q)) ||
        (p.excerpt && p.excerpt.toLowerCase().includes(q))
    );
  }, [precedents, searchQuery]);

  const handleInsertSection = (section: any) => {
    const textToInsert = `\n\n[Statutory Reference: ${section.sectionNumber}, ${section.actTitle} - "${section.titleEn}"]\n"${section.textEn}"\n${section.actSourceUrl ? `[Official Record: ${section.actSourceUrl}]\n` : ""}`;
    onInsertText(textToInsert);
    setInsertedId(section.id);
    setTimeout(() => setInsertedId(null), 1800);
  };

  const handleInsertFootnote = (section: any) => {
    const footnote = `\n[Footnote: ${section.sectionNumber}, ${section.actTitle} (${section.actSourceUrl ? `Official Record: ${section.actSourceUrl}` : "Official Gazette"})]`;
    onInsertText(footnote);
    setInsertedId(`fn_${section.id}`);
    setTimeout(() => setInsertedId(null), 1800);
  };

  const handleInsertPrecedent = (precedent: any) => {
    const textToInsert = `\n\n${precedent.title}${precedent.citation_or_number ? `, ${precedent.citation_or_number}` : ""}${precedent.court_or_authority ? ` (${precedent.court_or_authority})` : ""}\n${precedent.excerpt || precedent.full_text || ""}\n${precedent.source_url ? `[Official Court Record: ${precedent.source_url}]\n` : ""}`;
    onInsertText(textToInsert);
    setInsertedId(precedent.doc_id);
    setTimeout(() => setInsertedId(null), 1800);
  };

  if (!isOpen) return null;

  return (
    <aside
      className="fixed inset-y-0 right-0 z-40 w-96 max-w-[92vw] bg-surface border-l border-line shadow-2xl flex flex-col animate-in slide-in-from-right duration-200"
      aria-label="Legal Research and Citation Drawer"
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-line bg-paper/60">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-navy" />
          <h3 className="font-serif font-bold text-sm text-ink">
            Legal Library & Citations
          </h3>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded text-muted hover:text-ink hover:bg-navy/5"
          title="Close Research Drawer"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-line bg-paper text-xs">
        <button
          type="button"
          onClick={() => setActiveTab("statutes")}
          className={`flex-1 py-2 font-medium border-b-2 text-center transition-colors ${
            activeTab === "statutes"
              ? "border-navy text-navy bg-surface font-semibold"
              : "border-transparent text-muted hover:text-ink"
          }`}
        >
          Statutes & Bare Acts
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("precedents")}
          className={`flex-1 py-2 font-medium border-b-2 text-center transition-colors ${
            activeTab === "precedents"
              ? "border-navy text-navy bg-surface font-semibold"
              : "border-transparent text-muted hover:text-ink"
          }`}
        >
          Landmark Precedents
        </button>
      </div>

      {/* Search Input */}
      <div className="p-3 border-b border-line bg-paper/40">
        <div className="relative">
          <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={
              activeTab === "statutes"
                ? "Search Bare Acts or provisions..."
                : "Search precedents by case, citation, or ratio..."
            }
            className="w-full pl-8 pr-3 py-1.5 text-xs bg-surface border border-line rounded focus:outline-none focus:ring-1 focus:ring-navy"
          />
        </div>

        {activeTab === "statutes" && (
          <div className="mt-2 flex gap-1.5 overflow-x-auto pb-1 text-[11px] scrollbar-thin">
            {acts.map((act) => (
              <button
                key={act.id}
                type="button"
                onClick={() => setSelectedActId(act.id)}
                className={`px-2 py-0.5 rounded whitespace-nowrap border transition-colors ${
                  selectedActId === act.id
                    ? "bg-navy text-ivory border-navy font-semibold"
                    : "bg-surface border-line text-muted hover:text-ink"
                }`}
              >
                {act.title}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Content List */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {apiError && (
          <p role="alert" className="text-xs text-red-700 bg-red-50 border border-red-200 rounded p-2">
            {apiError}
          </p>
        )}
        {activeTab === "statutes" ? (
          filteredSections.length === 0 ? (
            <p className="text-xs text-muted text-center py-6">
              No verified statutory text is available{searchQuery ? ` for "${searchQuery}"` : ""}.
            </p>
          ) : (
            filteredSections.map((sec) => (
              <div
                key={sec.id}
                className="p-2.5 bg-paper/50 border border-line rounded hover:border-navy/30 transition-all text-xs space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="font-semibold text-ink text-[12.5px]">
                      {sec.sectionNumber}: {sec.titleEn}
                    </h4>
                    <p className="text-[10.5px] text-muted">{sec.actTitle}</p>
                  </div>
                  {sec.actSourceUrl && (
                    <a
                      href={sec.actSourceUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-navy hover:underline inline-flex items-center gap-0.5 text-[10px]"
                      title="View Official India Code Record"
                    >
                      <span>Official Record</span>
                      <ExternalLink className="h-2.5 w-2.5" />
                    </a>
                  )}
                </div>

                <p className="text-muted leading-relaxed line-clamp-3 text-[11px] font-serif bg-surface p-1.5 rounded border border-line/60">
                  {sec.textEn}
                </p>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleInsertSection(sec)}
                    className="flex-1 inline-flex items-center justify-center gap-1 py-1 px-2 rounded bg-navy text-ivory text-[11px] font-medium hover:bg-navy/90 transition-colors"
                  >
                    {insertedId === sec.id ? (
                      <>
                        <Check className="h-3 w-3" />
                        <span>Inserted</span>
                      </>
                    ) : (
                      <>
                        <Plus className="h-3 w-3" />
                        <span>Insert Section into Pleading</span>
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleInsertFootnote(sec)}
                    className="py-1 px-2 rounded border border-line text-muted hover:text-ink text-[10.5px]"
                    title="Add as citation footnote"
                  >
                    Footnote
                  </button>
                </div>
              </div>
            ))
          )
        ) : (
          filteredPrecedents.length === 0 ? (
            <p className="text-xs text-muted text-center py-6">
              No precedents matching "{searchQuery}"
            </p>
          ) : (
            filteredPrecedents.map((prec) => (
              <div
                key={prec.doc_id}
                className="p-2.5 bg-paper/50 border border-line rounded hover:border-navy/30 transition-all text-xs space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="font-serif font-bold text-ink text-[12.5px]">
                      {prec.title}
                    </h4>
                    <p className="text-[10.5px] text-muted">
                      {prec.citation_or_number} {prec.court_or_authority && `· ${prec.court_or_authority}`}
                    </p>
                  </div>
                  {prec.source_url && (
                    <a
                      href={prec.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-navy hover:underline inline-flex items-center gap-0.5 text-[10px]"
                      title="View Official Court Record (SCI e-SCR)"
                    >
                      <span>Official Record</span>
                      <ExternalLink className="h-2.5 w-2.5" />
                    </a>
                  )}
                </div>

                <div className="bg-surface p-1.5 rounded border border-line/60">
                  <p className="text-[10.5px] font-semibold text-ink">
                    Source text:
                  </p>
                  <p className="text-muted leading-relaxed line-clamp-3 text-[11px] font-serif">
                    {prec.excerpt || prec.full_text}
                  </p>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => handleInsertPrecedent(prec)}
                    className="w-full inline-flex items-center justify-center gap-1 py-1 px-2 rounded bg-navy text-ivory text-[11px] font-medium hover:bg-navy/90 transition-colors"
                  >
                    {insertedId === prec.doc_id ? (
                      <>
                        <Check className="h-3 w-3" />
                        <span>Precedent Inserted</span>
                      </>
                    ) : (
                      <>
                        <Scale className="h-3 w-3" />
                        <span>Insert Citation and Source Text</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            ))
          )
        )}
      </div>
    </aside>
  );
}
