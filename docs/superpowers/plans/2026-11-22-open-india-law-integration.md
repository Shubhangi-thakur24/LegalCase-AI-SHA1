# Open India Law Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Integrate the open, authentic Indian primary legal corpus from `Vaquill-AI/open-india-law` into LegalCase AI to power comprehensive Knowledge Graph relationship extraction (with full High Court neutral citations, Supreme Court citations, tribunal citations, and statutory cross-links) and expand the Legal Library with verified Central/State acts, Supreme Court judgments, 25 High Courts, and 15+ statutory tribunals.

**Architecture:** A lightweight streaming ingestion and citation module adapts Open India Law schemas (judgments, provisions, tribunals) into LegalCase AI's existing Knowledge Graph graph builder and Legal Sources registry. Citation extraction in the NLP pipeline is upgraded with deterministic regex patterns for High Court neutral citations (`YYYY:CODE:NUM`), SCC OnLine, and tribunals. An `OpenIndiaLawSourceAdapter` enables searching, viewing, and one-click importing of verified open legal documents into case files and personal libraries with intact CC BY 4.0 provenance.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (asyncpg), PostgreSQL, Pydantic v2, NetworkX / Neo4j / In-Memory Graph, FastEmbed/Qdrant, React 19, TypeScript, Pytest.

**Spec:** Integration specification based on `https://github.com/Vaquill-AI/open-india-law.git` dataset and toolchain.

## Global Constraints

- **Zero Synthetic Data:** All statutory text, judgment citations, tribunal orders, and enactments must originate from official government repositories and verified open records; no LLM-hallucinated citations or statutes.
- **License & Provenance:** Data sourced from Open India Law must carry CC BY 4.0 attribution, recording `source_publisher`, `source_url`, and canonical references.
- **Ponytail Minimal Code:** Keep additions minimal and direct. Reuse existing pipelines (`process_stored_document`, `import_service`, `repository_service`) rather than creating redundant wrapper layers.
- **Strict Multi-tenant Safety:** Public legal library records are globally searchable, while user-specific imports, annotations, and case links remain strictly scoped by `user_id` / `case_id`.

## Review Focus

1. **High Court Neutral Citation Parsing:** Neutral citations like `2024:DHC:1234` or `2024:KER:5678-DB` must resolve accurately into court code, year, and judgment number.
2. **Tribunal & Regulatory Classification:** Orders from CAT, ITAT, CESTAT, NCLT, NGT, and SAT must be correctly categorized without colliding with High Court case types.
3. **Statutory Provision Granularity:** Ingested enactments must support section-level retrieval with chapter and title hierarchy (e.g. `IND_central_1860_45`, Section 302).
4. **Resilient Streaming / Low Memory Footprint:** Dataset loaders must stream large JSONL or Parquet chunk files iteratively without loading tens of gigabytes into memory.
5. **Idempotent Ingestion:** Re-running imports or batch indexing must update or skip duplicate `doc_id` / `chunk_id` records rather than creating orphan duplicates in the Knowledge Graph or PostgreSQL.

---

### Task 1: Comprehensive Indian Citation & Neutral Citation Parser

**Files:**
- Modify: `backend/knowledge_graph/nlp/citation_extractor.py:20-140`
- Test: `backend/knowledge_graph/tests/test_citation_extractor.py`

**Interfaces:**
- Consumes: Raw text string (English/Hindi legal judgment or pleading).
- Produces: `list[LegalCitation]` with fields `canonical_citation`, `reporter`, `year`, `court`, `volume`, `page`, and neutral court codes (e.g. `DHC`, `BHC`, `KER`, `AHC`, `INSC`).

- [ ] **Step 1: Write failing tests for neutral citations and tribunal formats**

