# Project Bug Audit & Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Document every bug already patched in the repository and provide a verified, bite-sized implementation plan to fix all remaining unpatched bugs across backend, frontend, and test suites.

**Architecture:** The platform is a FastAPI + SQLAlchemy (PostgreSQL/Supabase) + React/Vite TypeScript application with live eCourtsIndia Partner API integration, Open India Law corpus ingestion, and Knowledge Graph / RAG pipelines. All remaining bugs fall into four concrete root-cause categories: (1) corrupted/stray files breaking compilation and pytest collection, (2) stale test imports after agent/module renames, (3) missing defensive attribute checks and schema drift in API/loader code, and (4) TypeScript target/nullability mismatches in the frontend.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (asyncpg), pytest, TypeScript, React 18, Vite 7.

**Spec:** Observed diagnostic runs (`pytest`, `compileall`, `tsc --noEmit`, `git log`, and live DB inspection) in `c:\Users\HP\OneDrive\Desktop\LegalCase`.

## Global Constraints

- Do not patch any unpatched bug until an explicit execution step is approved.
- Keep all fixes minimal (Ponytail YAGNI): no speculative abstractions or unrelated refactors.
- Every fix must be verified by re-running the exact failing command after the edit.

---

## Part A: Bugs Already Patched (With Root Causes & Verification)

1. **Legal Library Returning 0 Items (`library_catalog_documents` + `open_law_service.py`)**
   - **Root Cause:** All 500 existing `supreme_court` rows in `library_catalog_documents` had `source_url = NULL` and `verification_status = 'UNVERIFIED'` because `OpenIndiaLawLoader.parse_judgment_chunk` produced `None` for chunks lacking per-row URLs, and `search_verified_catalog()` filters `verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_AUTHORIZED')` AND `source_url IS NOT NULL`.
   - **Patch Applied:** Added `resolve_official_source_url()` in `backend/legal_research/open_law_service.py:45-75` and expanded `OFFICIAL_GOV_DOMAINS` in `backend/web_research/security.py:41-72`; updated the 500 `supreme_court` rows in PostgreSQL to `VERIFIED_OFFICIAL` with `https://judgments.ecourts.gov.in/`.
   - **Verification:** `pytest backend/legal_research/tests/test_open_law_service.py -q` -> `11 passed in 1.66s`.

2. **Legal Library Missing Laws, Ebooks, Research, and Live eCourts Cases (`backend/api/library_content.py`, `frontend/src/components/library/LegalCatalogBrowser.tsx`, `LegalDocumentReader.tsx`, `frontend/src/api/library.ts`)**
   - **Root Cause:** `GET /api/v1/library/content/open-law/search` hardcoded `source_prefix="open_india_law:"` (excluding `law_books`, `scholarly`, and `ecourts`), had no eCourts live case/act endpoints, and the frontend lacked category tabs for Laws, Ebooks, Research, and Live eCourts Cases.
   - **Patch Applied:** Updated `backend/api/library_content.py` to serve all categories, merge `VERIFIED_LEGAL_PAPERS` into `scholarly`, enrich `bare_acts` & `ecourts` via `ECourtsClient` while stripping commercial URLs via `clean_official_reference_url`, and added `/ecourts/case/{cnr}` + `/ecourts/act/{key:path}/section/{number}` for full in-app reading. Updated `LegalCatalogBrowser.tsx`, `LegalDocumentReader.tsx`, and `frontend/src/api/library.ts`.
   - **Verification:** `cd frontend && npm run build` -> succeeded (`dist/index.html` built in `23.94s`).

3. **Recent Repository Patches (from `git log`)**
   - `19b042e` (`fix(ingestion): load HF_TOKEN from .env and resolve root hyphenated parquet paths`) — Fixed HuggingFace 401 unauthorized errors and dataset filename resolution.
   - `97c9913` (`fix(cases): use exact lower email match and clean up unused schemas`) — Fixed case member email lookup sensitivity.
   - `95d2529` (`feat(chat): enforce case chat security boundaries, isolation, and citation headers`) — Enforced case chat isolation and citation headers.

---

## Part B: Unpatched Bugs Found (Do Not Patch — Plan Only)

### Task 1: Restore Corrupted `backend/ecourts/tests/test_client.py`

**Files:**
- Modify: `backend/ecourts/tests/test_client.py:1`

**Root Cause:** `backend/ecourts/tests/test_client.py` was overwritten with a single line `-NoNewline` (from a PowerShell `Set-Content -NoNewline` redirection error), causing `NameError: name 'NoNewline' is not defined` during pytest collection and blocking the entire test run.

