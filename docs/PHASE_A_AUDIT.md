# Phase A Audit Report

## 1. Existing components
- FastAPI backend with routers in backend/api and services in backend/services.
- Document ingestion/extraction in backend/document_intelligence.
- OCR and bilingual normalization in backend/document_intelligence.
- Legal source registry and adapters in backend/legal_sources (already implemented).
- eCourtsIndia provider integration with verified endpoints.
- RAG hybrid search in backend/rag/retrieval and Qdrant in backend/vectorstore.
- Citation verification in backend/rag/retrieval/citation_verifier.
- Knowledge graph in backend/knowledge_graph.
- Auth/RBAC and config in backend/auth, backend/core/config.

## 2. Reusable services and schemas
- SourceDescriptor, SourceType, ContentAccess, DiscoveryMethod, HealthStatus in backend/legal_sources/schemas/core.py.
- Registry functions: list_sources, get_source, enabled_by_environment, is_configured, initial_health.
- Adapters: backend/legal_sources/adapters/*.

## 3. Existing official-source integrations
- eCourtsIndia (third-party provider) with verified endpoints.
- India Code corpus via eCourtsIndia.
- Official portals registered as metadata-only/manual links: India Code, Supreme Court, eSCR, Gazette, Legislative Department, eCourts Services, High Courts.

## 4. Missing / unsupported
- No automated fetch from official portals (CAPTCHA/auth barriers).
- No frontend Legal Content Explorer UI yet.
- No in-app reader/import pipeline beyond existing document upload.

## 5. Tests
- backend/legal_sources/tests present.
- ecourts tests present.

## 6. Risks
- CAPTCHA-protected portals cannot be scraped.
- Provider credentials must remain server-side.
- Legal status must not be inferred.

## 7. Minimal plan
- Reuse existing registry and adapters.
- Phase B: implement one verified legislation + one judgment adapter (already eCourtsIndia).
- Phase C onward: UI, reader, import, RAG, graph.

---

## 8. Repository Structure Audit (Oct 29, 2026)

### 8.1 Root-Level Duplicate Files

The following files exist at the repository root but are duplicates of files in `backend/` and are **not imported by any source code**:

| Root File | Backend Canonical | Status |
|-----------|-------------------|--------|
| `config.py` | `backend/core/config.py` | **Broken** — syntax error on line 31 (`\n` embedded in field definition) |
| `huggingface_api_provider.py` | `backend/rag/llm/huggingface_api_provider.py` | Duplicate, not imported |
| `llm_factory.py` | `backend/rag/llm/llm_factory.py` | Duplicate, not imported |
| `ai_case_draft.py` | Not present in backend | Standalone, not integrated |
| `fix_fstring.py` | N/A | Ad-hoc fix script, not part of project |
| `fix_fstring2.py` | N/A | Ad-hoc fix script, not part of project |

**Recommendation:** Remove root-level `config.py`, `huggingface_api_provider.py`, `llm_factory.py`, `fix_fstring.py`, and `fix_fstring2.py`. Evaluate `ai_case_draft.py` for integration or removal. (Requires user approval per safety rules — these are source files.)

### 8.2 Duplicate Function in `backend/api/documents.py`

`backend/api/documents.py` contains a redundant copy of `_canonical_document_payload` at lines 163-203:

- **First definition (lines 70-88):** `_document_payload` — correct, functional, used by all endpoints.
- **Second definition (lines 163-203):** `_canonical_document_payload` — copy-paste artifact that references undefined `include_text` parameter and contains dead code after `return {}` on line 168.

This duplicate is **never called** by any router. The `_document_payload` function is used instead.

**Recommendation:** Remove lines 163-203 from `backend/api/documents.py`. Safe to execute since the function is not referenced anywhere.

### 8.3 Module Overlap: `backend/documents/` vs `backend/document_intelligence/`

- `backend/documents/` — foundational document processing (OCR, extraction, normalization, storage, chunking, validation)
- `backend/document_intelligence/` — advanced document intelligence (orchestrator, pipeline, classifier, entity_extractor, docling, ColPali, LayoutLMv3, LLM-based NER/classification, ROI service, quality assessment, evaluation)

**Assessment:** Not redundant — both serve complementary roles. The `documents/` module provides foundational text processing, while `document_intelligence/` provides advanced legal NER/classification/vector embedding. No deduplication action required at this phase.

### 8.4 Broken Symlinks

- `backend/data/skills/supabase-server` → points to non-existent `backend/.agents/skills/supabase-server`
- `skills/` (root) → contains similar broken symlinks to `.agents/skills/`

Causes `git status` warnings. No runtime impact.

**Recommendation:** Remove or repair broken symlinks. (Low priority.)

### 8.5 Neo4j Configuration Defect

`backend/core/config.py` defines module-level Neo4j defaults (lines 111-117: `neo4j_uri`, `neo4j_username`, etc.) but these are **not fields on the `Settings` class**. The code `backend/knowledge_graph/connection.py` reads `settings.neo4j_*` attributes that do not exist on the Settings Pydantic model, causing an `AttributeError` at runtime.

**Recommendation:** Add Neo4j fields to the `Settings` class in `backend/core/config.py`. (Requires approval — configuration change.)

---

*End of Phase A Audit Report*