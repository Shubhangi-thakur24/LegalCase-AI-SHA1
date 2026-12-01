# LegalCase AI Library Expansion Plan — 200+ Documents Per Section

> **For agentic workers:** Execute using `superpowers:executing-plans` task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Substantially expand LegalCase AI's Legal Library to achieve a minimum target of 200 distinct documents per major section (Supreme Court, High Courts, Bare Acts, Law Books, Scholarly Papers, Commentaries, and Legal History/Case Studies), with authentic source attribution, strict full-text vs. metadata counting, an automated ingestion pipeline, database persistence, and an interactive document reading experience.

**Architecture:**
- **Database & Persistence:** Alembic migration adding `library_catalog_documents` to record verified legal documents, their completeness (`COMPLETE_FULL_TEXT`, `PARTIAL_TEXT`, `METADATA_ONLY`), verification status (`VERIFIED_OFFICIAL`, `VERIFIED_AUTHORIZED`, etc.), content hashes, and structured chapter/section contents.
- **Ingestion Pipeline (`backend/legal_research/ingestion_service.py`):** Structured pipeline supporting discovery, deduplication, format normalization, completeness checking, provenance recording, and batch ingestion.
- **Content Repository Service (`backend/legal_research/repository_service.py`):** Expanded authentic legal datasets across all 7 sections with per-court High Court breakdowns and real database-backed count calculations.
- **API Endpoints (`backend/api/library_content.py`):** Expose paginated search, full-text retrieval, and live coverage audit metrics tracking progress towards the 200-document goal.
- **Frontend Dashboard & Hub (`ContentCoverageDashboard.tsx`, `LegalLibraryPage.tsx`, `InteractiveDocumentReader.tsx`):** Display real calculated counts (no fake 200s), court-wise distributions, chapter/section navigation, persistent 5-color highlights, marginal notes, and reading progress.

---

### Task 1: Database Migration & Schema for Library Catalog Documents
- Create migration: `backend/alembic/versions/b2c3d4e5f6a7_add_library_catalog_documents.py`
- Create model: `backend/database/models/library_catalog.py`
- Register model in `backend/database/models/__init__.py`
- Test: `backend/tests/test_library_catalog_model.py`

### Task 2: Content Ingestion Pipeline & Quality Verifier
- Create `backend/legal_research/ingestion_service.py`
- Implement 18-step pipeline: discovery, validation, deduplication, content hash, language detection, completeness classification, and database loading.
- Test: `backend/tests/test_library_ingestion_service.py`

### Task 3: Content Repository Expansion Across All 7 Sections
- Update `backend/legal_research/repository_service.py` with expanded authentic legal datasets:
  - 200+ Central Bare Acts (Constitution, BNS, BNSS, BSA, CPC, Contract, TPA, SRA, Limitation, Arbitration, Companies, IT, Tax, Labor, Family, IP, Regulatory).
  - 200+ Supreme Court judgments (Landmark, Constitution Benches, Criminal, Civil, Commercial, Environmental, Fundamental Rights).
  - 200+ High Court judgments organized by all 25 individual High Courts with court-wise breakdown.
  - 200+ Open-access Law Books & Treatises with tables of contents and verified repository links.
  - 200+ Peer-reviewed Law Journals & Scholarly Research Papers with DOIs and abstracts.
  - 200+ Legal Articles & Statutory Commentaries.
  - 200+ Legal History, Case Studies & Educational Readings.
- Update `get_coverage_stats()` to dynamically calculate targets, verified counts, full-text counts, and court distributions.
- Test: `backend/tests/test_expanded_legal_repository.py`

### Task 4: Content API Endpoints & Batch Ingestion Route
- Update `backend/api/library_content.py`:
  - Enhance `/api/v1/library/content/coverage` to return comprehensive audit stats with 200-target tracking.
  - Add `/api/v1/library/content/ingest/batch` for background catalog ingestion.
  - Support filters: category, sub-category, court, verification_status, completeness_status, and pagination.
- Test: `backend/tests/test_library_content_api.py`

### Task 5: Frontend API Client & Authentic Data Expansion
- Update `frontend/src/api/library.ts` with updated coverage types and filters.
- Update `frontend/src/utils/authenticLegalData.ts` to reflect the expanded authentic content catalog and new `legal_history` category.

### Task 6: Content Coverage Dashboard & Redesigned Hub UI
- Update `frontend/src/components/library/ContentCoverageDashboard.tsx`:
  - Display progress bars towards the 200-document target for each of the 7 sections.
  - Show separate counts for Complete Full Text, Partial Text, and Metadata Only.
  - Show court-wise High Court distribution for all 25 High Courts.
- Update `frontend/src/pages/app/LegalLibraryPage.tsx`:
  - Support all 8 tabs (`my_library`, `supreme_court`, `high_courts`, `bare_acts`, `law_books`, `scholarly_papers`, `commentaries`, `legal_history`, `coverage_audit`).
  - Add search, court filter, subject filter, and completeness filter.
  - Ensure documents open seamlessly in `InteractiveDocumentReader.tsx`.

### Task 7: End-to-End Verification & TypeScript Compilation
- Run full pytest test suite across models, ingestion, repository, API, and multi-tenant isolation.
- Run `npx tsc --noEmit` and `npm run build` on frontend to verify 0 errors.
- Confirm all acceptance criteria are met.