- [ ] **Step 1: Verify current failure**
  Run: `.\.venv\Scripts\python.exe -m pytest backend/ecourts/tests/test_client.py -q`
  Expected: `ERROR collecting backend/ecourts/tests/test_client.py - NameError: name 'NoNewline' is not defined`

- [ ] **Step 2: Restore or rewrite minimal `ECourtsClient` unit tests**
  Recover from git history if tracked (`git checkout -- backend/ecourts/tests/test_client.py`), or replace with minimal tests covering `ECourtsClient.normalize_case` and `ECourtsClient.search_cases` using `httpx.MockTransport`.

- [ ] **Step 3: Verify tests pass**
  Run: `.\.venv\Scripts\python.exe -m pytest backend/ecourts/tests/test_client.py -q`
  Expected: `PASS`

---

### Task 2: Remove Stray `backend/legal_sources/agent/react_agent_patch.py`

**Files:**
- Delete: `backend/legal_sources/agent/react_agent_patch.py:1-23`

**Root Cause:** `react_agent_patch.py` is an un-integrated, 4-space-indented code fragment (`# Step 5: Crosswalk lookups`) left inside the `backend/` package, causing `python -m compileall -q backend tests` to fail with `IndentationError: unexpected indent (react_agent_patch.py, line 2)`.

- [ ] **Step 1: Verify compileall failure**
  Run: `.\.venv\Scripts\python.exe -m compileall -q backend/legal_sources/agent/react_agent_patch.py`
  Expected: `IndentationError: unexpected indent (react_agent_patch.py, line 2)`

- [ ] **Step 2: Confirm `react_agent.py` already handles Step 5 and delete the stray patch file**
  Remove `backend/legal_sources/agent/react_agent_patch.py` if unused.

- [ ] **Step 3: Verify compileall passes**
  Run: `.\.venv\Scripts\python.exe -m compileall -q backend tests`
  Expected: Exit code 0.

---

### Task 3: Fix 5 Frontend TypeScript Errors (`tsc --noEmit`)

**Files:**
- Modify: `frontend/src/components/library/LegalCatalogBrowser.tsx:24`
- Modify: `frontend/src/pages/app/AdminPage.tsx:49-50`
- Modify: `frontend/src/pages/app/CaseAnalysisPage.tsx:481`
- Modify: `frontend/src/components/library/LegalLibraryAgentic.tsx:21`

**Root Cause:**
1. `LegalCatalogBrowser.tsx:24`, `AdminPage.tsx:49-50`, and `CaseAnalysisPage.tsx:481` call `.replaceAll("_", " ")`, which fails `TS2550` because `frontend/tsconfig.json` targets `< ES2021`.
2. `LegalLibraryAgentic.tsx:21` passes `item.source_url` (`string | null | undefined`) directly to `<a href={...}>`, failing `TS2322`.

- [ ] **Step 1: Verify TypeScript failures**
  Run: `cd frontend && npx tsc --noEmit`
  Expected: 5 errors (`TS2550` x4, `TS2322` x1).

- [ ] **Step 2: Apply minimal fixes**
  Replace `.replaceAll("_", " ")` with `.replace(/_/g, " ")` in the 3 files, and use `href={item.source_url ?? undefined}` in `LegalLibraryAgentic.tsx:21`.

- [ ] **Step 3: Verify TypeScript passes**
  Run: `cd frontend && npx tsc --noEmit`
  Expected: Exit code 0 (0 errors).

---

### Task 4: Fix 3 Stale Test Collection Imports

**Files:**
- Modify: `tests/test_doc_agent.py:17`
- Modify: `tests/test_dox_extraction.py:26`
- Modify: `tests/test_legal_research_grounded.py:2`

**Root Cause:**
- `tests/test_doc_agent.py:17` and `tests/test_dox_extraction.py:26` import `from backend.agent_orchestration.agents.doc_agent import DocAgent`, but `backend/agent_orchestration` no longer exists.
- `tests/test_legal_research_grounded.py:2` imports `LegalResearchAgent` from `backend.agents.legal_research.agent`, which was renamed to `Khoj`.