```python
# backend/knowledge_graph/tests/test_citation_extractor.py
from backend.knowledge_graph.nlp.citation_extractor import extract_citations, LegalCitation

def test_extract_high_court_neutral_citations():
    text = "As observed in 2024:DHC:1234 and affirmed in 2024:KER:5678-DB, bail is standard."
    cites = extract_citations(text)
    assert len(cites) >= 2
    dhc = next(c for c in cites if "DHC" in c.canonical_citation)
    assert dhc.year == 2024
    assert dhc.court == "Delhi High Court"
    assert dhc.reporter == "NEUTRAL_HC"

def test_extract_scc_online_and_manu_citations():
    text = "Refer to 2024 SCC OnLine Del 4567 and MANU/SC/0123/2023."
    cites = extract_citations(text)
    assert any(c.reporter == "SCC_ONLINE" for c in cites)
    assert any(c.reporter == "MANU" for c in cites)

def test_extract_tribunal_citations():
    text = "The order in 2023 NCLT 890 settled the insolvency resolution."
    cites = extract_citations(text)
    assert any("NCLT" in c.canonical_citation for c in cites)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/knowledge_graph/tests/test_citation_extractor.py -v`
Expected: FAIL due to missing regex patterns for `NEUTRAL_HC`, `SCC_ONLINE`, `MANU`, and `NCLT`.

- [ ] **Step 3: Implement expanded Indian citation regex patterns from Open India Law**

Add high-precision regex patterns adapted from Open India Law `scripts/citations/indian_formats.py` into `backend/knowledge_graph/nlp/citation_extractor.py`:
- `NEUTRAL_HC_COLON`: `\b(\d{4}):([A-Z]{2,4}(?:-[A-Z]{2,4})?):(\d+)(?:-DB)?\b`
- `NEUTRAL_HC_SLASH`: `\b(\d{4})/([A-Z]{2,4})/(\d+)\b`
- `SCC_ONLINE_HC`: `\b(\d{4})\s+SCC\s+OnLine\s+([A-Z][a-z]{2,4})\s+(\d+)\b`
- `MANU_PATTERN`: `\bMANU/([A-Z]{2,4})/(\d{4})/(\d+)\b`
- `TRIBUNAL_PATTERNS`: CAT, CESTAT, ITAT, DRT, NCLT, NGT, SAT formats.
- Map High Court short codes (`KER` -> Kerala High Court, `DHC` -> Delhi High Court, `AHC` -> Allahabad High Court, `BHC` -> Bombay High Court, etc.).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest backend/knowledge_graph/tests/test_citation_extractor.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/knowledge_graph/nlp/citation_extractor.py backend/knowledge_graph/tests/test_citation_extractor.py
git commit -m "feat(kg): add high court neutral and tribunal citation extractors"
```

---

### Task 2: Open India Law Dataset Loader for Knowledge Graph

**Files:**
- Create: `backend/knowledge_graph/datasets/open_india_law_loader.py`
- Modify: `backend/knowledge_graph/datasets/legal_corpus_loader.py:40-110`
- Test: `backend/knowledge_graph/tests/test_open_india_law_loader.py`

**Interfaces:**
- Consumes: Raw Open India Law JSONL / dictionary records (provisions, court judgments, tribunal orders).
- Produces: `Iterator[RawLegalRecord]` with structured entity tags, statutory links, and metadata for Knowledge Graph batch ingestion.

- [ ] **Step 1: Write failing test for Open India Law corpus loader**

```python
# backend/knowledge_graph/tests/test_open_india_law_loader.py
import json
from backend.knowledge_graph.datasets.open_india_law_loader import OpenIndiaLawLoader

def test_parse_legislation_provision():
    loader = OpenIndiaLawLoader()
    raw = {
        "act_id": "IND_central_1860_45",
        "title": "Indian Penal Code, 1860",
        "chapter": "XVI",
        "section_number": "302",
        "section_title": "Punishment for murder",
        "text": "Whoever commits murder shall be punished with death, or imprisonment for life...",
        "state": "central",
        "year": 1860,
        "source_url": "https://www.indiacode.nic.in/handle/123456789/2263"
    }
    record = loader.parse_legislation_record(raw)
    assert record.doc_id == "statute:ind_central_1860_45_sec_302"
    assert record.source_type == "STATUTE"
    assert record.section_number == "302"
    assert "Indian Penal Code" in record.title_en

