# LegalCase AI — Subsystems Operational & Failure Audit Report

**Date:** 2026-11-10  
**Project:** LegalCase AI  
**Scope:** Deep diagnostic audit of Database, Redis, Qdrant, Knowledge Graph (Neo4j), RAG Pipeline, LLM Providers, Agents, and Frontend-Backend Contracts.  
**Audit Type:** Operational Readiness, Runtime Dependencies & Failure Mode Analysis.

---

## 1. Subsystem Status Matrix

| Subsystem | Component | Runtime Status | Primary Failure Mode / Dependency Blocker |
|---|---|---|---|
| **Database** | PostgreSQL (`asyncpg`) | 🔴 **OFFLINE** | Port `5432` closed locally. All auth, cases, documents, and audit endpoints fail with connection errors. |
| **Database** | Alembic Migrations | 🟡 **BLOCKED** | Schema definitions are valid (12+ migrations), but migrations cannot execute while PostgreSQL is offline. |
| **Cache & Rate Limit** | Redis | 🔴 **OFFLINE** | Port `6379` closed. FastAPI starts with a warning, but rate limiting, session revocation, and cache degrade. |
| **Vector Store** | Qdrant | 🟠 **EXTERNAL CLOUD** | Points to AWS Cloud cluster. When network is blocked or offline, `/case-chat` throws `RuntimeError: Qdrant is unavailable`. No fallback exists. |
| **Knowledge Graph** | Neo4j (Aura Cloud) | 🟠 **DEGRADED** | Cloud driver configured, but only `/health` is exposed in `router.py`. KG construction (`/build/ecourts`) is throttled and blocked by eCourts API. |
| **RAG Pipeline** | Hybrid Search | 🔴 **BLOCKED** | Tightly coupled to Qdrant. If Qdrant is down, keyword search is not used as a fallback; whole retrieval aborts. |
| **RAG Pipeline** | Embeddings (`bge-m3`) | 🟢 **LOCAL CACHE READY** | Weights exist in `~/.cache/huggingface/hub`. 1024-dim dense embeddings run on CPU with heavy RAM footprint. |
| **LLM Provider** | Bharat-Tiny-LLM GGUF | 🟡 **SLOW / CPU-BOUND** | GGUF model exists at `D:\AI-Models\...`, but CPU inference via `llama_cpp` is very slow and can time out under web requests. |
| **LLM Provider** | Claude API | 🟠 **EXTERNAL PROXY** | Points to 3rd-party proxy (`api.ai.kodekloud.com`) with non-standard model name `claude-haiku-5`. Blocked if offline. |
| **LLM Provider** | LLM Factory Fallback | ⚠️ **SILENT SWALLOWING** | Catches all exceptions silently in a cascade; hides connection errors and defaults to `OpenAICompatibleLLM` (which fails on missing envs). |
| **Autonomous Agents** | Deterministic Agents (3/14) | 🟢 **FUNCTIONAL** | `doc` (extraction), `document_classification` (Varg), and `pehchaan` (NER) run stand-alone without external LLMs. |
| **Autonomous Agents** | Courtroom & Sim Agents (7/14) | 🟡 **LLM DEPENDENT** | `judge` (Nyaya), `opposing_counsel` (Vakil), `witness` (Sakshi), `hearing_evaluator` (Tula), `summarization` (Saar), `similar_case` (Saman), `citation_verification` (Satya) require strict JSON from LLM. Fail or return empty when local LLM outputs raw markdown. |
| **Autonomous Agents** | eCourts Agents (2/14) | 🔴 **BLOCKED** | `ecourts` and `case_retrieval` (Milaan) depend on `webapi.ecourtsindia.com` (15s timeout × 4 retries = 60s freeze if unreachable). |
| **Autonomous Agents** | Orchestrator (1/14) | 🟡 **FRAGILE** | `SutradharAgent` cascades failures from `Khoj` and `Milaan`. If downstream agents fail, it produces empty results without clear error propagation. |
| **Frontend Contract** | TypeScript Pages | 🔴 **BUILD FAILING** | 30+ type errors in `CaseAnalysisPage.tsx`, `SimilarCasesPage.tsx`, `CaseOverviewPage.tsx` due to API contract drift. |