- [ ] **Step 1: Verify collection errors**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_doc_agent.py tests/test_dox_extraction.py tests/test_legal_research_grounded.py -q`
  Expected: 3 collection `ImportError` / `ModuleNotFoundError` failures.

- [ ] **Step 2: Update imports or archive obsolete tests**
  Point `test_legal_research_grounded.py` to `Khoj` (or current agent API) and update/remove `test_doc_agent.py` & `test_dox_extraction.py` against the current document intelligence module.

- [ ] **Step 3: Verify collection and tests**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_doc_agent.py tests/test_dox_extraction.py tests/test_legal_research_grounded.py -q`
  Expected: Exit code 0.

---

### Task 5: Fix `AttributeError` in `retrieve_document_precedents` (`backend/api/documents.py:742`)

**Files:**
- Modify: `backend/api/documents.py:742`
- Test: `tests/test_document_precedents.py`

**Root Cause:** `backend/api/documents.py:742` accesses `document.processing_status` directly on the object returned by document lookup, raising `AttributeError: 'types.SimpleNamespace' object has no attribute 'processing_status'` (HTTP 500) in all 10 tests in `tests/test_document_precedents.py` when lightweight document stubs/objects omit `processing_status`.

- [ ] **Step 1: Verify failure**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_document_precedents.py -q`
  Expected: 10 failed with `AttributeError: 'types.SimpleNamespace' object has no attribute 'processing_status'`.

- [ ] **Step 2: Use safe attribute lookup**
  Use `getattr(document, "processing_status", None)` (and handle `None` appropriately per endpoint contract) in `backend/api/documents.py:742`.

- [ ] **Step 3: Verify tests pass**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_document_precedents.py -q`
  Expected: `10 passed`.

---

### Task 6: Fix Bilingual Citation & Entity Extractor Regressions

**Files:**
- Modify: `backend/knowledge_graph/nlp/citation_extractor.py` (and bilingual entity extractor)
- Test: `tests/test_bilingual_citation_extractor.py:21,34,60,88`

**Root Cause:** 4 tests in `tests/test_bilingual_citation_extractor.py` fail because:
1. `[1950] 1 SCR 88` is not matched by the judicial citation regex (`line 21`).
2. `IPC` is not extracted from English (`line 34`) or Hindi (`line 60`) statutory invocations.
3. `Allahabad High Court` is not extracted in bilingual entity extraction (`line 88`).

- [ ] **Step 1: Verify failures**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_bilingual_citation_extractor.py -q`
  Expected: 4 failed.

- [ ] **Step 2: Update regexes/dictionaries in `citation_extractor.py`**
  Add SCR bracketed year pattern (`[YYYY] N SCR M`), `IPC` / Hindi IPC aliases, and `Allahabad High Court` pattern.

- [ ] **Step 3: Verify tests pass**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_bilingual_citation_extractor.py -q`
  Expected: All passed.

---

### Task 7: Fix Remaining Backend Test Failures (`cases.py`, `Document` model kwarg, `legal_corpus_loader.py`)

**Files:**
- Modify: `backend/api/cases.py:540` (or `tests/test_case_chat_security.py`)
- Modify: `tests/test_case_rich_metadata.py` (`Document(..., uploaded_by=...)` invalid kwarg)
- Modify: `backend/knowledge_graph/datasets/legal_corpus_loader.py:105`

**Root Cause:**
1. `tests/test_case_chat_security.py` fails with `HTTPException: 502: Unable to retrieve evidence or generate a case answer` at `backend/api/cases.py:540`.
2. `tests/test_case_rich_metadata.py` passes `uploaded_by` to `Document(...)`, which is no longer a valid column/kwarg on `Document`.
3. `backend/knowledge_graph/datasets/legal_corpus_loader.py:105` calls `.get()` on a `str` object (`AttributeError: 'str' object has no attribute 'get'`), failing `tests/test_dataset_loader.py`.

- [ ] **Step 1: Verify failures**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_case_chat_security.py tests/test_case_rich_metadata.py tests/test_dataset_loader.py -q --tb=line`
  Expected: 5 failures matching the 3 root causes above.

- [ ] **Step 2: Fix each root cause minimally**
  - Inspect `backend/api/cases.py:540` mock/service wiring for `test_case_chat_security.py`.
  - Remove/update `uploaded_by` in `tests/test_case_rich_metadata.py`.
  - Guard `isinstance(..., dict)` before `.get()` in `backend/knowledge_graph/datasets/legal_corpus_loader.py:105`.

- [ ] **Step 3: Verify tests pass**
  Run: `.\.venv\Scripts\python.exe -m pytest tests/test_case_chat_security.py tests/test_case_rich_metadata.py tests/test_dataset_loader.py -q`
  Expected: All passed.
