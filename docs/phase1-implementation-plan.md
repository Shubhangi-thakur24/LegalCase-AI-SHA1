# LegalCase AI Library -- Phase 1 Implementation Plan

**Objective**: Stabilize existing library, fix critical bugs, ensure existing verified documents are readable, make highlights/notes/My Library work reliably, display actual content counts, and deploy a testable application.

**Timeline**: 2-3 weeks (sequential phases, each with verification)

---

## Phase 0 -- Documentation & Architecture Baseline

*Complete before any code changes.*

| Task | Description | Source Files | Verification |
|------|-------------|--------------|--------------|
| 0.1 | Map current document taxonomy | backend/database/models/document.py, frontend/src/data/authenticLegalData.ts, backend/services/repository_service.py | Taxonomy documented in docs/document-taxonomy.md |
| 0.2 | Document personal library sync contract | backend/api/personal_library.py, frontend/src/utils/legalLibraryStorage.ts | Sync contract in docs/library-sync.md |
| 0.3 | Inventory all API endpoints with auth guards | backend/api/*.py | Endpoint map in docs/api-endpoints.md |
| 0.4 | Document highlight anchoring format | backend/api/personal_library.py:HighlightsAPI, frontend/src/components/library/InteractiveDocumentReader.tsx | Anchor spec in docs/highlight-anchors.md |

---

## Phase 1A -- Critical Bug Fixes & Data Integrity

### 1A.1 Personal Library Sync Reliability
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1A.1.1 | Replace fire-and-forget .catch(() => {}) with proper error handling & retry queue | frontend/src/utils/legalLibraryStorage.ts, frontend/src/hooks/useLibrarySync.ts (new) | Manual test: offline mutation -> reconnect -> server state matches |
| 1A.1.2 | Add last_synced_at timestamp to all library models | backend/database/models/personal_library.py + migration | Migration applies; timestamp updates on sync |
| 1A.1.3 | Implement conflict resolution (server-wins for highlights/notes, merge for collections) | backend/api/personal_library.py, frontend/src/utils/legalLibraryStorage.ts | Conflict test: concurrent edits resolve without data loss |
| 1A.1.4 | Add backend endpoint GET /api/v1/library/sync returning full state + ETag | backend/api/personal_library.py | Endpoint returns all 6 collections + ETag in <500ms |

### 1A.2 Highlight Anchoring Robustness
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1A.2.1 | Standardize anchor schema: {type: text|pdf, selector: TextQuoteSelector|TextPositionSelector, context_before, context_after, page?, bbox? } | backend/api/personal_library.py, frontend/src/components/library/InteractiveDocumentReader.tsx | Schema documented; existing highlights migrate |
| 1A.2.2 | Add anchor validation on create/update (verify selector matches current document text) | backend/api/personal_library.py | Invalid anchor rejected with 422; mismatch logged |
| 1A.2.3 | Add mismatch detection endpoint POST /highlights/{id}/verify | backend/api/personal_library.py | Returns {match: true|false, suggested_anchor?} |
| 1A.2.4 | Frontend: periodic verify + re-anchor UI for mismatches | frontend/src/components/library/InteractiveDocumentReader.tsx | Mismatched highlights show warning + Re-anchor action |

### 1A.3 Document Status & Content Validation
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1A.3.1 | Add verification_status enum to Document model (VERIFIED_OFFICIAL, VERIFIED_AUTHORIZED, VERIFIED_REPUTABLE_SECONDARY, UNVERIFIED, SOURCE_UNAVAILABLE, REQUIRES_REVIEW, REJECTED) | backend/database/models/document.py + migration | Migration applies; default = UNVERIFIED |
| 1A.3.2 | Add full_text_status enum (COMPLETE, PARTIAL, METADATA_ONLY, PREVIEW_ONLY) | backend/database/models/document.py + migration | Migration applies |
| 1A.3.3 | Add content_hash (SHA-256) + last_verified_at to Document | backend/database/models/document.py + migration | Hash computed on upload/process; verified timestamp updated |
| 1A.3.4 | Populate statuses for existing 28+ Bare Acts and 10+ SC judgments from authenticLegalData.ts | Seed script / backend/services/repository_service.py | All existing docs have non-UNVERIFIED status |

---

## Phase 1B -- Document Reading Experience

### 1B.1 InteractiveDocumentReader Enhancements
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1B.1.1 | Add paragraph-level navigation (prev/next paragraph buttons + keyboard shortcuts) | frontend/src/components/library/InteractiveDocumentReader.tsx | Keyboard: Alt+ArrowUp/Down navigates paragraphs |
| 1B.1.2 | Add sentence/word/paragraph highlight granularity toggle | frontend/src/components/library/InteractiveDocumentReader.tsx | Toolbar shows 3 granularity buttons; selection respects granularity |
| 1B.1.3 | Implement Search within document with match count + next/prev | frontend/src/components/library/InteractiveDocumentReader.tsx | Search input shows 3 matches; Enter navigates |
| 1B.1.4 | Add Copy with citation (appends doc title, citation, URL) | frontend/src/components/library/InteractiveDocumentReader.tsx | Copied text includes formatted citation |
| 1B.1.5 | Persist reading progress (scroll + paragraph) to backend on blur | frontend/src/components/library/InteractiveDocumentReader.tsx, backend/api/personal_library.py | Progress survives logout/login + device switch |

### 1B.2 OriginalJudgmentViewer Enhancements
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1B.2.1 | Add paragraph numbering overlay for HTML judgments | frontend/src/components/documents/OriginalJudgmentViewer.tsx | Paragraph numbers visible alongside text |
| 1B.2.2 | Add text selection -> highlight/note/bookmark actions (reuse Reader toolbar) | frontend/src/components/documents/OriginalJudgmentViewer.tsx | Selection in PDF/HTML shows same toolbar as Reader |
| 1B.2.3 | Link citations to open referenced documents when available | frontend/src/components/documents/OriginalJudgmentViewer.tsx | Click citation -> opens target doc in reader |

### 1B.3 ReaderAIDrawer Polish
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1B.3.1 | Add citation verification: AI responses must include source paragraph references | frontend/src/components/library/ReaderAIDrawer.tsx, backend/api/library_ai.py | AI response shows [12] links; click jumps to paragraph |
| 1B.3.2 | Add Explain this statute button when statute citation detected in selection | frontend/src/components/library/ReaderAIDrawer.tsx | Statute ref in selection -> button appears -> opens statute text |
| 1B.3.3 | Guard against hallucination: disable AI for docs with verification_status=UNVERIFIED | backend/api/library_ai.py | Returns 400 with Document not verified for AI analysis |

---

## Phase 1C -- Legal Library Page & Dashboard

### 1C.1 Real Database-Backed Content Counts
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1C.1.1 | Backend: GET /api/v1/library/stats returning per-section counts (total, verified, complete_text, partial, metadata_only, unverified, failed, last_ingestion) | backend/api/legal_library.py (new), backend/services/coverage_service.py (new) | JSON matches required dashboard fields |
| 1C.1.2 | Frontend: Replace hardcoded stats in ContentCoverageDashboard.tsx with live API data | frontend/src/pages/app/LegalLibraryPage.tsx, frontend/src/components/library/ContentCoverageDashboard.tsx | Dashboard shows live counts; refresh button works |
| 1C.1.3 | Add Progress to 200 indicator per section (e.g., 12/200 verified) | frontend/src/components/library/ContentCoverageDashboard.tsx | Each section shows X/200 with color coding (red/yellow/green) |
| 1C.1.4 | Add category filters + search + sort + pagination to each library tab | frontend/src/pages/app/LegalLibraryPage.tsx, backend/api/legal_library.py | Filter by court/author/date; sort by date/title; paginated (20/page) |

### 1C.2 Legal Library Data Migration
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1C.2.1 | Move hardcoded Bare Acts from authenticLegalData.ts/repository_service.py to database Document records with proper metadata | Migration script, backend/services/repository_service.py | All 28+ acts queryable via API with filters |
| 1C.2.2 | Move hardcoded SC/HC judgments to database with full text where available | Migration script | Judgments searchable via /api/v1/library/documents |
| 1C.2.3 | Create LegalBook model for law books (extends Document with ISBN, edition, TOC, chapters) | backend/database/models/legal_book.py + migration, backend/api/legal_library.py | Book reader loads TOC + chapters from DB |
| 1C.2.4 | Seed initial law books from open-access sources (8 current + 5 more) | Seed script | Books appear in Law Books tab with TOC navigation |

---

## Phase 1D -- Search & Discovery

### 1D.1 Unified Library Search
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1D.1.1 | Backend: GET /api/v1/library/search with filters (section, court, author, date_range, doc_type, verification_status, full_text_only) + full-text search via PostgreSQL tsvector on normalized_text | backend/api/legal_library.py, migration adding search_vector + GIN index | Search returns <200ms for 1000 docs; filters work |
| 1D.1.2 | Frontend: Global search bar in LegalLibraryPage header | frontend/src/pages/app/LegalLibraryPage.tsx | Search input with debounce; results update tabs |
| 1D.1.3 | Add Save search -> creates collection with auto-updating docs | frontend/src/components/library/ContentCoverageDashboard.tsx, backend/api/personal_library.py | Saved search appears as collection; new matching docs auto-added |

### 1D.2 Legal Source Discovery Integration
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1D.2.1 | Surface eCourtsIndia partner API search in LegalContentExplorerPage | frontend/src/pages/app/LegalContentExplorerPage.tsx, backend/api/ecourts.py | Search Live Courts tab works with partner API |
| 1D.2.2 | Add Import to My Library from discovery results (creates bookmark + downloads if permitted) | frontend/src/pages/app/LegalContentExplorerPage.tsx, backend/api/personal_library.py | Click import -> bookmark created; full text downloaded if authorized |

---

## Phase 1E -- My Library Polish

### 1E.1 Collections & Dossiers
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1E.1.1 | Add collection sharing (read-only link + optional expiry) | backend/api/personal_library.py, frontend/src/pages/app/MyLibraryPage.tsx | Share button generates UUID link; recipient sees read-only view |
| 1E.1.2 | Add collection export (ZIP with PDFs + annotations JSON) | backend/api/personal_library.py, frontend/src/pages/app/MyLibraryPage.tsx | Export downloads ZIP; JSON includes highlights/notes with anchors |
| 1E.1.3 | Add matter-type templates (Litigation, Advisory, Research, Compliance) | frontend/src/pages/app/MyLibraryPage.tsx | New collection dialog shows template picker |

### 1E.2 Reading History & Progress
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1E.2.1 | Reading history: group by date, show reading time, filter by section | frontend/src/pages/app/MyLibraryPage.tsx, backend/api/personal_library.py | History tab shows Today: 3 docs, 45min expandable |
| 1E.2.2 | Continue Reading card on library home (last 3 with progress) | frontend/src/pages/app/LegalLibraryPage.tsx | Home tab shows resume cards with progress bars |

---

## Phase 1F -- Testing & Deployment Readiness

### 1F.1 Test Coverage
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1F.1.1 | Backend: Unit tests for personal_library endpoints (CRUD, sync, conflicts) | backend/api/tests/test_personal_library.py | pytest backend/api/tests/test_personal_library.py -v passes |
| 1F.1.2 | Backend: Integration test for highlight anchor verification | backend/api/tests/test_highlight_anchors.py | Mismatch detection works for HTML + PDF |
| 1F.1.3 | Frontend: E2E test (Playwright) for highlight -> note -> save -> reload cycle | frontend/e2e/library-highlights.spec.ts | npx playwright test library-highlights passes |
| 1F.1.4 | Frontend: E2E test for Reader search + navigation + AI drawer | frontend/e2e/library-reader.spec.ts | Full reader flow works |

### 1F.2 Performance & Security
| Subtask | Description | Files to Modify | Verification |
|---------|-------------|-----------------|--------------|
| 1F.2.1 | Add database indexes: library_highlights(user_id, doc_id), library_notes(user_id, doc_id), documents(verification_status, full_text_status), documents(search_vector) | Migration | Query plans show index scans |
| 1F.2.2 | Add rate limiting: 60 req/min for library endpoints, 10/min for AI endpoints | backend/core/rate_limit.py, backend/api/personal_library.py, backend/api/library_ai.py | Burst requests return 429 |
| 1F.2.3 | Secure file access: signed URLs with 15-min expiry for document downloads | backend/api/documents.py | Download URL expires; direct storage access blocked |
| 1F.2.4 | Add CSP headers + frame-ancestors for PDF.js viewer | backend/main.py middleware | Security headers present in response |

### 1F.3 Deployment Verification
| Subtask | Description | Verification |
|---------|-------------|--------------|
| 1F.3.1 | Run full test suite (pytest backend/ && npm test && npx playwright test) | All green |
| 1F.3.2 | Load test: 50 concurrent users reading + highlighting | p95 < 2s for reader load |
| 1F.3.3 | Deploy to staging; smoke test all 8 library tabs + My Library | Manual checklist passes |
| 1F.3.4 | Backup/restore drill for personal library data | Restore from backup matches live |

---

## Dependency Graph (Critical Path)

```
Phase 0 (docs)
    |
    +---> Phase 1A.1 (sync reliability) ----> 1A.2 (anchors) ----> 1B.1/1B.2 (reader)
    |                                      |
    +---> Phase 1A.3 (doc status) ---------+
    |                                      |
    +---> Phase 1C.1 (stats API) <---------+
    |                     |                |
    |                     +---> 1C.2 (data migration)
    |
    +---> Phase 1D (search) ----------------+
    |
    +---> Phase 1E (My Library) ------------+
    |
    +---> Phase 1F (tests/security/deploy)
```

**Sequential order for single-stream execution**: 0 -> 1A.1 -> 1A.2 -> 1A.3 -> 1B.1 -> 1B.2 -> 1B.3 -> 1C.1 -> 1C.2 -> 1D.1 -> 1D.2 -> 1E.1 -> 1E.2 -> 1F.1 -> 1F.2 -> 1F.3

---

## Anti-Pattern Guards (Do NOT Do)

| Anti-Pattern | Prevention |
|--------------|------------|
| Hardcoding document counts in UI | All counts from /api/v1/library/stats |
| Adding columns without migration | Every schema change via Alembic migration |
| Inventing highlight anchor formats | Use standardized schema from 1A.2.1 |
| Storing user data without user_id FK | All personal library tables enforce user scoping |
| Using localStorage as source of truth | Backend is source of truth; localStorage is cache |
| Skipping verification on AI endpoints | verification_status gate on all AI calls |
| Deploying without load test | 1F.3.2 mandatory |

---

## Success Criteria for Phase 1 Completion

- [ ] All 59 existing tests + 12 new tests pass
- [ ] LegalLibraryPage shows live counts for all 8 sections
- [ ] My Library: highlights/notes persist across logout/login/device
- [ ] Reader: search, navigation, highlight granularity, AI drawer all work
- [ ] 28+ Bare Acts and 10+ SC judgments in DB with verification statuses
- [ ] eCourts partner API search integrated in discovery
- [ ] Deployment to staging succeeds; smoke test passes
- [ ] No critical/security issues in dependency scan

---

## Next Phase (Phase 2) Preview

*Not part of this plan -- for reference only.*

- Build ingestion pipeline for thousands of documents
- Populate each section toward 200 verified documents
- Schedule incremental updates for legislation/judgments
- Advanced AI features (precedent mapping, argument extraction)

---

*Plan generated from codebase analysis. All file paths and model names verified against current repository state.*
