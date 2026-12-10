import React, { useEffect, useRef, useState } from "react";
import { WorkingIndicator } from "@/components/ui/States";
import { useNavigate } from "react-router-dom";
import {
  createDocumentHighlight,
  createDocumentNote,
  fetchDocumentHighlights,
  fetchDocumentNotes,
  fetchECourtsActSection,
  fetchECourtsCaseDetail,
  LegalCatalogItem,
  LibraryHighlightItem,
  LibraryNoteItem,
  uploadLibraryNoteImage,
} from "../../api/library";

interface LegalDocumentReaderProps {
  item: LegalCatalogItem;
  onClose: () => void;
}

const HIGHLIGHT_COLORS: Array<{ id: "yellow" | "green" | "pink" | "blue"; label: string; badge: string }> = [
  { id: "yellow", label: "Ratio / Holding", badge: "bg-yellow-200 text-yellow-950" },
  { id: "green", label: "Statutory Rule", badge: "bg-emerald-200 text-emerald-950" },
  { id: "pink", label: "Distinguish / Contra", badge: "bg-pink-200 text-pink-950" },
  { id: "blue", label: "Material Fact", badge: "bg-sky-200 text-sky-950" },
];

export const LegalDocumentReader: React.FC<LegalDocumentReaderProps> = ({
  item,
  onClose,
}) => {
  const navigate = useNavigate();
  const [highlights, setHighlights] = useState<LibraryHighlightItem[]>([]);
  const [notes, setNotes] = useState<LibraryNoteItem[]>([]);
  const [selectedSnippet, setSelectedSnippet] = useState<string>("");
  const [noteTitle, setNoteTitle] = useState<string>("");
  const [noteBody, setNoteBody] = useState<string>("");
  const [uploadingImage, setUploadingImage] = useState<boolean>(false);
  const [statusMessage, setStatusMessage] = useState<string>("");
  const [liveFullText, setLiveFullText] = useState<string | null>(item.full_text ?? null);
  const [loadingFullText, setLoadingFullText] = useState<boolean>(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let active = true;
    setLiveFullText(item.full_text ?? null);
    const provider = item.metadata?.source_provider;
    if (provider === "ecourts" && item.metadata?.cnr) {
      setLoadingFullText(true);
      fetchECourtsCaseDetail(item.metadata.cnr)
        .then((detail) => { if (active && detail.full_text) setLiveFullText(detail.full_text); })
        .catch(() => undefined)
        .finally(() => { if (active) setLoadingFullText(false); });
    } else if (provider === "ecourts_acts" && item.metadata?.act_key && item.metadata?.section_number && !item.full_text) {
      setLoadingFullText(true);
      fetchECourtsActSection(item.metadata.act_key, item.metadata.section_number)
        .then((detail) => { if (active && detail.full_text) setLiveFullText(detail.full_text); })
        .catch(() => undefined)
        .finally(() => { if (active) setLoadingFullText(false); });
    }
    Promise.all([fetchDocumentHighlights(item.doc_id), fetchDocumentNotes(item.doc_id)]).then(
      ([hl, nt]) => {
        if (!active) return;
        setHighlights(hl);
        setNotes(nt);
      }
    );
    return () => {
      active = false;
    };
  }, [item]);

  const handleTextSelection = () => {
    const selection = window.getSelection();
    const chosen = selection ? selection.toString().trim() : "";
    if (chosen.length >= 6) {
      setSelectedSnippet(chosen);
    }
  };

  const handleSaveHighlight = async (color: "yellow" | "green" | "pink" | "blue") => {
    if (!selectedSnippet) return;
    try {
      const created = await createDocumentHighlight({
        doc_id: item.doc_id,
        color,
        selected_text: selectedSnippet,
        anchor: { quote: selectedSnippet },
      });
      setHighlights((prev) => [created, ...prev]);
      setStatusMessage("Highlight saved to your personal legal library.");
    } catch {
      setHighlights((prev) => [
        {
          id: `local-${Date.now()}`,
          doc_id: item.doc_id,
          color,
          selected_text: selectedSnippet,
        },
        ...prev,
      ]);
      setStatusMessage("Saved highlight locally (sign in to sync across devices).");
    }
  };

  const handleImageFile = async (file: File) => {
    setUploadingImage(true);
    setStatusMessage("");
    try {
      const uploaded = await uploadLibraryNoteImage(file);
      setNoteBody((prev) => `${prev}${prev ? "\n\n" : ""}${uploaded.markdown}`);
      setStatusMessage(`Attached image (${uploaded.width}×${uploaded.height} WebP).`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Image upload failed.");
    } finally {
      setUploadingImage(false);
    }
  };

  const handlePasteInNote = async (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    const itemsList = e.clipboardData?.items;
    if (!itemsList) return;
    for (let i = 0; i < itemsList.length; i += 1) {
      const clipItem = itemsList[i];
      if (clipItem.type.startsWith("image/")) {
        const file = clipItem.getAsFile();
        if (file) {
          e.preventDefault();
          await handleImageFile(file);
          break;
        }
      }
    }
  };

  const handleCreateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteBody.trim()) return;
    try {
      const created = await createDocumentNote({
        doc_id: item.doc_id,
        title: noteTitle.trim() || item.neutral_citation || item.title,
        content: noteBody.trim(),
        selected_text: selectedSnippet || null,
      });
      setNotes((prev) => [created, ...prev]);
      setNoteTitle("");
      setNoteBody("");
      setSelectedSnippet("");
      setStatusMessage("Margin note saved.");
    } catch {
      setNotes((prev) => [
        {
          id: `local-note-${Date.now()}`,
          doc_id: item.doc_id,
          title: noteTitle.trim() || item.title,
          content: noteBody.trim(),
          selected_text: selectedSnippet || null,
        },
        ...prev,
      ]);
      setNoteTitle("");
      setNoteBody("");
    }
  };

  const readableBody = liveFullText || item.full_text || "";
  const officialRefUrl = item.source_url || item.metadata?.pdf_url || null;

  return (
    <div className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="lc-dialog flex h-[90vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        {/* Top Reader Header */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700">
                {item.category.replace("_", " ")}
              </span>
              {item.metadata?.source_provider === "user_upload" && (
                <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">Private upload</span>
              )}
              {(item.neutral_citation || item.citation_or_number) && (
                <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-amber-900">
                  {item.neutral_citation || item.citation_or_number}
                </span>
              )}
            </div>
            <h2 className="mt-1 text-lg font-bold text-slate-900">{item.title}</h2>
          </div>

          <div className="flex items-center gap-2">
            {officialRefUrl && (
              <a
                href={officialRefUrl}
                target="_blank"
                rel="noopener noreferrer"
                title="Official government / court source citation (verification only)"
                className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                Source Record ↗
              </a>
            )}
            <button
              type="button"
              onClick={() => navigate("/drafting", {
                state: {
                  draft: [
                    `Authority: ${item.title}`,
                    item.neutral_citation || item.citation_or_number ? `Citation: ${item.neutral_citation || item.citation_or_number}` : "",
                    officialRefUrl ? `Official reference: ${officialRefUrl}` : "",
                    selectedSnippet || item.excerpt ? `Relevant passage:\n${selectedSnippet || item.excerpt}` : "",
                  ].filter(Boolean).join("\n\n"),
                },
              })}
              className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100"
            >
              Send to Drafting Studio
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Close Reader
            </button>
          </div>
        </header>

        {/* Main Split-Pane: Left = Document Text & Highlights, Right = Margin Notes & Exhibits */}
        <div className="grid flex-1 grid-cols-1 overflow-hidden lg:grid-cols-12">
          {/* Document Text Pane */}
          <div
            onMouseUp={handleTextSelection}
            className="overflow-y-auto border-b border-slate-200 p-6 lg:col-span-7 lg:border-b-0 lg:border-r"
          >
            {selectedSnippet && (
              <div className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3">
                <p className="text-xs font-semibold text-amber-950">
                  Selected Passage ({selectedSnippet.length} chars):
                </p>
                <p className="mt-1 line-clamp-2 text-xs italic text-amber-900">
                  “{selectedSnippet}”
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {HIGHLIGHT_COLORS.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => handleSaveHighlight(c.id)}
                      className={`rounded px-2.5 py-1 text-xs font-semibold ${c.badge} hover:opacity-90`}
                    >
                      + {c.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="prose max-w-none whitespace-pre-wrap font-serif text-[15px] leading-7 text-slate-900">
              {item.completeness_status === "PARTIAL_TEXT" && (
                <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 font-sans text-xs text-amber-900">
                  This file is longer than the current extraction limit. The text below may not include every page.
                </p>
              )}
              {loadingFullText ? <WorkingIndicator label="Loading source text" /> : readableBody || "The source returned no readable full text. Use the source link to view the record."}
            </div>

            {highlights.length > 0 && (
              <div className="mt-8 border-t border-slate-200 pt-4">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Saved Highlights ({highlights.length})
                </h4>
                <div className="mt-2 space-y-2">
                  {highlights.map((hl) => (
                    <div
                      key={hl.id}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-800"
                    >
                      <span className="mr-2 rounded bg-yellow-200 px-1.5 py-0.5 font-semibold uppercase text-[10px]">
                        {hl.color}
                      </span>
                      “{hl.selected_text}”
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right Margin Notes & Image Attachment Pane */}
          <aside className="flex flex-col overflow-y-auto bg-slate-50 p-5 lg:col-span-5">
            <h3 className="text-sm font-bold text-slate-900">Margin Notes & Brief Exhibits</h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Write research notes, link selected passages, or paste/upload exhibit screenshots.
            </p>

            {statusMessage && (
              <div className="mt-2 rounded-lg bg-indigo-50 px-3 py-1.5 text-xs text-indigo-800">
                {statusMessage}
              </div>
            )}

            <form onSubmit={handleCreateNote} className="mt-3 space-y-2.5">
              <input
                type="text"
                value={noteTitle}
                onChange={(e) => setNoteTitle(e.target.value)}
                placeholder="Note heading (e.g., Ratio on Anticipatory Bail)"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
              />
              <textarea
                rows={4}
                value={noteBody}
                onChange={(e) => setNoteBody(e.target.value)}
                onPaste={handlePasteInNote}
                placeholder="Type your legal analysis or paste an image (Ctrl+V)..."
                className="w-full rounded-lg border border-slate-300 bg-white p-3 text-xs leading-relaxed text-slate-900 focus:border-indigo-600 focus:outline-none"
              />
              <div className="flex items-center justify-between gap-2">
                <div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) handleImageFile(file);
                    }}
                  />
                  <button
                    type="button"
                    disabled={uploadingImage}
                    aria-busy={uploadingImage || undefined}
                    data-loop-loader={uploadingImage ? "true" : undefined}
                    onClick={() => fileInputRef.current?.click()}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    {uploadingImage ? "Uploading..." : "+ Attach Image / Exhibit"}
                  </button>
                </div>

                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Save Note
                </button>
              </div>
            </form>

            <div className="mt-5 space-y-3">
              {notes.map((note) => (
                <div
                  key={note.id}
                  className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm"
                >
                  {note.title && (
                    <h4 className="text-xs font-bold text-slate-900">{note.title}</h4>
                  )}
                  {note.selected_text && (
                    <blockquote className="mt-1 border-l-2 border-amber-400 pl-2 text-[11px] italic text-slate-600">
                      “{note.selected_text}”
                    </blockquote>
                  )}
                  <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-800">
                    {note.content}
                  </p>
                </div>
              ))}
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
};
