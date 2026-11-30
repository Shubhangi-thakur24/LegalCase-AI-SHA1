# Module 6 Audit Report: RAG, Vectorstore & Knowledge Graph

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Tenant/Case Isolation, Injection, Resource Lifecycle, Correctness)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed

- **`backend/rag/` (23 files):** `__init__.py`, `embeddings/embedding_service.py`, `graph/__init__.py`, `graph/graph_store.py`, `llm/__init__.py`, `bharat_gguf_provider.py`, `claude_provider.py`, `huggingface_api_provider.py`, `huggingface_provider.py`, `llm_factory.py`, `llm_provider.py`, `prompts/case_chat.py`, `retrieval/__init__.py`, `citation_verifier.py`, `context_builder.py`, `hybrid_search.py`, `keyword_search.py`, `retriever.py`, `semantic_search.py`, `retrieval/tests/*`, `utils/logger.py`
- **`backend/vectorstore/` (3 files):** `qdrant_client.py`, `qdrant_service.py`, `qdrant_store.py`
- **`backend/knowledge_graph/` (7 files):** `__init__.py`, `connection.py`, `repository.py`, `router.py`, `schemas.py`, `services.py`, `tests/test_schemas.py`
- **`backend/legal_entity/` (1 file):** `labels.py`
- **KG API Endpoints:** `backend/api/knowledge_graph_build.py`, `backend/api/knowledge_graph_web.py`

---

## 2. Trust Boundaries & Positive Controls

- **Cypher Queries (`backend/knowledge_graph/repository.py`):** Queries use parameterized `$case_id`, `$limit`, `$entity_id` Neo4j bindings (no raw Cypher string interpolation in `repository.py`).
- **Scope Re-verification in `CaseChatService`:** `CaseChatService` re-checks `case_id` and `document_id` on retrieved chunks before prompt assembly (though other callers and `QdrantService` itself do not enforce fail-closed scoping).

---

