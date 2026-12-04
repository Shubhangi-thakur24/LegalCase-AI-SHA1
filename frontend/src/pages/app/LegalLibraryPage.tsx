import React, { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpen, FileText, LoaderCircle, UploadCloud } from "lucide-react";
import {
  fetchPersonalLibraryUploads,
  fetchSavedLibraryDocuments,
  type IntegratedLibraryDocument,
  LegalCatalogItem,
  PersonalLibraryUpload,
  resolveLegalDocumentUrl,
  searchOpenLawCatalog,
  uploadPersonalLibraryDocument,
} from "../../api/library";
import { useActiveMatter } from "../../context/ActiveMatterContext";
import { LegalCatalogBrowser } from "../../components/library/LegalCatalogBrowser";
import { IntegratedLegalReaderModal } from "../../components/research/IntegratedLegalReaderModal";

const PAGE_SIZE = 24;

export const LegalLibraryPage: React.FC = () => {
  const { activeCaseId } = useActiveMatter();
  const [params] = useSearchParams();
  const initialQuery = params.get("q") ?? "";
  const initialDocId = params.get("docId");
  const [query, setQuery] = useState<string>(initialQuery);
  const [submittedQuery, setSubmittedQuery] = useState<string>(initialQuery);
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [selectedSource, setSelectedSource] = useState<"all" | "open_india_law" | "ijfmr" | "ecourtsindia">("all");
  const [selectedCourt, setSelectedCourt] = useState<string>("");
  const [subject, setSubject] = useState("");
  const [page, setPage] = useState<number>(1);
  const [total, setTotal] = useState<number>(0);
  const [items, setItems] = useState<LegalCatalogItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [resolvingDocId, setResolvingDocId] = useState<string | null>(null);
  const [integratedDocId, setIntegratedDocId] = useState<string | null>(initialDocId);
  const [section, setSection] = useState<"my_library" | "catalog">(initialQuery ? "catalog" : "my_library");
  const [myUploads, setMyUploads] = useState<PersonalLibraryUpload[]>([]);
  const [savedDocs, setSavedDocs] = useState<IntegratedLibraryDocument[]>([]);
  const [uploadCategory, setUploadCategory] = useState<PersonalLibraryUpload["category"]>("research_paper");
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  const uploadInput = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setQuery(initialQuery);
    setSubmittedQuery(initialQuery);
  }, [initialQuery]);

  const loadCatalog = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const res = await searchOpenLawCatalog(submittedQuery, {
        category: selectedCategory,
        subject,
        source: selectedSource,
        court: selectedCourt || undefined,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
        signal,
      });
      if (signal?.aborted) return;
      setItems(res.items);
      setTotal(res.total);
      setWarnings(res.warnings);
    } catch (cause) {
      if (signal?.aborted) return;
      setItems([]);
      setTotal(0);
      setWarnings([]);
      setError(cause instanceof Error ? cause.message : "The legal library could not be reached.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [submittedQuery, selectedCategory, selectedCourt, selectedSource, subject, page]);

  useEffect(() => {
    if (section !== "catalog") return;
    const controller = new AbortController();
    void loadCatalog(controller.signal);
    return () => controller.abort();
  }, [loadCatalog, section]);

  const loadMyUploads = useCallback(async () => {
    setLibraryError(null);
    try {
      const [uploads, saved] = await Promise.all([
        fetchPersonalLibraryUploads(),
        fetchSavedLibraryDocuments(),
      ]);
      setMyUploads(uploads);
      setSavedDocs(saved);
    } catch (cause) {
      setLibraryError(cause instanceof Error ? cause.message : "My Library could not be loaded.");
    }
  }, []);

  useEffect(() => { void loadMyUploads(); }, [loadMyUploads]);

  const handleUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadError(null);
    try {
      await uploadPersonalLibraryDocument(file, uploadCategory, uploadTitle);
      setUploadTitle("");
      await loadMyUploads();
    } catch (cause) {
      setUploadError(cause instanceof Error ? cause.message : "The document could not be uploaded.");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  const openUploadedDocument = async (upload: PersonalLibraryUpload) => {
    setLibraryError(null);
    setIntegratedDocId(`user-upload:${upload.id}`);
  };

  const handleOpenCatalogItem = async (item: LegalCatalogItem) => {
    if (
      item.source_url
      && (item.doc_id?.startsWith("resolved:pending:")
        || (item.retrieval_status === "DISCOVERED" && !item.doc_id?.startsWith("ecourts:") && !item.doc_id?.startsWith("open_india_law:")))
    ) {
      setResolvingDocId(item.doc_id);
      setError(null);
      try {
        const resolved = await resolveLegalDocumentUrl(item.source_url, item.title);
        setIntegratedDocId(resolved.doc_id);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Could not retrieve original document.");
      } finally {
        setResolvingDocId(null);
      }
      return;
    }
    setIntegratedDocId(item.doc_id);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    if (query === submittedQuery) void loadCatalog();
    else setSubmittedQuery(query);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            My Library
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Upload and read your research papers, books, and case documents, or browse the legal catalog.
          </p>
        </div>
      </div>

      <div className="flex gap-2 border-b border-line pb-3" role="tablist" aria-label="Library sections">
        {([ ["my_library", "My Library"], ["catalog", "Legal Catalog"] ] as const).map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={section === id} onClick={() => setSection(id)}
            className={`rounded-full px-4 py-2 text-sm font-semibold ${section === id ? "bg-courtroom text-ivory" : "border border-line bg-paper text-ink hover:bg-parchment"}`}>
            {label}
          </button>
        ))}
      </div>

      {section === "my_library" ? (
        <section className="space-y-5">
          <div className="rounded-2xl border border-line bg-paper p-5 shadow-sm">
            <div className="flex items-start gap-3">
              <UploadCloud className="mt-1 h-5 w-5 text-brass" />
              <div className="flex-1">
                <h2 className="font-serif text-lg font-semibold text-ink">Add a document to read</h2>
                <p className="mt-1 text-sm text-muted">PDF, DOCX, and TXT files are supported. Your uploads stay private to your account.</p>
                <div className="mt-4 grid gap-3 sm:grid-cols-[180px_1fr_auto]">
                  <select value={uploadCategory} onChange={(event) => setUploadCategory(event.target.value as PersonalLibraryUpload["category"])}
                    className="rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink">
                    <option value="research_paper">Research paper</option>
                    <option value="book">Book</option>
                    <option value="case">Case document</option>
                  </select>
                  <input value={uploadTitle} onChange={(event) => setUploadTitle(event.target.value)} maxLength={500}
                    placeholder="Title (optional)" className="rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink" />
                  <input ref={uploadInput} type="file" accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain" className="sr-only" onChange={handleUpload} />
                  <button type="button" aria-busy={uploading || undefined} data-has-loop-loader={uploading ? "true" : undefined} disabled={uploading} onClick={() => uploadInput.current?.click()}
                    className="btn-primary inline-flex items-center justify-center gap-2 !px-4 !py-2 text-sm disabled:opacity-60">
                    {uploading ? <LoaderCircle className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden /> : <UploadCloud className="h-4 w-4" />}{uploading ? "Adding…" : "Choose and upload"}
                  </button>
                </div>
                {uploadError && <p role="alert" className="mt-3 text-sm text-red-700">{uploadError}</p>}
              </div>
            </div>
          </div>

          {libraryError && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{libraryError}</div>}

          {savedDocs.length > 0 && (
            <div className="space-y-3">
              <h3 className="font-serif text-base font-semibold text-ink">Saved from Legal Research ({savedDocs.length})</h3>
              <div className="grid gap-4 md:grid-cols-2">
                {savedDocs.map((doc) => (
                  <button
                    key={doc.doc_id}
                    type="button"
                    onClick={() => setIntegratedDocId(doc.doc_id)}
                    className="group rounded-2xl border border-line bg-white p-5 text-left shadow-sm transition hover:border-brass hover:shadow-md"
                  >
                    <div className="flex items-start gap-3">
                      <span className="rounded-xl bg-ivory p-3 text-navy"><FileText className="h-5 w-5" /></span>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-[11px] font-semibold uppercase tracking-wide text-walnut">
                            {(doc.source_classification || "UNVERIFIED").replace(/_/g, " ")}
                          </span>
                          <span className="rounded bg-ivory px-1.5 py-0.5 text-[10px] font-semibold text-muted">
                            {(doc.retrieval_status || "VERIFIED").replace(/_/g, " ")}
                          </span>
                        </div>
                        <h4 className="mt-1 line-clamp-2 font-serif text-lg font-semibold text-ink group-hover:text-courtroom">{doc.title}</h4>
                        <p className="mt-1 truncate text-xs text-muted">
                          {[doc.court, doc.citation || doc.case_number, doc.page_count ? `${doc.page_count} pages` : null].filter(Boolean).join(" · ")}
                        </p>
                      </div>
                    </div>
                    {doc.excerpt && <p className="mt-4 line-clamp-3 border-t border-line-soft pt-3 text-sm leading-relaxed text-slate-600">{doc.excerpt}</p>}
                  </button>
                ))}
              </div>
            </div>
          )}

          {myUploads.length ? (
            <div className="grid gap-4 md:grid-cols-2">
              {myUploads.map((upload) => (
                <button key={upload.id} type="button" onClick={() => void openUploadedDocument(upload)}
                  className="group rounded-2xl border border-line bg-white p-5 text-left shadow-sm transition hover:border-brass hover:shadow-md">
                  <div className="flex items-start gap-3">
                    <span className="rounded-xl bg-ivory p-3 text-courtroom"><BookOpen className="h-5 w-5" /></span>
                    <div className="min-w-0 flex-1">
                      <span className="text-[11px] font-semibold uppercase tracking-wide text-walnut">{upload.category.replace(/_/g, " ")}</span>
                      <h3 className="mt-1 line-clamp-2 font-serif text-lg font-semibold text-ink group-hover:text-courtroom">{upload.title}</h3>
                      <p className="mt-1 flex items-center gap-1.5 truncate text-xs text-muted"><FileText className="h-3.5 w-3.5" />{upload.filename}</p>
                      <p className="mt-2 text-xs text-muted">{upload.page_count ? `${upload.page_count} pages · ` : ""}{upload.truncated ? "Text is partial · " : ""}Select to open reader</p>
                    </div>
                  </div>
                  {upload.excerpt && <p className="mt-4 line-clamp-3 border-t border-line-soft pt-3 text-sm leading-relaxed text-slate-600">{upload.excerpt}</p>}
                </button>
              ))}
            </div>
          ) : !libraryError && savedDocs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-line bg-paper p-10 text-center">
              <BookOpen className="mx-auto h-8 w-8 text-brass" />
              <h2 className="mt-3 font-serif text-lg font-semibold text-ink">Your reading library is empty</h2>
              <p className="mt-1 text-sm text-muted">Choose a PDF, DOCX, or text file to add your first paper, book, or case.</p>
            </div>
          ) : null}
        </section>
      ) : (

      <LegalCatalogBrowser
        items={items}
        total={total}
        page={page}
        pageSize={PAGE_SIZE}
        loading={loading}
        query={query}
        selectedCategory={selectedCategory}
        selectedSource={selectedSource}
        selectedCourt={selectedCourt}
        subject={subject}
        error={error}
        warnings={warnings}
        resolvingDocId={resolvingDocId}
        onQueryChange={setQuery}
        onCategoryChange={(category) => {
          setPage(1);
          setSelectedCategory(category);
          if ((selectedSource === "ijfmr" && category !== "scholarly")
            || (selectedSource === "ecourtsindia" && category !== "ecourts")
            || (selectedSource === "open_india_law" && category === "ecourts")) {
            setSelectedSource("all");
          }
        }}
        onSourceChange={(source) => {
          setPage(1);
          setSelectedSource(source);
          if (source === "ijfmr") setSelectedCategory("scholarly");
          if (source === "ecourtsindia") setSelectedCategory("ecourts");
        }}
        onCourtChange={(c) => { setPage(1); setSelectedCourt(c); }}
        onSubjectChange={(s) => { setPage(1); setSubject(s); }}
        onPageChange={setPage}
        onSearchSubmit={handleSearchSubmit}
        onRetry={() => void loadCatalog()}
        onOpenReader={(item) => void handleOpenCatalogItem(item)}
      />
      )}

      <IntegratedLegalReaderModal
        docId={integratedDocId}
        activeCaseId={activeCaseId}
        onClose={() => setIntegratedDocId(null)}
        onSavedToLibrary={() => void loadMyUploads()}
      />
    </div>
  );
};

export default LegalLibraryPage;