---

## 2. Database & Migrations (PostgreSQL + Alembic)

### Current Failure Analysis
- **Status:** **Offline**
- **Endpoint Configured:** `postgresql+asyncpg://legaluser:legalpass@127.0.0.1:5432/legaldb`
- **Root Cause:** No local PostgreSQL daemon running on port 5432.
- **Impact on Application:**
  - `POST /api/v1/auth/login`, `POST /api/v1/auth/register` fail immediately with `ConnectionRefusedError`.
  - Case management (`backend/api/cases.py`) cannot create or query cases.
  - Document storage works locally on disk (`backend/documents/storage.py`), but document metadata records cannot be saved in the database.
- **Resolution Plan:**
  1. Start PostgreSQL (e.g. via local service or `docker compose up -d postgres`).
  2. Run `alembic upgrade head` to apply all 12 migration revisions.
  3. Verify tables `users`, `cases`, `documents`, `case_access`, `refresh_sessions`, `legal_sources`.

---

## 3. Cache & Rate Limiting (Redis)

### Current Failure Analysis
- **Status:** **Offline**
- **Endpoint Configured:** `redis://localhost:6379/0`
- **Root Cause:** No local Redis server running on port 6379.
- **Behavior in Application:**
  - `backend/main.py` catches `RedisError` during `lifespan` and sets `app.state.redis_available = False`.
  - Application boots, but:
    - Token revocation check cannot query Redis blacklist.
    - Rate limiter (`SlowAPIMiddleware`) defaults to in-memory fallback, losing shared state between worker processes.
- **Resolution Plan:**
  - Start local Redis or launch via Docker (`docker run -d -p 6379:6379 redis:alpine`).

---

## 4. Vector Database (Qdrant)

### Current Failure Analysis
- **Status:** **Cloud-Dependent / Hard Crash on Disconnect**
- **Endpoint Configured:** `https://7bbc4b70-1e70-439c-81f9-921918215328.us-west-2-0.aws.cloud.qdrant.io`
- **Architectural Bottleneck in `main.py`:**
  ```python
  def get_case_chat_service():
      if not getattr(app.state, "qdrant_available", False):
          raise RuntimeError("Qdrant is unavailable.")
  ```
  - If Qdrant is unreachable during app startup, `/api/v1/case-chat` routes crash with HTTP 500.
  - There is **no fallback to pure keyword search** despite `KeywordSearch` (BM25) being implemented in `backend/rag/retrieval/keyword_search.py`.
- **Resolution Plan:**
  - Implement a graceful degradation mode: if `qdrant_available` is `False`, `Retriever` should fall back to `KeywordSearch` alone instead of throwing a fatal error.
  - Add optional local Qdrant container (`http://localhost:6333`) in `.env` for offline development.

---

## 5. Knowledge Graph (Neo4j)

### Current Failure Analysis
- **Status:** **Degraded / Disconnected API Surface**
- **Endpoint Configured:** `neo4j+s://a3e747cd.databases.neo4j.io` (Aura Cloud)
- **Architectural Findings:**
  1. **Missing Query API:** `backend/knowledge_graph/router.py` only implements `GET /api/v1/knowledge-graph/health`. There are no API endpoints to query nodes, edges, or subgraphs for the frontend graph visualizer!
  2. **Build Bottleneck:** `POST /api/v1/knowledge-graph/build/ecourts` relies on fetching live records via `ECourtsClient`. If eCourts is down or rate-limited, KG ingestion stalls.