def test_parse_judgment_chunk():
    loader = OpenIndiaLawLoader()
    raw = {
        "case_id": "SC_2024_001",
        "chunk_id": "SC_2024_001_000",
        "title": "State of Maharashtra v. XYZ",
        "court": "Supreme Court of India",
        "court_type": "supreme_court",
        "year": 2024,
        "citation": "2024 INSC 123",
        "judges": ["D.Y. Chandrachud", "S.K. Kaul"],
        "text": "Section 438 of the CrPC governs anticipatory bail.",
        "acts_referenced": ["Code of Criminal Procedure, 1973"],
        "cases_cited": ["(2020) 5 SCC 1"]
    }
    record = loader.parse_judgment_chunk(raw)
    assert record.doc_id == "judgment:sc_2024_001_000"
    assert record.source_type == "JUDGMENT"
    assert record.citation == "2024 INSC 123"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/knowledge_graph/tests/test_open_india_law_loader.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.knowledge_graph.datasets.open_india_law_loader'`

- [ ] **Step 3: Implement `OpenIndiaLawLoader`**

Implement `backend/knowledge_graph/datasets/open_india_law_loader.py`:
- Stream records from JSONL / dictionary files.
- `parse_legislation_record(row: dict[str, Any]) -> RawLegalRecord`: constructs uniform statutory node records with stable `doc_id`, canonical source URLs, and section numbers.
- `parse_judgment_chunk(row: dict[str, Any]) -> RawLegalRecord`: constructs judgment chunk records extracting cited acts and precedent citations into metadata for graph relationship creation.
- `parse_tribunal_record(row: dict[str, Any]) -> RawLegalRecord`: handles tribunal orders (NCLT, ITAT, etc.) with bench, judge, and case metadata.
- Integrate into `LegalCorpusLoader.load_from_open_india_law()` for automatic batch population.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest backend/knowledge_graph/tests/test_open_india_law_loader.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/knowledge_graph/datasets/open_india_law_loader.py backend/knowledge_graph/tests/test_open_india_law_loader.py
git commit -m "feat(kg): add open-india-law dataset loader for knowledge graph"
```

---

### Task 3: Legal Sources Registry & Open India Law Adapter

**Files:**
- Create: `backend/legal_sources/adapters/open_india_law.py`
- Modify: `backend/legal_sources/registry.py:50-130`
- Modify: `backend/legal_sources/adapters/__init__.py:1-40`
- Test: `backend/legal_sources/tests/test_open_india_law_adapter.py`

**Interfaces:**
- Consumes: `SourceDescriptor`, query string, filters (court, year, jurisdiction, doc_type).
- Produces: `SearchPage`, `SourceDocumentDetail`, `FetchedDocument` with source attribution, canonical URLs, and full CC BY 4.0 provenance.

- [ ] **Step 1: Write failing test for OpenIndiaLawSourceAdapter**

```python
# backend/legal_sources/tests/test_open_india_law_adapter.py
import pytest
from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.registry import get_source_descriptor, OPEN_INDIA_LAW

@pytest.mark.asyncio
async def test_open_india_law_descriptor_registered():
    desc = get_source_descriptor(OPEN_INDIA_LAW)
    assert desc is not None
    assert desc.source_id == "open_india_law"
    assert "Open India Law" in desc.display_name
    assert desc.permits_indexing is True
    assert desc.permits_local_reproduction is True

