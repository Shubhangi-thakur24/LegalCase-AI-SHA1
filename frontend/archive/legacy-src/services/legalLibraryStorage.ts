/**
 * Manupatra-style Legal Library Storage Service
 * Manages user's personalized research dossiers, saved judgments, bookmarked bare acts,
 * and highlighted notes with hybrid local/server synchronization.
 */

import type { LegalDocumentItem, HighlightItem } from "@/components/library/InteractiveDocumentReader";
import { libraryApi } from "@/api/library";
import { syncQueue } from "./syncQueue";

const DOSSIERS_KEY = "legalcase_library_dossiers";
const BOOKMARKS_KEY = "legalcase_library_bookmarks";
const HISTORY_KEY = "legalcase_library_history";
const HIGHLIGHTS_KEY = "legalcase_all_highlights";
const PROGRESS_KEY = "legalcase_library_progress";
const NOTES_KEY = "legalcase_library_notes";

export interface ResearchDossier {
  id: string;
  title: string;
  description?: string;
  matterType: string;
  documentIds: string[];
  createdAt: string;
}

export interface LibraryBookmark {
  id: string;
  docId: string;
  title: string;
  citation?: string;
  category: string;
  court?: string;
  savedAt: string;
  notes?: string;
}

export interface ReadingHistoryItem {
  id: string;
  docId: string;
  title: string;
  citation?: string;
  viewedAt: string;
}

export interface LibraryNoteItem {
  id: string;
  docId: string;
  highlightId?: string;
  title?: string;
  content: string;
  selectedText?: string;
  tags?: string[];
  page?: number;
  paragraph?: number;
  createdAt: string;
  updatedAt: string;
}

export interface ReadingProgressItem {
  docId: string;
  page?: number;
  paragraph?: number;
  progress?: number;
  updatedAt: string;
}

