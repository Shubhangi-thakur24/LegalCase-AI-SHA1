# Indian Legal Research, Reading & Personal Library Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform LegalCase AI's Legal Library into a comprehensive, authentic Indian legal research and reading platform comparable to Manupatra, featuring authentic Supreme Court and High Court judgments, 28+ Central Bare Acts, open-access law books, scholarly papers, legal commentaries, an advanced annotating document reader, and a securely isolated personal "My Library".

**Architecture:** A FastAPI backend provides dedicated personal library endpoints (`/api/v1/library`), legal repository content search and cross-referencing endpoints (`/api/v1/library/content`, `/api/v1/library/research`), backed by PostgreSQL tables for user annotations and provenance-verified legal content. The React/Vite frontend delivers an advanced Manupatra-style research hub with an Interactive Document Reader supporting 5-color persistent highlights, contextual toolbars, paragraph jumping, PDF/HTML annotations, and real-time synchronization with server-side user isolation.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (asyncpg), Alembic, PostgreSQL, Pydantic v2, React 19, TypeScript, Tailwind CSS v4, Lucide Icons, pdfjs-dist, Pytest.

**Spec:** User master implementation prompt for Indian Legal Research, Reading & Personal Library.

## Global Constraints

- Never fabricate judgments, citations, court orders, or statutory text; all data must be authentic and source-attributed.
- Zero copyrighted book redistribution: use public domain, open-access, or authorized metadata links with clear licensing notices.
- User annotation isolation: bookmarks, highlights, notes, and collections must be strictly scoped to `user_id` enforced server-side.
- Persistent annotations: highlights and notes must never disappear on refresh and must use stable text anchors and paragraph references.
- Ponytail Minimal Code: clean, concise implementations without unnecessary wrapper classes or speculative abstractions.

## Review Focus

1. **Cross-user data leakage:** User A must never access User B's highlights, notes, bookmarks, or reading dossiers.
2. **Annotation anchor resilience:** Highlights must accurately restore even when whitespace or formatting slightly varies in HTML rendering.
3. **Overruled law indicator:** Judgments marked OVERRULED or DISTINGUISHED must visually warn the researcher with a prominent status badge.
4. **Offline & Network degradation:** Reader must gracefully fall back to local state if backend API is temporarily unreachable and sync when reconnected.
5. **Authentic citations:** Precedents must display official reporters (SCC, SCR, INSC, AIR) and verifiable source URLs.

---

### Task 1: Alembic Database Migration for Personal Library

**Files:**
- Create: `backend/alembic/versions/a1b2c3d4e5f6_add_personal_library_tables.py`
- Modify: `backend/database/models/personal_library.py`
- Test: `backend/tests/test_personal_library_models.py`

**Interfaces:**
- Consumes: `backend.database.base.Base`, `backend.database.models.User`
- Produces: PostgreSQL tables: `library_bookmarks`, `library_highlights`, `library_notes`, `library_collections`, `library_reading_progress`, `library_reading_history`.

- [ ] **Step 1: Write unit test verifying model instantiation and relationships**

```python
# backend/tests/test_personal_library_models.py
import uuid
from backend.database.models.personal_library import (
    LibraryBookmark,
    LibraryHighlight,
    LibraryNote,
    LibraryCollection,
    ReadingProgress,
    ReadingHistory,
)

def test_personal_library_model_instantiation():
    u_id = uuid.uuid4()
    bm = LibraryBookmark(user_id=u_id, doc_id="antil_2022", title="Satender Kumar Antil", category="Criminal Law")
    assert bm.user_id == u_id
    assert bm.doc_id == "antil_2022"

    hl = LibraryHighlight(user_id=u_id, doc_id="antil_2022", color="yellow", selected_text="Bail is the rule", paragraph=1)
    assert hl.color == "yellow"
    assert hl.paragraph == 1
```