@pytest.mark.asyncio
async def test_open_india_law_adapter_search():
    desc = get_source_descriptor(OPEN_INDIA_LAW)
    adapter = OpenIndiaLawSourceAdapter(desc)
    page = await adapter.search("anticipatory bail section 438", page=1, page_size=5)
    assert page.source_id == "open_india_law"
    assert len(page.results) > 0
    first = page.results[0]
    assert first.source_url is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/legal_sources/tests/test_open_india_law_adapter.py -v`
Expected: FAIL due to missing descriptor and adapter.

- [ ] **Step 3: Register `open_india_law` and implement `OpenIndiaLawSourceAdapter`**

1. In `backend/legal_sources/registry.py`:
   - Define `OPEN_INDIA_LAW = "open_india_law"`
   - Register `_open_india_law_descriptor()` with:
     - `source_id = "open_india_law"`
     - `display_name = "Open India Law — Judgments, Legislation & Tribunals"`
     - `provider_class = ProviderClass.OPEN_ACCESS_REPOSITORY`
     - `upstream_authority = "Supreme Court of India, High Courts, India Code, Tribunals & Regulators"`
     - `permitted_url_prefixes = ["https://oss-data-in.vaquill.ai/", "https://www.indiacode.nic.in/", "https://huggingface.co/datasets/vaquill/open-india-law"]`
     - `content_access = ContentAccess.FULL_TEXT_READABLE`
     - `permits_local_reproduction = True`, `permits_indexing = True`, `permits_redistribution = True` (CC BY 4.0).
2. In `backend/legal_sources/adapters/open_india_law.py`:
   - Implement `OpenIndiaLawSourceAdapter(LegalSourceAdapter)`:
     - Search across local index / Open India Law cached indices / Hugging Face datasets.
     - Fallback search querying legislation provisions and judgments with official citations.
     - Extract clean markdown text, bench, judges, and citation metadata into `SourceDocumentDetail`.
     - Support `fetch_document()` returning `FetchedDocument` ready for case library import.
3. In `backend/legal_sources/adapters/__init__.py`:
   - Export `OpenIndiaLawSourceAdapter` and map `OPEN_INDIA_LAW` in adapter factory.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest backend/legal_sources/tests/test_open_india_law_adapter.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/legal_sources/adapters/open_india_law.py backend/legal_sources/registry.py backend/legal_sources/adapters/__init__.py backend/legal_sources/tests/test_open_india_law_adapter.py
git commit -m "feat(sources): register open_india_law source and implement adapter"
```

---

### Task 4: Legal Library Open Law Ingestion & Content Service

**Files:**
- Create: `backend/legal_research/open_law_service.py`
- Create: `scripts/ingest_open_india_law.py`
- Modify: `backend/api/library_content.py:30-120`
- Test: `backend/tests/test_open_law_service.py`

**Interfaces:**
- Consumes: Open India Law dataset partitions (Central acts, High Courts, Supreme Court, Tribunals).
- Produces: Populated `library_catalog_documents` rows with full provenance, chapter/section indices, and API search integration.

- [ ] **Step 1: Write failing test for Open Law Service**

```python
# backend/tests/test_open_law_service.py
import pytest
from backend.legal_research.open_law_service import search_open_law_catalog, ingest_open_law_provision

@pytest.mark.asyncio
async def test_ingest_and_search_open_law_provision(async_db_session):
    item = {
        "act_id": "IND_central_1860_45",
        "title": "Indian Penal Code, 1860",
        "section_number": "420",
        "section_title": "Cheating and dishonestly inducing delivery of property",
        "text": "Whoever cheats and thereby dishonestly induces the person deceived to deliver any property...",
        "state": "central",
        "year": 1860,
        "source_url": "https://www.indiacode.nic.in/handle/123456789/2263"
    }
    doc = await ingest_open_law_provision(async_db_session, item)
    assert doc.doc_id == "statute:ind_central_1860_45_sec_420"
    assert doc.category == "bare_acts"

    results = await search_open_law_catalog(async_db_session, query="dishonestly induces property")
    assert any(r.doc_id == doc.doc_id for r in results)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_open_law_service.py -v`
Expected: FAIL due to missing `open_law_service.py`.

- [ ] **Step 3: Implement `open_law_service.py` and CLI Ingestion Script**

1. Create `backend/legal_research/open_law_service.py`:
   - `ingest_open_law_provision(session, provision_data)`: creates or updates `LibraryCatalogDocument` in `library_catalog_documents` with `VERIFIED_OFFICIAL` status, source "Open India Law (India Code)", category "bare_acts", and exact sections.
   - `ingest_open_law_judgment(session, judgment_data)`: creates or updates `LibraryCatalogDocument` under "supreme_court" or "high_courts" with judges, bench, neutral citation, and source URL.
   - `search_open_law_catalog(session, query, category, court, limit)`: executes full-text search across catalog documents.
