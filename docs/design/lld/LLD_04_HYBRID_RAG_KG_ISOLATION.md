# LLD-04: Hybrid RAG, Vectorstore & Knowledge Graph Isolation

**Maps to Audit Findings:** `M6-01..M6-15`, `M3-04`, `M3-20`, `M7-14`

---

## 1. Fail-Closed Tenant & Case Isolation

### 1.1 Qdrant Vector Store (`backend/vectorstore/qdrant_service.py`, `qdrant_store.py`)
Every vector operation **must fail closed**:
- `search_chunks(...)`:
  - Require non-empty `case_id: UUID | str` (normalized `str(case_id).strip() != ""`). Raise `ValueError("case_id is required for vector search")` if empty or `None`.
  - Always attach `FieldCondition(key="case_id", match=MatchValue(value=case_id))`.
  - When `allowed_document_ids` is provided: if empty list `[]`, return `[]` immediately (never omit the filter!); if non-empty, enforce `MatchAny(any=allowed_document_ids)`.
  - Post-filter every returned payload in `SemanticSearch` and `CaseChatService` against `(case_id, allowed_document_ids)`.
- `delete_document_chunks(document_id, case_id)`: Require **both** `case_id` and `document_id` in Qdrant delete filter.
- Remove unused `tenant_id`/`workspace_id` parameters (or populate them consistently in `processing_service.py` if org-level multi-tenancy is added later).

### 1.2 Persistent Lexical Search (Replacing In-Memory `KeywordSearch._chunks`)
- Replace process-local `app.state.keyword_search._chunks` with PostgreSQL `DocumentChunk` full-text search (`websearch_to_tsquery('simple', :q)` + `ts_rank_cd`) + `ILIKE` fallback with escaped wildcards, filtered strictly by `Document.case_id == case_id` and `Document.status.in_(["PROCESSED", "REVIEW_REQUIRED"])`.
- Remove the `page_number = chunk.get("page_number", 1)` fabrication; preserve `None` for unpaginated plain-text documents.
- Surface explicit retrieval degradation warnings when Qdrant is unreachable rather than silently masking Qdrant errors behind empty lexical results.

### 1.3 Neo4j Knowledge Graph Isolation (`backend/knowledge_graph/repository.py`)
- **Authorization Gate (`backend/knowledge_graph/router.py`):**
  - `GET /api/v1/knowledge-graph/cases/{case_id}` requires `case_id: UUID`, `limit: int = Query(default=100, ge=1, le=500)`, `db: AsyncSession = Depends(get_db)`, and `await get_authorized_case(case_id=case_id, user=current_user, db=db, allowed_roles={"VIEWER", "EDITOR"})`.
- **KG Build Routes (`knowledge_graph_build.py`, `knowledge_graph_web.py`):**
  - Replace `WebResearchRequest` with dedicated `KGBuildRequest` requiring `case_id: UUID` and bounded `query: str = Field(min_length=1, max_length=500)`.
  - Enforce `allowed_roles={"EDITOR"}` and pass `case_id=str(case_id)` into both `ECourtsKGBuilder` and `WebResearchKGBuilder`.
- **Node & Edge Namespace Isolation:**
  - Case-extracted `LegalEntity` and `LegalSource` nodes must be `MERGE`d with composite identity `(case_id, entity_id)` / `(case_id, source_id)` so one case's ingestion can never overwrite another case's entity names/types or create cross-case edges in `_write_relationships`.
  - Enforce `c.document_id = d.document_id` and `d.document_id IN $allowed_document_ids` inside `get_case_subgraph` and `search_case_chunks`.
  - Remove orphaned broken `backend/legal_entity/labels.py`.

---

## 2. Prompt Injection Defense & Context Assembly

```mermaid
flowchart LR
    Req["User Query + language"] --> Val["Validate language in Literal('en','hi','hinglish') + non-blank query"]
    Chunks["Verified Case Chunks (case_id & doc_id checked)"] --> San["Sanitize Chunks: strip NUL, escape [S\\d+] & <evidence> tags & chat-template tokens"]
    San --> Budget["ContextBuilder.build_context(max_chars=12000): skip oversized block (continue), truncate cleanly"]
    Val --> Prompt["Build Role-Separated Prompt (System Prompt + <evidence id='S1'>...</evidence>)"]
    Budget --> Prompt
    Prompt --> LLM["Approved LLM Client (No KodeKloud Proxy)"]
    LLM --> Verify["CitationVerifier: require explicit [S\\d+] / [Source \\d+] prefix"]
```

### Specific Fixes Locked in Design
1. **`CaseChatRequest.language` & `WebResearchRequest.language`:** Constrained via `Literal["en", "hi", "hinglish"]` (or `"mixed"` where supported) — never interpolated raw into `system_message`.
2. **`ContextBuilder`:** Escape `[S\d+]`, `System:`, `Assistant:`, `<|im_start|>`, and `[INST]` tokens inside untrusted chunks and metadata; change `if len(block) > remaining: break` to `continue` (with bounded single-block truncation if first block exceeds budget); enforce `max_chars` inside `CaseChatService.answer`.
3. **`CitationVerifier`:** Require explicit `S` or `Source` prefix (`\[\s*(?:S|Source\s*:?\s*)(\d+(?:\s*,\s*(?:S|Source\s*:?\s*)?\d+)*)\s*\]`) so Indian citation years `[2023]` and paragraph numbers `[1]` are never falsely treated as evidence citations.

---

## 3. LLM Gateway & Resource Lifecycle Policy

- **Remove Hardcoded Third-Party Proxy:** Delete `"https://api.ai.kodekloud.com/v1"` from `Settings.claude_base_url` (`backend/core/config.py:129`); `ClaudeLLM` must use explicit `CLAUDE_API_KEY` and `CLAUDE_BASE_URL` (defaulting to official Anthropic API or failing configuration check) and must not cross-fall-back to `settings.llm_api_key` or trigger `OpenAICompatibleLLM`'s `"localai"` branch.
- **Disable Remote Model Code Execution:** Set `trust_remote_code=False` in `HuggingFaceLLM` (`backend/rag/llm/huggingface_provider.py:135,156`).
- **Async Offloading & Thread Locks:**
  - Wrap `EmbeddingService.embed_query` in `await asyncio.to_thread(...)` inside `SemanticSearch.search`.
  - Guard `HuggingFaceLLM._ensure_loaded` and `generate` with `_MODEL_LOCK` + `await asyncio.to_thread(...)`.
  - Verify `self.model_path.is_file()` in `BharatGGUFProvider.__init__` so missing GGUF files fail cleanly into `LLMFactory`.
- **Connection Pooling & Shutdown:**
  - Initialize Qdrant collections once during `lifespan` startup (not on every `SemanticSearch.search`).
  - Retry only transient transport/5xx/429 errors in `OpenAICompatibleLLM._call` (never 400/401/403/404).
  - Add `async def close()` to `OpenAICompatibleLLM` and `HuggingFaceAPILLM`; call `close_neo4j_driver()` (without `@lru_cache` caching `None`) and close LLM clients during `main.py` `lifespan` teardown.