- **Resolution Plan:**
  - Implement read endpoints in `backend/knowledge_graph/router.py` (e.g., `GET /cases/{case_id}/graph`, `GET /entities/{entity_id}/relationships`).
  - Provide local mock or database-sourced seed data for the Knowledge Graph rather than relying exclusively on live eCourts scrapers.

---

## 6. RAG Pipeline (Retrieval-Augmented Generation)

### Current Failure Analysis
- **Embedding Model:** `BAAI/bge-m3`
  - **Dimension:** 1024
  - **Status:** Weights cached locally in `~/.cache/huggingface/hub/models--BAAI--bge-m3`.
  - **Resource Usage:** Heavy PyTorch CPU load (~1.5 GB memory, 200–500ms per embedding pass on CPU).
- **Retrieval Architecture:**
  - `HybridSearch` combines `SemanticSearch` (weight 0.7) and `KeywordSearch` (weight 0.3).
  - **Flaw:** Strict requirement that `qdrant_store` must be instantiated; cannot run keyword-only search if vector store is down.
- **Citation Verification:**
  - Purely syntactic regex matching (`[S<n>]`). If the LLM generates `[Source 1]` or footnotes instead of `[S1]`, citations are stripped out and discarded as unverified.
- **Resolution Plan:**
  - Decouple `KeywordSearch` from `SemanticSearch` to allow keyword-only fallback.
  - Loosen citation regex in `CitationVerifier` to accept `[S1]`, `[1]`, `[Source 1]`, and standard legal reference formats.

---

## 7. LLM Providers & Factory

### Current Failure Analysis
- **Configured Provider:** `LLM_PROVIDER=bharat_gguf`
  - Model path: `D:\AI-Models\Bharat-Tiny-LLM-GGUF\bharat-tiny-llm-q4_k_m.gguf`
  - Runs on CPU via `llama_cpp.Llama`.
  - **Issue:** Single-threaded CPU inference locks (`_INFERENCE_LOCK`). When a request is processing, all other requests queue up. If an agent asks for 2000 tokens (e.g. `Nyaya` judge assessment), execution can take 60–90 seconds, triggering frontend HTTP timeouts (`FETCH_TIMEOUT_MS = 10_000`).
- **Claude Proxy Provider:**
  - `CLAUDE_BASE_URL=https://api.ai.kodekloud.com/v1`
  - Model: `claude-haiku-5`
  - **Issue:** Uses a third-party non-standard proxy endpoint. If the user is offline or credentials expire, it fails.
- **LLM Factory Cascade:**
  - In `backend/rag/llm/llm_factory.py`, the `try...except Exception: pass` block suppresses the exact error reason (e.g., out-of-memory, missing API key, network timeout), making debugging extremely difficult.
- **Resolution Plan:**
  - Replace broad `except Exception: pass` with explicit debug logging indicating which provider failed and why.
  - For local development, support a fast lightweight local model or a mock mode for fast testing.

---

## 8. Autonomous Agents Breakdown (All 14 Agents)

