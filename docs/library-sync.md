# LegalCase AI Personal Library Sync Contract

**Generated**: 2026-11-22
**Source**: `backend/api/personal_library.py`, `frontend/src/services/legalLibraryStorage.ts`, `backend/database/models/personal_library.py`, `backend/schemas/personal_library.py`

---

## 1. Architecture Overview

### Hybrid Local-First Sync Model

```
┌─────────────────────────────────────────────────────────────────┐
│                      FRONTEND (localStorage)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │  Dossiers    │  │  Bookmarks   │  │  Highlights  │  ...     │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
│           │                │                │                    │
│           ▼                ▼                ▼                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              legalLibraryStorage (service)                │   │
│  │  • Immediate local writes                                 │   │
│  │  • Fire-and-forget backend sync (`.catch(() => {})`)      │   │
│  │  • `syncFromServer()` on app load                         │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                    HTTP/JSON (Bearer JWT)
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      BACKEND (PostgreSQL)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ library_     │  │ library_     │  │ library_     │  ...     │
│  │ bookmarks    │  │ highlights   │  │ notes        │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
│           │                │                │                    │
│           └────────────────┼────────────────┘                    │
│                            ▼                                    │
│              User-scoped (user_id FK + CASCADE)                 │
└─────────────────────────────────────────────────────────────────┘
```

### Key Characteristics
- **Local-first**: All mutations write to `localStorage` immediately
- **Async backend sync**: Fire-and-forget with `.catch(() => {})` — no error handling
- **Hydration on load**: `syncFromServer()` pulls full state on app initialization
- **User isolation**: All backend tables have `user_id` FK with `ON DELETE CASCADE`
- **No conflict resolution**: Last-write-wins (server overwrites local on sync)

---

## 2. Data Models

### 2.1 Frontend Types (`legalLibraryStorage.ts`)

| Type | Key Fields | localStorage Key |
|------|------------|------------------|
| `ResearchDossier` | `id`, `title`, `description`, `matterType`, `documentIds[]`, `createdAt` | `legalcase_library_dossiers` |
| `LibraryBookmark` | `id`, `docId`, `title`, `citation`, `category`, `court`, `savedAt`, `notes` | `legalcase_library_bookmarks` |
| `ReadingHistoryItem` | `id`, `docId`, `title`, `citation`, `viewedAt` | `legalcase_library_history` (max 50) |
| `LibraryNoteItem` | `id`, `docId`, `highlightId?`, `title`, `content`, `selectedText`, `tags[]`, `page`, `paragraph`, `createdAt`, `updatedAt` | `legalcase_library_notes` |
| `ReadingProgressItem` | `docId`, `page?`, `paragraph?`, `progress?`, `updatedAt` | `legalcase_library_progress` |
| `HighlightItem` | `id`, `docId`, `text`, `color`, `createdAt`, `anchor?` | `legalcase_all_highlights` |

### 2.2 Backend Models (`backend/database/models/personal_library.py`)

| Table | Key Columns | Constraints |
|-------|-------------|-------------|
| `library_bookmarks` | `id` PK, `user_id` FK, `doc_id`, `title`, `citation`, `category`, `court`, `notes`, `saved_at` | UNIQUE(user_id, doc_id) |
| `library_highlights` | `id` PK, `user_id` FK, `doc_id`, `color`, `selected_text`, `anchor` (JSONB), `page`, `paragraph` | — |
| `library_notes` | `id` PK, `user_id` FK, `doc_id`, `highlight_id` FK, `title`, `content`, `selected_text`, `tags` (JSONB), `page`, `paragraph` | — |
| `library_collections` | `id` PK, `user_id` FK, `title`, `description`, `matter_type`, `doc_ids` (JSONB) | — |
| `library_reading_progress` | `id` PK, `user_id` FK, `doc_id`, `page`, `paragraph`, `progress` | UNIQUE(user_id, doc_id) |
| `library_reading_history` | `id` PK, `user_id` FK, `doc_id`, `title`, `citation`, `viewed_at` | — |

### 2.3 Schema Mappings