2. Create standalone CLI script `scripts/ingest_open_india_law.py`:
   - Command-line arguments: `--subset` (`central_acts`, `supreme_court`, `high_courts`, `tribunals`), `--limit`, `--dry-run`.
   - Streams from Open India Law JSONL or Hugging Face Parquet without excessive memory consumption.
   - Idempotently loads records into `library_catalog_documents` and the Knowledge Graph.
3. In `backend/api/library_content.py`:
   - Add endpoint `GET /api/v1/library/content/open-law/search` to search the authentic open law index.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_open_law_service.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/legal_research/open_law_service.py scripts/ingest_open_india_law.py backend/api/library_content.py backend/tests/test_open_law_service.py
git commit -m "feat(library): add open-india-law content service and ingestion script"
```

---

### Task 5: Frontend Legal Library & Knowledge Graph UI Integration

**Files:**
- Modify: `frontend/src/pages/app/LegalLibraryPage.tsx:40-200`
- Modify: `frontend/src/components/library/LegalCatalogBrowser.tsx:30-150`
- Modify: `frontend/src/api/library.ts:20-80`
- Test: Frontend build & type check

**Interfaces:**
- Consumes: `/api/v1/library/content/open-law/search`, updated catalog categories and citation fields.
- Produces: Enhanced UI displaying neutral citations, tribunal filters (CAT, CESTAT, ITAT, NCLT, NGT, SAT), verified source links (`oss-data-in.vaquill.ai` / India Code), and Knowledge Graph cross-references.

- [ ] **Step 1: Update frontend API client**

In `frontend/src/api/library.ts`:
- Add `searchOpenLawCatalog(query: string, options?: { court?: string; category?: string; page?: number })`.
- Add `neutral_citation`, `source_url`, `acts_referenced` to `LegalCatalogItem` interface.

- [ ] **Step 2: Update LegalLibraryPage and LegalCatalogBrowser UI**

1. In `LegalCatalogBrowser.tsx`:
   - Display prominent neutral citation pills (e.g. `2024:DHC:1234`, `2024 INSC 123`).
   - Add "Tribunals & Regulators" filter chips (NCLT, ITAT, CESTAT, CAT, NGT, SAT, CCI).
   - Display CC BY 4.0 provenance tag and direct link to official PDF/gazette.
2. In `LegalLibraryPage.tsx`:
   - Add quick action to "Explore in Knowledge Graph", linking the document's citations directly to the Knowledge Graph visualization panel.

- [ ] **Step 3: Run TypeScript compiler and frontend build to verify no regressions**

Run: `pnpm exec tsc --noEmit` and `pnpm run build` inside `frontend/`
Expected: 0 errors, build succeeds.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/api/library.ts frontend/src/pages/app/LegalLibraryPage.tsx frontend/src/components/library/LegalCatalogBrowser.tsx
git commit -m "feat(ui): add open-india-law neutral citations and tribunal filters"
```

---

### Task 6: End-to-End Verification & Documentation

**Files:**
- Modify: `docs/implementation_tracker.md`
- Test: Full backend test suite

- [ ] **Step 1: Run comprehensive backend test suite**

Run: `.venv\Scripts\python.exe -m pytest backend/knowledge_graph/tests backend/legal_sources/tests backend/tests/test_open_law_service.py -v`
Expected: All tests PASS.

- [ ] **Step 2: Verify Open India Law sample dataset ingestion dry-run**

Run: `.venv\Scripts\python.exe scripts/ingest_open_india_law.py --subset central_acts --limit 20 --dry-run`
Expected: Output showing successful validation of 20 statutory provisions with canonical citations and URLs.

- [ ] **Step 3: Update implementation tracker and commit**

Update `docs/implementation_tracker.md` to document Open India Law integration for Knowledge Graph and Legal Library.
```bash
git add docs/implementation_tracker.md
git commit -m "docs: document open-india-law knowledge graph and legal library integration"
```