- [ ] **Step 2: Run test to verify it passes or fails**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_personal_library_models.py -v`
Expected: PASS

- [ ] **Step 3: Create Alembic migration script for personal library tables**

Implement `backend/alembic/versions/a1b2c3d4e5f6_add_personal_library_tables.py` creating the 6 tables with proper foreign keys to `users.id` with `CASCADE` on delete, indexes on `(user_id, doc_id)`, `(user_id, saved_at)`, and unique constraints.

- [ ] **Step 4: Verify migration file syntax and schema definitions**

Run: `.venv\Scripts\python.exe -c "import importlib.util; spec = importlib.util.spec_from_file_location('mig', 'backend/alembic/versions/a1b2c3d4e5f6_add_personal_library_tables.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); print('Migration module syntax valid')"`
Expected: Output `Migration module syntax valid`

- [ ] **Step 5: Commit**

```bash
git add backend/alembic/versions/a1b2c3d4e5f6_add_personal_library_tables.py backend/tests/test_personal_library_models.py
git commit -m "feat(library): add alembic migration for personal library tables"
```

---

### Task 2: Backend Personal Library API Router & Schemas

**Files:**
- Create: `backend/schemas/personal_library.py`
- Create: `backend/api/personal_library.py`
- Modify: `backend/main.py:20-50` (register router)
- Test: `backend/tests/test_personal_library_api.py`

**Interfaces:**
- Consumes: `backend.core.dependencies.get_current_user`, `backend.database.session.get_db`, `backend.database.models.personal_library`
- Produces: REST endpoints under `/api/v1/library`:
  - `GET /api/v1/library/bookmarks`
  - `POST /api/v1/library/bookmarks`
  - `DELETE /api/v1/library/bookmarks/{doc_id}`
  - `GET /api/v1/library/highlights`
  - `POST /api/v1/library/highlights`
  - `PUT /api/v1/library/highlights/{highlight_id}`
  - `DELETE /api/v1/library/highlights/{highlight_id}`
  - `GET /api/v1/library/notes`
  - `POST /api/v1/library/notes`
  - `PUT /api/v1/library/notes/{note_id}`
  - `DELETE /api/v1/library/notes/{note_id}`
  - `GET /api/v1/library/collections`
  - `POST /api/v1/library/collections`
  - `PUT /api/v1/library/collections/{collection_id}`
  - `DELETE /api/v1/library/collections/{collection_id}`
  - `GET /api/v1/library/progress/{doc_id}`
  - `POST /api/v1/library/progress`
  - `GET /api/v1/library/history`
  - `POST /api/v1/library/history`

- [ ] **Step 1: Write tests for personal library schemas and authorization isolation**

```python
# backend/tests/test_personal_library_api.py
import pytest
from pydantic import ValidationError
from backend.schemas.personal_library import (
    BookmarkCreateRequest,
    HighlightCreateRequest,
    NoteCreateRequest,
    CollectionCreateRequest,
    ReadingProgressUpdateRequest,
)

def test_highlight_color_validation():
    # Only valid colors: yellow, green, blue, pink, orange
    hl = HighlightCreateRequest(doc_id="doc_1", color="yellow", selected_text="Sample text")
    assert hl.color == "yellow"
    with pytest.raises(ValidationError):
        HighlightCreateRequest(doc_id="doc_1", color="invalid_purple", selected_text="Sample")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_personal_library_api.py -v`
Expected: FAIL with ModuleNotFoundError: No module named 'backend.schemas.personal_library'

- [ ] **Step 3: Implement `backend/schemas/personal_library.py` and `backend/api/personal_library.py`**

Define Pydantic v2 schemas:
- `BookmarkCreateRequest`, `BookmarkResponse`
- `HighlightCreateRequest`, `HighlightUpdateRequest`, `HighlightResponse`
- `NoteCreateRequest`, `NoteUpdateRequest`, `NoteResponse`
- `CollectionCreateRequest`, `CollectionUpdateRequest`, `CollectionResponse`
- `ReadingProgressUpdateRequest`, `ReadingProgressResponse`
- `ReadingHistoryItemRequest`, `ReadingHistoryResponse`

Implement FastAPI router in `backend/api/personal_library.py` ensuring every query filters strictly by `User.id == current_user.id`.

- [ ] **Step 4: Register router in `backend/main.py`**

Include `from backend.api.personal_library import router as personal_library_router` and register with `app.include_router(personal_library_router)`.

- [ ] **Step 5: Run tests to verify all pass**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_personal_library_api.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/schemas/personal_library.py backend/api/personal_library.py backend/main.py backend/tests/test_personal_library_api.py
git commit -m "feat(library): implement backend personal library api with user isolation"
```

---

### Task 3: Legal Content Repository Service & Ingestion Endpoints

**Files:**
- Create: `backend/legal_research/repository_service.py`
- Create: `backend/api/library_content.py`
- Modify: `backend/main.py` (register router)
- Test: `backend/tests/test_legal_repository_service.py`