export const legalLibraryStorage = {
  // --- Dossiers ---
  getDossiers(): ResearchDossier[] {
    try {
      const raw = localStorage.getItem(DOSSIERS_KEY);
      if (raw) return JSON.parse(raw);
    } catch {
      /* ignore */
    }
    const initial: ResearchDossier[] = [
      {
        id: "dossier_bail_rules",
        title: "Bail Jurisprudence & BNSS 482",
        description: "Landmark rulings and procedural precedents under BNSS 480/482 and CrPC 437/438",
        matterType: "Criminal Law",
        documentIds: ["sc-2022-satender-kumar-antil", "sc-2014-arnesh-kumar"],
        createdAt: new Date().toISOString(),
      },
      {
        id: "dossier_commercial_arb",
        title: "Commercial Arbitration & Injunctions",
        description: "Section 9 interim measures and Section 34 challenge grounds",
        matterType: "Commercial Law",
        documentIds: ["arb_act_1996"],
        createdAt: new Date().toISOString(),
      },
      {
        id: "dossier_constitutional_rights",
        title: "Fundamental Rights & Article 21",
        description: "Right to privacy, due process, and writ jurisprudence under Article 32 & 226",
        matterType: "Constitutional Law",
        documentIds: ["sc-2017-puttaswamy", "sc-1978-maneka-gandhi"],
        createdAt: new Date().toISOString(),
      },
    ];
    this.saveDossiers(initial);
    return initial;
  },

  saveDossiers(dossiers: ResearchDossier[]) {
    localStorage.setItem(DOSSIERS_KEY, JSON.stringify(dossiers));
  },

  createDossier(title: string, matterType: string, description?: string): ResearchDossier {
    const dossiers = this.getDossiers();
    const newDossier: ResearchDossier = {
      id: "dossier_" + Date.now(),
      title,
      description,
      matterType,
      documentIds: [],
      createdAt: new Date().toISOString(),
    };
    dossiers.unshift(newDossier);
    this.saveDossiers(dossiers);

    // Queue sync to backend
    syncQueue.enqueue("collection", "POST", "/api/v1/library/collections", {
      title,
      description,
      matterType,
      docIds: [],
    });

    return newDossier;
  },

  deleteDossier(id: string) {
    const dossiers = this.getDossiers().filter((d) => d.id !== id);
    this.saveDossiers(dossiers);
    syncQueue.enqueue("collection", "DELETE", `/api/v1/library/collections/${id}`, {});
  },

  addDocumentToDossier(dossierId: string, documentId: string) {
    const dossiers = this.getDossiers();
    const d = dossiers.find((x) => x.id === dossierId);
    if (d && !d.documentIds.includes(documentId)) {
      d.documentIds.push(documentId);
      this.saveDossiers(dossiers);
      syncQueue.enqueue("collection", "PUT", `/api/v1/library/collections/${dossierId}`, {
        docIds: d.documentIds,
      });
    }
  },

  // --- Bookmarks ---
  getBookmarks(): LibraryBookmark[] {
    try {
      const raw = localStorage.getItem(BOOKMARKS_KEY);
      if (raw) return JSON.parse(raw);
    } catch {
      /* ignore */
    }
    return [];
  },

  isBookmarked(docId: string): boolean {
    return this.getBookmarks().some((b) => b.docId === docId);
  },

  toggleBookmark(doc: LegalDocumentItem, notes?: string): boolean {
    const bookmarks = this.getBookmarks();
    const idx = bookmarks.findIndex((b) => b.docId === doc.id);
    if (idx !== -1) {
      bookmarks.splice(idx, 1);
      localStorage.setItem(BOOKMARKS_KEY, JSON.stringify(bookmarks));
      syncQueue.enqueue("bookmark", "DELETE", `/api/v1/library/bookmarks/${doc.id}`, {});
      return false;
    }
    const newBookmark: LibraryBookmark = {
      id: "bm_" + Date.now(),
      docId: doc.id,
      title: doc.title,
      citation: doc.citation,
      category: doc.category,
      court: doc.court,
      savedAt: new Date().toISOString(),
      notes,
    };
    bookmarks.unshift(newBookmark);
    localStorage.setItem(BOOKMARKS_KEY, JSON.stringify(bookmarks));

    syncQueue.enqueue("bookmark", "POST", "/api/v1/library/bookmarks", {
      docId: doc.id,
      title: doc.title,
      citation: doc.citation,
      category: doc.category,
      court: doc.court,
      notes,
    });

    return true;
  },

  // --- Reading History ---
  recordHistory(doc: LegalDocumentItem) {
    try {
      let history: ReadingHistoryItem[] = [];
      const raw = localStorage.getItem(HISTORY_KEY);
      if (raw) history = JSON.parse(raw);
      history = history.filter((h) => h.docId !== doc.id);
      history.unshift({
        id: "hist_" + Date.now(),
        docId: doc.id,
        title: doc.title,
        citation: doc.citation,
        viewedAt: new Date().toISOString(),
      });
      if (history.length > 50) history.pop();
      localStorage.setItem(HISTORY_KEY, JSON.stringify(history));

      syncQueue.enqueue("history", "POST", "/api/v1/library/history", {
        docId: doc.id,
        title: doc.title,
        citation: doc.citation,
      });
    } catch {
      /* ignore */
    }
  },

  getHistory(): ReadingHistoryItem[] {
    try {
      const raw = localStorage.getItem(HISTORY_KEY);
      if (raw) return JSON.parse(raw);
    } catch {
      /* ignore */
    }
    return [];
  },

  // --- Reading Progress ---
  saveProgress(docId: string, page?: number, paragraph?: number, progress?: number) {
    try {
      const stored = localStorage.getItem(PROGRESS_KEY);
      let map: Record<string, ReadingProgressItem> = stored ? JSON.parse(stored) : {};
      map[docId] = {
        docId,
        page,
        paragraph,
        progress,
        updatedAt: new Date().toISOString(),
      };
      localStorage.setItem(PROGRESS_KEY, JSON.stringify(map));

      syncQueue.enqueue("progress", "POST", "/api/v1/library/progress", {
        docId,
        page,
        paragraph,
        progress,
      });
    } catch {
      /* ignore */
    }
  },

  getProgress(docId: string): ReadingProgressItem | null {
    try {
      const stored = localStorage.getItem(PROGRESS_KEY);
      if (stored) {
        const map: Record<string, ReadingProgressItem> = JSON.parse(stored);
        if (map[docId]) return map[docId];
      }
    } catch {
      /* ignore */
    }
    return null;
  },

  // --- Highlights ---
  getAllHighlights(): HighlightItem[] {
    try {
      const raw = localStorage.getItem(HIGHLIGHTS_KEY);
      if (raw) return JSON.parse(raw);
    } catch {
      /* ignore */
    }
    return [];
  },

  // --- Notes ---
  getAllNotes(docId?: string): LibraryNoteItem[] {
    try {
      const raw = localStorage.getItem(NOTES_KEY);
      let all: LibraryNoteItem[] = raw ? JSON.parse(raw) : [];
      if (docId) all = all.filter((n) => n.docId === docId);
      return all;
    } catch {
      return [];
    }
  },

  saveNote(note: Omit<LibraryNoteItem, "id" | "createdAt" | "updatedAt">): LibraryNoteItem {
    const all = this.getAllNotes();
    const newNote: LibraryNoteItem = {
      ...note,
      id: "note_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6),
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    all.unshift(newNote);
    localStorage.setItem(NOTES_KEY, JSON.stringify(all));

    syncQueue.enqueue("note", "POST", "/api/v1/library/notes", {
      docId: note.docId,
      content: note.content,
      title: note.title,
      selectedText: note.selectedText,
      tags: note.tags,
      highlightId: note.highlightId,
      page: note.page,
      paragraph: note.paragraph,
    });

    return newNote;
  },

  deleteNote(id: string) {
    const all = this.getAllNotes().filter((n) => n.id !== id);
    localStorage.setItem(NOTES_KEY, JSON.stringify(all));
    syncQueue.enqueue("note", "DELETE", `/api/v1/library/notes/${id}`, {});
  },

  // Synchronize initial data from server if online
  async syncFromServer() {
    try {
      const [serverBookmarks, serverHighlights, serverCollections, serverHistory] = await Promise.all([
        libraryApi.getBookmarks(),
        libraryApi.getHighlights(),
        libraryApi.getCollections(),
        libraryApi.getHistory(),
      ]);

      if (serverHighlights && serverHighlights.length > 0) {
        localStorage.setItem(
          HIGHLIGHTS_KEY,
          JSON.stringify(
            serverHighlights.map((h) => ({
              id: h.id,
              docId: h.docId,
              text: h.selectedText,
              color: h.color,
              createdAt: h.createdAt,
            }))
          )
        );
      }

      if (serverBookmarks && serverBookmarks.length > 0) {
        localStorage.setItem(
          BOOKMARKS_KEY,
          JSON.stringify(
            serverBookmarks.map((b) => ({
              id: b.id,
              docId: b.docId,
              title: b.title,
              citation: b.citation,
              category: b.category || "General",
              court: b.court,
              savedAt: b.savedAt,
              notes: b.notes,
            }))
          )
        );
      }

      if (serverCollections && serverCollections.length > 0) {
        localStorage.setItem(
          DOSSIERS_KEY,
          JSON.stringify(
            serverCollections.map((c) => ({
              id: c.id,
              title: c.title,
              description: c.description,
              matterType: c.matterType || "General",
              documentIds: c.docIds || [],
              createdAt: c.createdAt,
            }))
          )
        );
      }

      if (serverHistory && serverHistory.length > 0) {
        localStorage.setItem(
          HISTORY_KEY,
          JSON.stringify(
            serverHistory.map((h) => ({
              id: h.id,
              docId: h.docId,
              title: h.title,
              citation: h.citation,
              viewedAt: h.viewedAt,
            }))
          )
        );
      }
    } catch {
      /* offline or unauthenticated fallback */
    }
  },
};