| Frontend Field | Backend Column | Transform |
|----------------|----------------|-----------|
| `docId` | `doc_id` | camelCase → snake_case |
| `savedAt` | `saved_at` | — |
| `viewedAt` | `viewed_at` | — |
| `createdAt`/`updatedAt` | `created_at`/`updated_at` | — |
| `docIds` | `doc_ids` (JSONB) | Array stored as JSON |
| `highlightId` | `highlight_id` | — |
| `matterType` | `matter_type` | — |
| `anchor` | `anchor` (JSONB) | Passed through |

---

## 3. API Endpoints (`backend/api/personal_library.py`)

All endpoints require `Authorization: Bearer <JWT>` and enforce `user_id = current_user.id`.

### Bookmarks
| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/library/bookmarks` | — | `BookmarkResponse[]` |
| POST | `/api/v1/library/bookmarks` | `BookmarkCreateRequest` | `BookmarkResponse` (201) |
| DELETE | `/api/v1/library/bookmarks/{doc_id}` | — | 204 |

**BookmarkCreateRequest**: `doc_id`, `title`, `citation?`, `category?`, `court?`, `notes?`
**BookmarkResponse**: `id`, `doc_id`, `title`, `citation`, `category`, `court`, `notes`, `saved_at`

### Highlights
| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/library/highlights?doc_id=` | — | `HighlightResponse[]` |
| POST | `/api/v1/library/highlights` | `HighlightCreateRequest` | `HighlightResponse` (201) |
| PUT | `/api/v1/library/highlights/{highlight_id}` | `HighlightUpdateRequest` | `HighlightResponse` |
| DELETE | `/api/v1/library/highlights/{highlight_id}` | — | 204 |

**HighlightCreateRequest**: `doc_id`, `color`, `selected_text`, `anchor` (JSON), `page?`, `paragraph?`
**HighlightUpdateRequest**: `color?`, `anchor?` (JSON)

### Notes
| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/library/notes?doc_id=` | — | `NoteResponse[]` |
| POST | `/api/v1/library/notes` | `NoteCreateRequest` | `NoteResponse` (201) |
| PUT | `/api/v1/library/notes/{note_id}` | `NoteUpdateRequest` | `NoteResponse` |
| DELETE | `/api/v1/library/notes/{note_id}` | — | 204 |

### Collections (Dossiers)
| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/library/collections` | — | `CollectionResponse[]` |
| POST | `/api/v1/library/collections` | `CollectionCreateRequest` | `CollectionResponse` (201) |
| PUT | `/api/v1/library/collections/{collection_id}` | `CollectionUpdateRequest` | `CollectionResponse` |
| DELETE | `/api/v1/library/collections/{collection_id}` | — | 204 |

**CollectionCreateRequest**: `title`, `description?`, `matter_type?`, `doc_ids[]`

### Reading Progress
| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/library/progress/{doc_id}` | — | `ReadingProgressResponse?` |
| POST | `/api/v1/library/progress` | `ReadingProgressUpdateRequest` | `ReadingProgressResponse` |

### Reading History
| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/library/history?limit=20` | — | `ReadingHistoryResponse[]` |
| POST | `/api/v1/library/history` | `ReadingHistoryItemRequest` | `ReadingHistoryResponse` (201) |

---

## 4. Sync Flow

### 4.1 Mutation Flow (Frontend → Backend)

```mermaid
sequenceDiagram
    participant User
    participant Frontend
    participant localStorage
    participant Backend
    
    User->>Frontend: Creates highlight
    Frontend->>localStorage: Immediate write (synchronous)
    Frontend->>Backend: POST /highlights (async, fire-and-forget)
    Note right of Frontend: .catch(() => {}) - no error handling
    Backend-->>Frontend: 201 Created (or error, ignored)
```

### 4.2 Hydration Flow (Backend → Frontend)

```mermaid
sequenceDiagram
    participant App
    participant Frontend
    participant localStorage
    participant Backend
    
    App->>Frontend: Initialization
    Frontend->>Backend: GET /bookmarks, /highlights, /collections, /history (parallel)
    Backend-->>Frontend: Full state per collection
    Frontend->>localStorage: Bulk overwrite (JSON.stringify)
    Note right of Frontend: Server state replaces local completely
```