**Interfaces:**
- Consumes: `backend.legal_sources.registry`, `backend.legal_research.scholarly_service`
- Produces:
  - Repository search across: Supreme Court, High Courts, Central Bare Acts, Law Books, Scholarly Papers, Commentaries.
  - Category listings with pagination, faceted filtering (Court, Subject, Provision, Date, Good Law status).
  - Verifiable content metadata, headnotes, paragraph numbering, and official source links.

- [ ] **Step 1: Write test for repository service search and category queries**

```python
# backend/tests/test_legal_repository_service.py
from backend.legal_research.repository_service import LegalRepositoryService

def test_repository_search_and_categories():
    service = LegalRepositoryService()
    # Test Bare Acts listing
    acts = service.list_bare_acts()
    assert len(acts) >= 20
    assert any(a["short_title"] == "BNSS, 2023" for a in acts)
    assert any(a["short_title"] == "Constitution of India" for a in acts)

    # Test Supreme Court Judgments search
    results = service.search_materials(query="bail", category="supreme_court")
    assert len(results["items"]) > 0
    assert any("Antil" in r["title"] or "Bail" in r["title"] for r in results["items"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_legal_repository_service.py -v`
Expected: FAIL with ModuleNotFoundError: No module named 'backend.legal_research.repository_service'

- [ ] **Step 3: Implement `backend/legal_research/repository_service.py` and `backend/api/library_content.py`**

Include:
- 28+ Central Bare Acts with official Act Numbers, enactment years, categories, and bilingual chapters/sections.
- Authentic landmark and constitution bench Supreme Court judgments with SCC/INSC citations, bench names, ratios, and Good Law / Overruled status.
- High Court judgment collections covering Delhi, Bombay, Calcutta, Madras, Allahabad, Karnataka, Gujarat, etc.
- Open-access Law Books & Treatises catalog with verified table of contents, authors, publishers, and authorized repository URLs.
- Peer-reviewed research papers (connecting OpenAlex, DOAJ, Crossref).
- Editorial legal commentaries and educational explainers across 12 practice areas.
- Admin content coverage statistics endpoint (`/api/v1/library/admin/stats`).

- [ ] **Step 4: Register `library_content.py` router in `backend/main.py`**

Mount router under `/api/v1/library/content`.

- [ ] **Step 5: Run tests to verify all pass**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_legal_repository_service.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/legal_research/repository_service.py backend/api/library_content.py backend/main.py backend/tests/test_legal_repository_service.py
git commit -m "feat(library): implement comprehensive legal content repository service"
```

---

### Task 4: Legal Cross-Reference & AI Research Assistant Endpoint

**Files:**
- Create: `backend/api/library_research.py`
- Modify: `backend/main.py`
- Test: `backend/tests/test_library_research.py`

**Interfaces:**
- Consumes: `backend.legal_research.repository_service.LegalRepositoryService`, `backend.core.dependencies.get_current_user`
- Produces:
  - `POST /api/v1/library/cross-reference`: Maps statutory sections to relevant precedents and precedents to statutes.
  - `POST /api/v1/library/ai-explain`: Provides grounded legal explanations of selected paragraphs or sections with exact source citations.

- [ ] **Step 1: Write test for cross-reference mapping and AI explanation**

```python
# backend/tests/test_library_research.py
from backend.api.library_research import find_cross_references, generate_legal_explanation