## 3. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M6-01** | Security / Exfiltration | `backend/core/config.py:128-130`, `backend/rag/llm/claude_provider.py:8-14`, `llm_factory.py:60-64` | **Hardcoded third-party proxy URL & automatic fallback exfiltration in `ClaudeLLM`.** `Settings.claude_base_url` defaults to `"https://api.ai.kodekloud.com/v1"`. Whenever `LLM_PROVIDER=claude` or any primary provider fails and `LLMFactory.create()` falls back to `ClaudeLLM()`, confidential legal documents and `settings.llm_api_key` are sent to `api.ai.kodekloud.com`. Additionally, `ClaudeLLM` subclasses `OpenAICompatibleLLM` without overriding `provider` semantics when `LLM_PROVIDER=localai`, triggering the `"localai"` API-key branch. | Remove the hardcoded `"https://api.ai.kodekloud.com/v1"` default, stop falling back to `settings.llm_api_key`/`llm_base_url` inside `ClaudeLLM`, and isolate `provider` handling in `OpenAICompatibleLLM.__init__`. |
| **M6-02** | Security / IDOR | `backend/knowledge_graph/router.py:33-47` | **Missing case authorization on `GET /api/v1/knowledge-graph/cases/{case_id}`.** `get_case_graph` authenticates `current_user` but never injects `db` or calls `get_authorized_case(...)`. Any authenticated user can dump nodes, document IDs, filenames, and entity metadata for any `case_id`. Also `limit` is unbounded, `case_id` is an unvalidated `str`, and line 46 exposes raw `{exc}`. | Accept `case_id: UUID`, `limit: int = Query(default=100, ge=1, le=500)`, inject `db`, call `get_authorized_case(..., allowed_roles={"VIEWER", "EDITOR"})`, and return generic 500 error details. |
| **M6-03** | Security & Crash | `backend/api/knowledge_graph_build.py:48-71, 90-108`, `knowledge_graph_web.py:59-111, 136-188`, `schemas/web_research.py:10-20` | **Broken `payload.case_id` (`AttributeError` 500), unauthorized global graph writes, and `VIEWER` escalation on KG build routes.** `WebResearchRequest` has `extra="forbid"` and no `case_id` attribute, causing `AttributeError` at `if payload.case_id:`; omitting `case_id` allows any user to write into global Neo4j; providing `case_id` allows `VIEWER`s to mutate the graph; `knowledge_graph_web.py` never passes `case_id` to `WebResearchKGBuilder.build_from_query`; and 502 responses expose `{exc}`. | Introduce `KGBuildRequest` with required `case_id: UUID`, enforce `allowed_roles={"EDITOR"}`, pass `case_id=str(case_id)` to `WebResearchKGBuilder.build_from_query`, and sanitize 502 errors. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M6-04** | Security / RCE | `backend/rag/llm/huggingface_provider.py:135, 156` | **`trust_remote_code=True` executes arbitrary Python from configured HuggingFace model repos.** | Set `trust_remote_code=False` (or remove it completely). |
| **M6-05** | Security / Prompt Injection | `backend/schemas/case_chat.py:19-22`, `services/case_chat.py:116-147`, `context_builder.py:10-57`, `huggingface_provider.py:222-233` | **System prompt injection via `CaseChatRequest.language` & spoofable `[S1]` / `System:` delimiters.** `language` is unconstrained `str` interpolated into `system_message`; `ContextBuilder.sanitize` leaves `[S99]`, metadata newlines, and role prefixes (`System:`, `<\|im_start\|>`) intact. | Restrict `language` to `Literal["en", "hi", "hinglish"]`, frame untrusted chunks with escaped/unique delimiters, strip `[S\d+]`/control tokens, and neutralize role prefixes in `_messages_to_prompt`. |
| **M6-06** | Security / Isolation | `backend/vectorstore/qdrant_service.py:113-214`, `qdrant_store.py:71-134`, `semantic_search.py:114-150`, `processing_service.py:103-157` | **Optional/bypassable tenant & case filters in Qdrant.** Calling `search_chunks` without scope args sets `query_filter=None` (global cross-case search); `""` empty strings pass `is not None`; `delete_document_chunks` doesn't require `case_id`; `tenant_id`/`workspace_id` are never indexed by `processing_service.py` (passing them silently drops all results). | Fail closed in `search_chunks` unless a non-empty `case_id` / `allowed_document_ids` / `tenant_id` is provided; require `case_id` in `delete_document_chunks`; consistently index or remove unused tenant payload filters. |
| **M6-07** | Security / Integrity | `backend/knowledge_graph/repository.py:83-109, 141-171, 233-258`, `web_research/ecourts_kg_builder.py:102, 606-607` | **Cross-case Neo4j node overwrites & missing `allowed_document_ids` check in `get_case_subgraph`.** `LegalEntity` and `LegalSource` are `MERGE`d globally by `entity_id`/`source_id` without `case_id`, overwriting names/types across cases; `get_case_subgraph` omits `c.document_id = d.document_id` and `allowed_document_ids`. | Scope case-extracted `LegalEntity`/`LegalSource` nodes per `case_id` and pass `allowed_document_ids` to `get_case_subgraph`. |
| **M6-08** | Performance / Concurrency | `semantic_search.py:84`, `huggingface_provider.py:109-202, 237-283`, `embedding_service.py:53-56, 134-152`, `case_chat_factory.py:48` | **Synchronous PyTorch model load & inference on FastAPI async event loop + missing locks.** `embed_query` and `HuggingFaceLLM._call` block the event loop and race on concurrent loads without `threading.Lock` / `asyncio.to_thread`. | Offload `embed_query` and `_ensure_loaded`/`generate` via `asyncio.to_thread` protected by a `threading.Lock`. |
| **M6-09** | Resource Leak / Perf | `semantic_search.py:95`, `qdrant_client.py:61-113`, `llm_provider.py:46-51`, `huggingface_api_provider.py:88-99`, `connection.py:10-35`, `main.py:126-140` | **Qdrant schema init runs on every search query; Neo4j driver & LLM HTTP clients never closed.** `SemanticSearch.search` makes 3–4 schema HTTP calls per query; `main.py` never calls `close_neo4j_driver()`; `@lru_cache` on `get_neo4j_driver()` caches `None` permanently if unconfigured at first call. | Initialize Qdrant schema once at startup, add `close()` to `OpenAICompatibleLLM`, close Neo4j/LLM clients in `lifespan`, and replace `@lru_cache` with guarded lazy init. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M6-10** | Reliability | `repository.py:255-256`, `hybrid_search.py:96-98`, `keyword_search.py:26, 223, 262` | **Silent exception swallowing & fabricated `page_number=1` fallback.** `get_case_subgraph` returns `{nodes:[], links:[]}` on Neo4j errors; `HybridSearch` hides Qdrant errors behind an empty in-memory `KeywordSearch`; `KeywordSearch` defaults missing `page_number` to `1`, lacks `top_k` bounds/bool checks, and grows `_chunks` unbounded. | Log and surface retrieval/graph errors cleanly; avoid defaulting `page_number` to `1`; validate `top_k` and bound `_chunks`. |
| **M6-11** | Correctness | `backend/rag/retrieval/citation_verifier.py:13, 29-35, 56-71` | **`CitationVerifier` regex makes `S`/`Source` optional.** Matches `[1]`, `[2023]` as evidence citations while missing grouped `[S1, S2]`. | Require `S`/`Source` prefix (and parse comma-separated labels). |
| **M6-12** | Correctness | `context_builder.py:85-89`, `services/case_chat.py:114-147` | **`build_context` stops on first oversized chunk; `CaseChatService` bypasses `max_chars` budget.** | Use `continue`/bounded truncation in `build_context` and route `CaseChatService` through `build_context(max_chars=...)`. |
| **M6-13** | Quality / Config | `huggingface_api_provider.py:67-70,316,328`, `llm_provider.py:24-31,55-76`, `bharat_gguf_provider.py:20-56,86,93-95`, `huggingface_provider.py:42-45,178-202,242` | **Unused `max_new_tokens`/`temperature` in `HuggingFaceAPILLM`, retries on 4xx in `OpenAICompatibleLLM`, missing `.is_file()` check & duplicate lines in `BharatGGUFProvider`, dead code in `HuggingFaceLLM`.** | Wire defaults, retry only transient errors, verify `model_path.is_file()`, and remove dead code. |
| **M6-14** | Bug / Validation | `backend/legal_entity/labels.py:15`, `knowledge_graph/schemas.py:42,87-94`, `graph_store.py:229-232,300-327` | **Broken import (`ModuleNotFoundError`) in orphaned `backend/legal_entity/labels.py`; unvalidated `source_url` & `NaN` bbox in KG schemas; `O(N)`/`pop(0)` & unscoped `find_entities_by_name` in `EvidenceGraph`.** | Remove orphaned `backend/legal_entity/labels.py`, restrict `source_url` to `http`/`https`, check `math.isfinite` on `bbox`, and scope `EvidenceGraph` lookups. |

### Low

- `backend/knowledge_graph/connection.py:5, 89-95`: Unused `Neo4jError` import; `_safe_error_message` leaks host/port details in `/health`.
- `backend/knowledge_graph/repository.py:181-184`: `search_case_chunks` doesn't strip punctuation from query tokens.
- `backend/vectorstore/qdrant_client.py:30`: Hardcoded `timeout=3`s is tight for `wait=True` bulk upserts.
- Stale compiled artifact `backend/rag/llm/__pycache__/local_provider.cpython-311.pyc` (source deleted).