| Agent ID | Class Name | Function | Working Status | Notes / Blockers |
|---|---|---|---|---|
| `doc` | `DocAgent` | Document text & structure extraction | 🟢 **Working** | Pure deterministic extraction. PDF and text extraction functional without LLM. Docling is opt-in and disabled. |
| `document_classification` | `Varg` | Classifies document type | 🟢 **Working** | Uses regex heuristics and taxonomy matching. Runs completely offline. |
| `pehchaan` | `PehchaanAgent` | Named Entity Recognition (Judges, Parties, Acts) | 🟢 **Working** | Heuristic entity labeler. Functional without external services. |
| `ecourts` | `ECourtsAgent` | eCourts CNR case data | 🔴 **Blocked** | Fails with timeout when offline / without active internet. |
| `case_retrieval` | `MilaanAgent` | Docket & register retrieval | 🔴 **Blocked** | Fails on eCourts external dependency. |
| `legal_research` | `Khoj` | Evidence-based legal research | 🟡 **Degraded** | Requires Qdrant + LLM. Fails if either is offline. |
| `summarization` | `SaarAgent` | Executive brief summarizer | 🟡 **Degraded** | Requires LLM JSON response. Fragile if local model outputs non-JSON. |
| `orchestrator` | `SutradharAgent` | Multi-agent workflow router | 🟡 **Degraded** | Chains Khoj and Milaan. If subagents fail, reports empty stages. |
| `opposing_counsel` | `VakilAgent` | Opposing legal arguments | 🟡 **Degraded** | Requires LLM prompt. Fails if LLM times out. |
| `judge` | `NyayaAgent` | Simulated judge assessment | 🟡 **Degraded** | Requires LLM prompt (2000 tokens). Can exceed HTTP timeout on CPU. |
| `hearing_evaluator` | `TulaAgent` | Evaluates argument quality | 🟡 **Degraded** | Requires LLM prompt. |
| `witness` | `SakshiAgent` | Simulated witness testimony | 🟡 **Degraded** | Requires LLM prompt. |
| `citation_verification`| `SatyaAgent` | Verifies source citations | 🟢 **Working** | Deterministic regex/text matching against extracted text. |
| `similar_case` | `SamanAgent` | Comparative precedent analysis | 🟡 **Degraded** | Requires candidate list and LLM reasoning. |

---

## 9. Frontend-to-Backend Contract Discrepancies

Running `npx tsc --noEmit` in `frontend/` reveals critical type discrepancies between the backend schemas and frontend expectations:

1. **`CaseAnalysisPage.tsx`:**
   - Expects `Citation` to have property `kind`, but the API returns `{ id, label, excerpt, ... }` without `kind`.
   - Nullability mismatches on `text: string; page?: number | null` vs `string[]`.
2. **`CaseOverviewPage.tsx` & `CaseArchivePage.tsx`:**
   - Looks for `nextHearing`, `jurisdiction`, and `ownerId` directly on `CaseDetail`, which are either omitted or nested in `metadata`.
3. **`SimilarCasesPage.tsx`:**
   - References properties `url`, `court`, `date`, `citation`, `provisions`, `reason`, `relevance`, `source` directly on `SimilarCase`, while backend returns a different schema structure.
4. **`SupremeCourtJudgementsPage.tsx`:**
   - Case convention mismatch: `source_document_title` (snake_case) vs `sourceDocumentTitle` (camelCase).

---

## 10. Prioritized Remediation Roadmap

```mermaid
flowchart TD
    A["1. Start Core Services (PostgreSQL + Redis)"] --> B["2. Run Alembic Migrations (alembic upgrade head)"]
    B --> C["3. Add Qdrant Graceful Fallback (KeywordSearch when Qdrant down)"]
    C --> D["4. Fix Frontend TypeScript Contract Mismatches (Align schemas)"]
    D --> E["5. Enhance LLM Factory (Log errors, optimize CPU timeout)"]
    E --> F["6. Add Mock Fallback for eCourts API (Enable offline agent tests)"]
```

1. **Phase 1: Restore Local Infrastructure**
   - Start PostgreSQL and Redis locally or via Docker.
   - Run `alembic upgrade head` to materialize the tables.
2. **Phase 2: Add Resilient Fallbacks to Backend**
   - In `backend/services/case_chat.py` and `main.py`, allow `CaseChatService` to operate with `KeywordSearch` when Qdrant is unreachable.
   - Add mock fallback mode in `backend/ecourts/client.py` when `ECOURTSINDIA_ENABLED=false` or when offline.
3. **Phase 3: Fix Frontend TypeScript Contract**
   - Update `frontend/src/types/` and page files (`CaseAnalysisPage.tsx`, `SimilarCasesPage.tsx`, `SupremeCourtJudgementsPage.tsx`) to match backend schema responses.
4. **Phase 4: LLM Optimization**
   - Switch development mode to use Claude or a fast mock LLM for local interactive simulation to prevent CPU timeouts with Bharat-GGUF.