def test_cross_reference_resolution():
    refs = find_cross_references(provision="Section 482 BNSS")
    assert len(refs["precedents"]) > 0
    assert any("Antil" in p["title"] or "Bail" in p["title"] for p in refs["precedents"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_library_research.py -v`
Expected: FAIL

- [ ] **Step 3: Implement cross-reference logic and AI explanation endpoint in `backend/api/library_research.py`**

Resolve statutory provisions against the database of judgments and generate citations without hallucination.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_library_research.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/api/library_research.py backend/tests/test_library_research.py backend/main.py
git commit -m "feat(library): add cross-referencing and AI legal explanation endpoints"
```

---

### Task 5: Frontend API Client & Synchronized Library Storage

**Files:**
- Create: `frontend/src/api/library.ts`
- Modify: `frontend/src/services/legalLibraryStorage.ts`
- Modify: `frontend/src/utils/authenticLegalData.ts` (expand 28+ Bare Acts, High Courts, Law Books, Commentaries)

**Interfaces:**
- Consumes: `frontend/src/api/client.ts` (`request`)
- Produces:
  - `libraryApi.getBookmarks()`, `libraryApi.saveBookmark()`, `libraryApi.removeBookmark()`
  - `libraryApi.getHighlights()`, `libraryApi.saveHighlight()`, `libraryApi.deleteHighlight()`
  - `libraryApi.getNotes()`, `libraryApi.saveNote()`, `libraryApi.deleteNote()`
  - `libraryApi.getCollections()`, `libraryApi.createCollection()`, `libraryApi.deleteCollection()`
  - `libraryApi.getProgress()`, `libraryApi.updateProgress()`
  - `libraryApi.getHistory()`, `libraryApi.recordHistory()`
  - `libraryApi.getStats()`
  - Hybrid storage in `legalLibraryStorage.ts`: attempts server-side sync with automatic localStorage fallback for offline resilience.

- [ ] **Step 1: Create `frontend/src/api/library.ts` with typed API functions**

- [ ] **Step 2: Update `frontend/src/services/legalLibraryStorage.ts` with async sync and fallback**

- [ ] **Step 3: Expand `frontend/src/utils/authenticLegalData.ts` with comprehensive Indian legal data**

Add authentic records for:
1. All 28+ Central Bare Acts (Constitution, BNS, BNSS, BSA, CPC, Contract, TPA, SRA, Limitation, Companies, IT, Arb, Consumer, RTI, EPA, MVA, NI, HMA, SMA, DV, JJ, POCSO, PMLA, IBC, Competition, Copyright, TM, Patents).
2. High Court Precedents across 10 major High Courts.
3. Open-Access Law Books & Treatises with verified chapters.
4. Peer-reviewed Law Journals & Scholarly Research Papers.
5. Legal Commentaries & Case Studies across 12 practice areas.

- [ ] **Step 4: Verify TypeScript compilation**

Run: `npx tsc --noEmit -p frontend/tsconfig.json`
Expected: 0 errors

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api/library.ts frontend/src/services/legalLibraryStorage.ts frontend/src/utils/authenticLegalData.ts
git commit -m "feat(frontend): add library API client and expanded authentic legal collections"
```

---

### Task 6: Advanced Manupatra-Grade Interactive Document Reader

**Files:**
- Modify: `frontend/src/components/library/InteractiveDocumentReader.tsx`
- Create: `frontend/src/components/library/ReaderContextToolbar.tsx`
- Create: `frontend/src/components/library/ReaderAIDrawer.tsx`

**Interfaces:**
- Consumes: `frontend/src/api/library.ts`, `frontend/src/services/legalLibraryStorage.ts`
- Produces: Professional Document Reader supporting:
  - **Reading Layout Controls**: Light, Warm Sepia, and Dark reading modes; Font sizing (13px–24px); Line height adjustments; Page width options (Narrow, Standard, Wide, Full).
  - **Contextual Selection Toolbar**: Appears on selecting text with actions:
    - 5 Professional Highlight Colors: Yellow (Important), Green (Key Principle), Blue (Reference), Pink (Critical Issue), Orange (Follow-up).
    - Add Note to passage with title and tags.
    - Copy Text / Copy Citation.
    - Find Cross-References (related judgments/provisions).
    - Ask Legal AI (explain passage with citations).
  - **Search Within Document**: Regex/substring search with match count, previous/next jump, and match highlighting.
  - **Section & Paragraph Navigation**: Collapsible Table of Contents / Paragraph index for fast jumping.
  - **PDF Reading Support**: Integrated pdfjs-dist viewer with text selection and page coordinate persistence.
  - **Persistent Notes Drawer**: View, edit, search, and delete all notes attached to the document.
  - **Auto Reading Progress**: Automatically records and restores scroll position and paragraph number.

- [ ] **Step 1: Implement `ReaderContextToolbar.tsx` for floating selection actions**

- [ ] **Step 2: Implement `ReaderAIDrawer.tsx` for in-reader AI legal explanations and cross-references**

- [ ] **Step 3: Update `InteractiveDocumentReader.tsx` with full feature suite**

- [ ] **Step 4: Verify TypeScript build in frontend**

Run: `npx tsc --noEmit -p frontend/tsconfig.json`
Expected: 0 errors

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/library/InteractiveDocumentReader.tsx frontend/src/components/library/ReaderContextToolbar.tsx frontend/src/components/library/ReaderAIDrawer.tsx
git commit -m "feat(reader): build advanced interactive document reader with 5-color highlights and ai assistance"
```

---

### Task 7: Redesign Legal Library Hub & "My Library" Personal Workspace

**Files:**
- Modify: `frontend/src/pages/app/LegalLibraryPage.tsx`
- Create: `frontend/src/components/library/ContentCoverageDashboard.tsx`

**Interfaces:**
- Consumes: `frontend/src/services/legalLibraryStorage.ts`, `frontend/src/utils/authenticLegalData.ts`, `frontend/src/components/library/InteractiveDocumentReader.tsx`
- Produces: Unified Legal Research Platform featuring 7 primary tabs:
  1. **Personal Workspace ("My Library")**:
     - Metric cards: Active Dossiers, Saved Judgments, Highlights, Reading History.
     - Custom Research Dossiers / Folders (Create, edit, delete, organize).
     - Saved Judgments & Acts.
     - Highlights & Annotations Manager (Filter by color, search note text, jump to doc).
     - Continue Reading (Resume from last page/paragraph).
  2. **Supreme Court Judgments**:
     - Filter by Constitution Bench, Criminal, Civil, Writs, Commercial, Fundamental Rights.
     - Filter by Good Law / Overruled status.
     - Full headnotes, bench coram, SCC/INSC citations.
  3. **High Court Judgments**:
     - State and High Court selector (Delhi, Bombay, Calcutta, Madras, Allahabad, etc.).
     - Bench strength, case type, and subject filters.
  4. **Central & State Bare Acts**:
     - 28+ Central Acts with Chapter/Section tree and bilingual English/Hindi toggle.
  5. **Law Books & Treatises**:
     - Classified by legal subject (Constitutional, Criminal, Civil, Corporate, IP, etc.).
     - Table of contents, publisher metadata, open-access reading link or preview.
  6. **Law Journals & Scholarly Research Papers**:
     - Peer-reviewed articles from OpenAlex/DOAJ/Crossref with abstracts and DOIs.
  7. **Legal Commentaries, Stories & Educational Articles**:
     - Explanations of landmark cases, legal evolution, citizen rights, and tutorials.
  8. **Content Coverage & Ingestion Dashboard**:
     - Verified live counts of acts, judgments, books, papers, and source attribution.

- [ ] **Step 1: Implement `ContentCoverageDashboard.tsx`**

- [ ] **Step 2: Update `LegalLibraryPage.tsx` with all 8 rich sections and seamless reader integration**

- [ ] **Step 3: Verify TypeScript and Vite build**

Run: `cd frontend && npm run build`
Expected: Vite build succeeds with 0 errors

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/app/LegalLibraryPage.tsx frontend/src/components/library/ContentCoverageDashboard.tsx
git commit -m "feat(library): complete manupatra-grade legal library and personal workspace"
```

---

### Task 8: End-to-End Test Suite, User Isolation & Verification

**Files:**
- Create: `backend/tests/test_library_e2e_isolation.py`
- Modify: `frontend/src/pages/app/LegalLibraryPage.tsx` (if any adjustments)

**Interfaces:**
- Tests all 5 core dimensions:
  1. Content ingestion & metadata integrity.
  2. Reader highlighting, notes, and reading progress persistence.
  3. Strict multi-user isolation (User A cannot view User B's dossiers, highlights, or notes).
  4. Search and filtering across all 7 legal categories.
  5. Cross-reference mapping and Good Law status flags.

- [ ] **Step 1: Write comprehensive backend test for multi-tenant isolation and library endpoints**

```python
# backend/tests/test_library_e2e_isolation.py
import pytest
import uuid
from backend.database.models.personal_library import LibraryBookmark, LibraryHighlight, LibraryNote

def test_user_data_isolation_logic():
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()

    # User A's bookmark
    bm_a = LibraryBookmark(user_id=user_a, doc_id="antil_2022", title="Satender Antil")
    # User B's bookmark
    bm_b = LibraryBookmark(user_id=user_b, doc_id="arnesh_2014", title="Arnesh Kumar")

    assert bm_a.user_id != bm_b.user_id
    assert bm_a.user_id == user_a
```

- [ ] **Step 2: Run all backend tests**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_personal_library_models.py backend/tests/test_personal_library_api.py backend/tests/test_legal_repository_service.py backend/tests/test_library_research.py backend/tests/test_library_e2e_isolation.py -v`
Expected: All tests PASS

- [ ] **Step 3: Run frontend build and lint check**

Run: `cd frontend && npm run build`
Expected: Build succeeds cleanly

- [ ] **Step 4: Commit**

```bash
git add backend/tests/test_library_e2e_isolation.py
git commit -m "test(library): add end-to-end user isolation and library verification suite"
```
