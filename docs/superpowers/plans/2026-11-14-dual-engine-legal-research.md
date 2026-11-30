# Dual-Engine Legal Research Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a dual-engine legal research system providing free live legal search (Indian Kanoon & India Code) alongside the commercial eCourts Partner API, complete with AI synthesis over retrieved evidence, substantive holding excerpts, direct official links, one-click case import, and transparent credential disclosures.

**Architecture:** A unified dual-engine pipeline inside `backend/legal_sources` leveraging existing `backend/web_research/connectors/` for open legal searches without requiring API keys, gracefully falling back with informational warnings when `ECOURTSINDIA_API_KEY` is unconfigured, and synthesizing grounded legal overviews with zero hallucinations.

**Tech Stack:** Python 3.11, FastAPI, BeautifulSoup4, HTTPX, Pydantic v2, React, TypeScript, TailwindCSS.

**Spec:** [docs/superpowers/specs/2026-11-14-dual-engine-legal-research-design.md](file:///c:/Users/HP/OneDrive/Desktop/LegalCase/docs/superpowers/specs/2026-11-14-dual-engine-legal-research-design.md)

## Global Constraints
- Maximum 10–50 lines of clean glue code per component following Ponytail simplicity rules; avoid redundant abstraction layers.
- Strictly zero synthetic or hallucinated judgments, citations, or statutory provisions.
- Do not bypass CAPTCHAs or Cloudflare on government portals (`sci.gov.in`, `ecourts.gov.in`); use accessible endpoints (`indiankanoon.org`, `indiacode.nic.in`).
- Non-blocking credential notices: missing `ECOURTSINDIA_API_KEY` must never fail or block public search.

## Review Focus
1. **Empty Query & Empty Evidence Handling**: Query returning zero hits must yield an honest empty state with `answer: null`, never simulated cases.
2. **Rate Limits & Error Degradation**: When external services return 429 or timeout, return friendly warnings without crashing the search endpoint.
3. **Citation & Link Integrity**: Every source URL must point to a valid canonical document link (`/doc/{id}/` or `indiacode.nic.in`), never `None` or placeholder strings.
4. **Document Import Format**: Full text fetched for case import must be clean text with a valid SHA-256 checksum and correct metadata.
5. **Credential Transparency**: Warning must explicitly explain how to set `ECOURTSINDIA_API_KEY` in `.env` if court dockets are wanted.

---

### Task 1: Enhance Indian Kanoon Connector for Snippets and Full Text Fetch

**Files:**
- Modify: `backend/web_research/connectors/indian_kanoon.py`
- Test: `backend/web_research/tests/test_indian_kanoon_snippets.py`

- [ ] **Step 1: Write failing unit test for Indian Kanoon snippet parsing**
  Create `backend/web_research/tests/test_indian_kanoon_snippets.py` with mock HTML response containing `<div class="result">` with title, link, and excerpt text, asserting that `search()` returns `SearchResult` with non-empty `snippet` and metadata.
- [ ] **Step 2: Run test to verify failure**
  Run `pytest backend/web_research/tests/test_indian_kanoon_snippets.py` and confirm it fails because `snippet` is currently `None`.
- [ ] **Step 3: Update `IndianKanoonConnector.search()` to extract snippets**
  In `backend/web_research/connectors/indian_kanoon.py`, parse the snippet from each search hit element (extracting text under the result title) and populate `SearchResult.snippet`.
- [ ] **Step 4: Verify test passes**
  Run `pytest backend/web_research/tests/test_indian_kanoon_snippets.py` and verify all assertions pass.
- [ ] **Step 5: Commit changes**
  Commit Task 1 changes with git.

---

### Task 2: Create Open Legal Source Adapter and Update Registry

**Files:**
- Create: `backend/legal_sources/adapters/open_legal.py`
- Modify: `backend/legal_sources/registry.py`
- Modify: `backend/legal_sources/adapters/__init__.py`
- Test: `tests/test_open_legal_adapter.py`

- [ ] **Step 1: Write failing test for OpenLegalSourceAdapter**
  Create `tests/test_open_legal_adapter.py` testing that `OpenLegalSourceAdapter`:
  - Returns `SearchPage` with populated `SourceDocumentSummary` objects (title, URL, excerpt, court, citation).
  - Has `permits_import = True` and successfully executes `fetch_document(ref)` returning `FetchedDocument` with text and sha256 checksum.
- [ ] **Step 2: Run test to verify failure**
  Run `pytest tests/test_open_legal_adapter.py` and confirm failure (module not found).
- [ ] **Step 3: Implement `OpenLegalSourceAdapter`**
  In `backend/legal_sources/adapters/open_legal.py`:
  - Implement `search()`, `read_document()`, and `fetch_document()` wrapping `IndianKanoonConnector` and `IndiaCodeConnector`.
  - Format `SourceDocumentSummary` with authentic URLs and extracted snippets.
- [ ] **Step 4: Register in `backend/legal_sources/registry.py` & `adapters/__init__.py`**
  - Register `indian_kanoon` and `india_code_live` descriptors as public search sources.
  - Exclude static `OfficialLinkAdapter` cards from live search results so they do not pollute the result list.
- [ ] **Step 5: Verify test passes**
  Run `pytest tests/test_open_legal_adapter.py` and verify passing status.
- [ ] **Step 6: Commit changes**
  Commit Task 2 changes with git.

---

### Task 3: Legal Sources Search API Credential Disclosure & AI Synthesis

**Files:**
- Modify: `backend/api/legal_sources.py`
- Modify: `backend/schemas/legal_sources.py`
- Modify: `backend/core/config.py`
- Test: `tests/test_legal_sources_search_api.py`

- [ ] **Step 1: Write failing test for Search API with Synthesis and Credential Notice**
  In `tests/test_legal_sources_search_api.py`, test that:
  - Calling `POST /api/v1/legal-sources/search` with unconfigured eCourts returns 200 OK with `warnings` containing the eCourts credential disclosure.
  - When `generate_answer=True` and documents exist, returns structured `answer` and `sections`.
  - When zero documents exist, returns `answer=None` with strict anti-hallucination outcome `"no_evidence"`.
- [ ] **Step 2: Run test to verify failure**
  Run `pytest tests/test_legal_sources_search_api.py` and verify failure.
- [ ] **Step 3: Update `backend/schemas/legal_sources.py`**
  Add `generate_answer: bool = False` to `SourceSearchRequest`.
  Add `answer: Optional[str] = None` and `sections: Optional[dict[str, str]] = None` to `LegalSourceSearchResponse`.
- [ ] **Step 4: Update `backend/api/legal_sources.py`**
  - In `search_legal_sources`, if `ecourtsindia_cases` is unconfigured, record a helpful notice in `warnings`.
  - If `payload.generate_answer` is True and results exist, use `WebSynthesizer` or LLM with zero-hallucination prompt to synthesize an answer. If no results exist, return `answer=None`.
- [ ] **Step 5: Verify tests pass**
  Run `pytest tests/test_legal_sources_search_api.py` and ensure tests pass.
- [ ] **Step 6: Commit changes**
  Commit Task 3 changes with git.

---

### Task 4: Frontend API Client and Schema Updates

**Files:**
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/research.ts`
- Modify: `frontend/src/api/legalSources.ts`

- [ ] **Step 1: Update TypeScript interfaces in `frontend/src/api/research.ts`**
  Update `researchApi.search` return type to include:
  `{ results: ResearchResult[], answer?: string | null, sections?: Record<string, string>, warnings: string[], sourcesSkipped: Record<string, string> }`.
- [ ] **Step 2: Update `legalSourcesApi.importDocument` parameter handling**
  Ensure document imports support `indian_kanoon` and `india_code_live` source IDs.
- [ ] **Step 3: Check TypeScript compilation**
  Run `npm run build` or `npx tsc --noEmit` in `frontend/` to verify type compatibility.
- [ ] **Step 4: Commit changes**
  Commit Task 4 changes with git.

---

### Task 5: Enhance Research UI (AI Summary, Credential Banner, Holding Excerpts, Case Import)

**Files:**
- Modify: `frontend/src/pages/app/ResearchPage.tsx`
- Modify: `frontend/src/pages/app/SupremeCourtJudgementsPage.tsx`

- [ ] **Step 1: Add Credential Notice Banner to `ResearchPage.tsx`**
  Display an informative alert when `warnings` indicate eCourts partner API is unconfigured:
  *"eCourts Commercial Partner API is unconfigured (requires `ECOURTSINDIA_API_KEY` in `.env`). Showing verified authorities from open legal sources."*
- [ ] **Step 2: Add AI Synthesis Summary Card to `ResearchPage.tsx`**
  Render the synthesized answer (Short Answer, Legal Principles, Supporting Sources) with citation badges matching `[1]`, `[2]`.
- [ ] **Step 3: Add "Import to Case" button on `ResearchPage.tsx` source cards**
  Add an "Import to Case" button opening a case selector modal to import the judgment directly into an active case document library.
- [ ] **Step 4: Update `SupremeCourtJudgementsPage.tsx`**
  Ensure live search uses open legal search hits with holding excerpts and functional import.
- [ ] **Step 5: Verify frontend build**
  Run frontend build to confirm zero TypeScript or JSX errors.
- [ ] **Step 6: Commit changes**
  Commit Task 5 changes with git.

---

### Task 6: Full Integration and Verification

**Files:**
- Run: `pytest` on all legal sources and web research tests.
- Verify end-to-end flow with simulated searches.

- [ ] **Step 1: Run comprehensive backend test suite**
  Execute `pytest tests/test_open_legal_adapter.py tests/test_legal_sources_search_api.py backend/web_research/tests/`.
- [ ] **Step 2: Verify zero-synthetic answer behavior on empty queries**
  Confirm queries with no matches return honest empty states without simulated text.
- [ ] **Step 3: Verify documentation and configuration guide**
  Update `.env.example` with clear instructions on `ECOURTSINDIA_API_KEY` vs. open legal search.
- [ ] **Step 4: Final commit and summary**
  Ensure working directory is clean and report results.