### 4.3 Current Sync Gaps

| Gap | Impact |
|-----|--------|
| No `last_synced_at` timestamp | Cannot detect stale data |
| No ETag/versioning | No conditional requests |
| Fire-and-forget mutations | Lost updates if backend fails |
| No conflict resolution | Server wins silently; local changes lost |
| No retry queue | Offline mutations never retried |
| No delta sync | Full state fetch every load |
| No local change tracking | Cannot distinguish local vs server state |

---

## 5. Frontend API Client (`frontend/src/api/library.ts`)

```typescript
// Simplified interface
export const libraryApi = {
  // Bookmarks
  getBookmarks(): Promise<BookmarkResponse[]>,
  saveBookmark(payload: BookmarkCreateRequest): Promise<BookmarkResponse>,
  removeBookmark(docId: string): Promise<void>,

  // Highlights
  getHighlights(docId?: string): Promise<HighlightResponse[]>,
  createHighlight(payload: HighlightCreateRequest): Promise<HighlightResponse>,
  updateHighlight(highlightId: string, payload: HighlightUpdateRequest): Promise<HighlightResponse>,
  deleteHighlight(highlightId: string): Promise<void>,

  // Notes
  getNotes(docId?: string): Promise<NoteResponse[]>,
  saveNote(payload: NoteCreateRequest): Promise<NoteResponse>,
  updateNote(noteId: string, payload: NoteUpdateRequest): Promise<NoteResponse>,
  deleteNote(noteId: string): Promise<void>,

  // Collections
  getCollections(): Promise<CollectionResponse[]>,
  createCollection(payload: CollectionCreateRequest): Promise<CollectionResponse>,
  updateCollection(collectionId: string, payload: CollectionUpdateRequest): Promise<CollectionResponse>,
  deleteCollection(collectionId: string): Promise<void>,

  // Progress
  getProgress(docId: string): Promise<ReadingProgressResponse | null>,
  saveProgress(payload: ReadingProgressUpdateRequest): Promise<ReadingProgressResponse>,

  // History
  getHistory(): Promise<ReadingHistoryResponse[]>,
  recordHistory(payload: ReadingHistoryItemRequest): Promise<ReadingHistoryResponse>,
};
```

All calls include `Authorization: Bearer <token>` header via axios interceptor.

---

## 6. Required Improvements (Phase 1A.1)

### 6.1 Retry Queue with Exponential Backoff
```typescript
interface QueuedMutation {
  id: string;
  type: "bookmark" | "highlight" | "note" | "collection" | "progress" | "history";
  method: "POST" | "PUT" | "DELETE";
  payload: any;
  retries: number;
  nextAttempt: number;
}
```

### 6.2 Server-Wins Conflict Resolution
- **Highlights/Notes**: Server state authoritative; local changes merged if anchor unchanged
- **Collections**: Merge `doc_ids` arrays (union)
- **Bookmarks/Progress**: Server wins (last-write-wins acceptable)

### 6.3 Sync Status Indicators
- `sync_status`: `synced` | `pending` | `conflict` | `error`
- Visual indicator in UI for each item

### 6.4 Backend Sync Endpoint
```
GET /api/v1/library/sync
Response: {
  bookmarks: BookmarkResponse[],
  highlights: HighlightResponse[],
  notes: NoteResponse[],
  collections: CollectionResponse[],
  progress: ReadingProgressResponse[],
  history: ReadingHistoryResponse[],
  etag: string,
  server_time: ISO8601
}
```

---

## 7. Verification Checklist for Phase 1A.1

- [ ] Retry queue persists across browser sessions (IndexedDB)
- [ ] Offline mutation → reconnect → server state matches
- [ ] Concurrent edits resolve without data loss
- [ ] `GET /sync` returns all 6 collections + ETag in <500ms
- [ ] Conflict resolution: server-wins for highlights/notes, merge for collections
- [ ] `last_synced_at` column added to all 6 tables with migration
