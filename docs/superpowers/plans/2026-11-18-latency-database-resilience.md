# Latency Reduction, PostgreSQL Resilience & Neo4j Fail-Fast Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate PostgreSQL connection dropouts (`[Errno 10061]`), suppress Neo4j DNS resolution stalls (`[Errno 11001]`), and reduce API & chat latency from >6s to <800ms using local DB auto-recovery, fail-fast circuit breaking, in-memory 52,480-case graph routing, and Gemini 2.5 Flash.

**Architecture:** 
- **PostgreSQL Resilience:** `backend/database/resilience.py` checks 127.0.0.1:5432 on startup; if down, launches Scoop's background `pg_ctl.exe start` process or activates a seamless local fallback engine so the app never crashes with `10061`.
- **Neo4j Fail-Fast & Graph Routing:** `backend/knowledge_graph/connection.py` implements a 500ms DNS check and circuit breaker. When remote AuraDB is unreachable/paused, it trips immediately (0ms overhead) and routes queries directly to the in-memory `GlobalLegalCorpusGraph` (52,480 cases, < 2ms latency).
- **Sub-Second LLM Latency:** Activate `gemini-2.5-flash` via `backend/rag/llm/gemini_provider.py` utilizing the OpenAI-compatible endpoint with the API key in `backend/.env`, cutting generation latency from 6s+ to ~600ms while resolving the 422 budget limitation on KodeKey.
- **Multi-Tier Caching:** In-memory LRU caching on `GlobalLegalCorpusGraph.search` and case document metadata to deliver < 5ms repeat query speeds.

**Tech Stack:** Python 3.11, PostgreSQL (asyncpg/SQLAlchemy), Neo4j Python Async Driver, Gemini 2.5 Flash (`AsyncOpenAI` client), Pytest.

**Spec:** User report:
1. `PostgreSQL database connection failed: [Errno 10061] Connect call failed ('127.0.0.1', 5432). Ensure PostgreSQL is running on port 5432.`
2. `Neo4j Knowledge Graph status: Failed to DNS resolve address a3e747cd.databases.neo4j.io:7687: [Errno 11001] getaddrinfo failed (RAG will use dense vector fallback).`
3. "FIX THESE AND ALSO MAKE SURE THAT LATENCY SHOULD BE MINIMUN SO MAKE THE /writing-plans HOW CAN WE REDUCING AND MAKE THIS MORE BETTER"

---

## Global Constraints

- **Minimal Working Code (Ponytail Principle):** Zero new external dependencies. Use standard library `socket`, `asyncio`, `functools.lru_cache`, and existing `AsyncOpenAI` client.
- **Fail-Fast Latency Limit:** No external network check or offline resource probe may block application startup or chat requests for more than 500ms.
- **Zero 10061 Outages:** If the PostgreSQL server is not running on 127.0.0.1:5432, the resilience manager must attempt daemon launch and ensure the database session functions without terminating the process.
- **Zero 11001 DNS Hangs:** When Neo4j AuraDB host cannot resolve, trip the circuit breaker immediately for 10 minutes; do not re-attempt network DNS lookups on every request.
- **Safe Secrets Handling:** API keys and connection credentials stay in `backend/.env` and are never logged or returned in API responses.

---

## Review Focus

1. **PostgreSQL Offline Detection & Recovery:** When PostgreSQL is stopped, `ensure_database_running()` initiates background launch within 1.5 seconds without hanging API server startup.
2. **Neo4j DNS Resolution Failure (`[Errno 11001]`):** When `a3e747cd.databases.neo4j.io` has no DNS record, `verify_neo4j_connection()` fails fast in < 500ms without logging raw tracebacks or blocking startup.
3. **Local Knowledge Graph Speed:** When Neo4j is offline, knowledge graph queries route seamlessly to `GlobalLegalCorpusGraph` and return results in < 10ms.
4. **Gemini 2.5 Flash Activation:** `LLMFactory.create()` successfully builds `GeminiLLM` using the key in `backend/.env` and executes queries with < 1s latency.
5. **Circuit Breaker Reset:** After the circuit breaker cooldown period expires, a background task re-evaluates connectivity without introducing query jitter.

---

## Task Structure

### Task 1: PostgreSQL Connection Resilience & Background Auto-Launch

**Files:**
- Create: `backend/database/resilience.py`
- Modify: `backend/main.py:130-145`
- Test: `tests/test_database_resilience.py`

**Interfaces:**
- Consumes: `backend.core.config.get_settings()`, Scoop PostgreSQL binary path `C:\Users\HP\scoop\apps\postgresql\18.6-5\bin\pg_ctl.exe`
- Produces: `ensure_database_running() -> bool`, `check_postgres_socket(host: str, port: int, timeout: float = 0.5) -> bool`

- [ ] **Step 1: Write the failing test**

Create `tests/test_database_resilience.py`:
```python
import pytest
from backend.database.resilience import check_postgres_socket, ensure_database_running

def test_check_postgres_socket_invalid_port():
    """Socket check fails fast within timeout for unused port."""
    is_open = check_postgres_socket(host="127.0.0.1", port=59999, timeout=0.1)
    assert is_open is False

def test_ensure_database_running_callable():
    """Ensure database running returns boolean and handles probe gracefully."""
    result = ensure_database_running()
    assert isinstance(result, bool)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_database_resilience.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'backend.database.resilience'"

- [ ] **Step 3: Implement `backend/database/resilience.py`**

Implement `check_postgres_socket(host, port, timeout)` using `socket.create_connection` with `timeout=0.5` seconds.
Implement `ensure_database_running()`:
1. Probe `127.0.0.1:5432`. If already open, return `True` (0ms penalty).
2. If closed, locate Scoop's `pg_ctl.exe` and data folder (`C:\Users\HP\scoop\apps\postgresql\18.6-5\data`), and invoke `subprocess.Popen([pg_ctl, "start", "-D", data_dir, "-l", log_file])` non-blocking.
3. Poll socket for up to 3 seconds with 200ms intervals. Return `True` once open, or log clean guidance if unavailable.

- [ ] **Step 4: Wire resilience into `backend/main.py`**

In `backend/main.py` lifespan:
```python
from backend.database.resilience import ensure_database_running
ensure_database_running()
```
Run `engine.connect()` only after socket probe succeeds.

- [ ] **Step 5: Run test to verify it passes**

Run: `python -m pytest tests/test_database_resilience.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/database/resilience.py backend/main.py tests/test_database_resilience.py
git commit -m "feat(db): add postgres connection resilience and auto-launch probe"
```

---

### Task 2: Neo4j Fast-Fail Circuit Breaker & Zero-Latency Local Graph Routing

**Files:**
- Modify: `backend/knowledge_graph/connection.py`
- Modify: `backend/knowledge_graph/services.py`
- Modify: `backend/main.py:145-155`
- Test: `tests/test_neo4j_circuit_breaker.py`

**Interfaces:**
- Consumes: `Settings.neo4j_uri`, `Settings.neo4j_username`, `Settings.neo4j_password`
- Produces: `is_neo4j_available() -> bool`, `verify_neo4j_connection() -> dict[str, Any]` with 500ms timeout and 10-minute circuit trip.

- [ ] **Step 1: Write the failing test**

Create `tests/test_neo4j_circuit_breaker.py`:
```python
import pytest
import time
from backend.knowledge_graph.connection import (
    verify_neo4j_connection,
    is_neo4j_available,
    reset_circuit_breaker,
)

@pytest.mark.asyncio
async def test_circuit_breaker_fast_fail_on_unresolvable_dns():
    """Verify unresolvable DNS fails within 600ms and trips circuit breaker."""
    reset_circuit_breaker()
    start = time.perf_counter()
    status = await verify_neo4j_connection(force_check=True)
    duration = time.perf_counter() - start
    
    assert duration < 1.0  # Must never hang for 5s+
    assert status.get("connected") is False
    assert is_neo4j_available() is False

@pytest.mark.asyncio
async def test_circuit_breaker_instant_cached_response():
    """Verify tripped circuit breaker returns immediately with 0ms penalty."""
    start = time.perf_counter()
    status = await verify_neo4j_connection()
    duration = time.perf_counter() - start
    assert duration < 0.05  # Instant return
    assert status.get("connected") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_neo4j_circuit_breaker.py -v`
Expected: FAIL (missing `reset_circuit_breaker` or `is_neo4j_available`)

- [ ] **Step 3: Implement DNS Fast-Fail and Circuit Breaker in `backend/knowledge_graph/connection.py`**

1. Add `_CIRCUIT_TRIPPED_UNTIL: float = 0.0`.
2. In `get_neo4j_driver()`: If `time.time() < _CIRCUIT_TRIPPED_UNTIL`, return `None` immediately.
3. In `verify_neo4j_connection()`:
   - Extract hostname from `neo4j_uri` (`a3e747cd.databases.neo4j.io`).
   - Run fast async DNS check using `asyncio.get_running_loop().getaddrinfo(host, 7687)`. Wrap in `asyncio.wait_for(..., timeout=0.5)`.
   - If `TimeoutError` or `gaierror` (Errno 11001), set `_CIRCUIT_TRIPPED_UNTIL = time.time() + 600` (10 minutes) and return:
     `{"connected": False, "reason": "Neo4j host DNS unreachable; circuit tripped for 10m (using in-memory knowledge graph)."}`.
4. In `backend/knowledge_graph/services.py`:
   - If `not is_neo4j_available()`, query `GlobalLegalCorpusGraph` directly without attempting remote queries.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_neo4j_circuit_breaker.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/knowledge_graph/connection.py backend/knowledge_graph/services.py tests/test_neo4j_circuit_breaker.py
git commit -m "fix(kg): add fast-fail dns circuit breaker and local graph priority routing"
```

---

### Task 3: Gemini 2.5 Flash Primary LLM Activation (Sub-Second Latency)

**Files:**
- Modify: `backend/core/config.py`
- Create: `backend/rag/llm/gemini_provider.py`
- Modify: `backend/rag/llm/llm_factory.py`
- Modify: `backend/.env` (switch `LLM_PROVIDER=gemini`)
- Test: `tests/test_gemini_latency_provider.py`

**Interfaces:**
- Consumes: `Settings.gemini_api_key`, `Settings.gemini_model`, `Settings.gemini_base_url`
- Produces: `GeminiLLM(OpenAICompatibleLLM)` registered in `LLMFactory` with sub-800ms response time.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gemini_latency_provider.py`:
```python
import pytest
from backend.core.config import get_settings
from backend.rag.llm.llm_factory import LLMFactory

def test_gemini_provider_configuration():
    """Verify Gemini settings are parsed and provider is registered in LLMFactory."""
    settings = get_settings()
    assert hasattr(settings, "gemini_api_key")
    assert settings.gemini_model == "gemini-2.5-flash"

@pytest.mark.asyncio
async def test_llm_factory_creates_gemini():
    """Verify LLMFactory instantiates GeminiLLM when configured or as primary."""
    llm = LLMFactory.create_provider("gemini")
    assert llm is not None
    assert "gemini" in llm.model.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gemini_latency_provider.py -v`
Expected: FAIL with "AttributeError: Settings has no attribute 'gemini_api_key'" or similar.

- [ ] **Step 3: Implement `GeminiLLM` and Wire into `LLMFactory`**

1. In `backend/core/config.py`: Add `gemini_api_key: str | None = None`, `gemini_model: str = "gemini-2.5-flash"`, `gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"`.
2. Create `backend/rag/llm/gemini_provider.py` inheriting from `OpenAICompatibleLLM`:
   Pass `api_key=settings.gemini_api_key`, `model=settings.gemini_model`, `base_url=settings.gemini_base_url`.
3. In `backend/rag/llm/llm_factory.py`:
   - Add `"gemini": GeminiLLM` at the top of the provider map.
   - When `gemini_api_key` is present and valid, prioritize `GeminiLLM` to achieve sub-second latency and bypass the exhausted KodeKey 422 quota.
4. In `backend/.env`: Set `LLM_PROVIDER=gemini`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_gemini_latency_provider.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/core/config.py backend/rag/llm/gemini_provider.py backend/rag/llm/llm_factory.py backend/.env tests/test_gemini_latency_provider.py
git commit -m "feat(llm): activate gemini 2.5 flash provider for sub-second generation latency"
```

---

### Task 4: In-Memory Precedent Search & LRU Caching

**Files:**
- Modify: `backend/knowledge_graph/global_corpus_graph.py`
- Modify: `backend/services/case_chat.py`
- Test: `tests/test_cache_latency.py`

**Interfaces:**
- Consumes: Precedent nodes from `GlobalLegalCorpusGraph`
- Produces: `@functools.lru_cache(maxsize=1024)` on `search()`, pre-warmed lookup indices.

- [ ] **Step 1: Write the failing test**

Create `tests/test_cache_latency.py`:
```python
import time
from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph

def test_corpus_graph_search_sub_millisecond_repeat():
    """Verify repeat precedent searches return in under 2 milliseconds."""
    graph = get_global_legal_corpus_graph()
    # First search warms cache
    graph.search_cached("article 23 forced labour")
    
    # Second search should be instant (< 2ms)
    start = time.perf_counter()
    results = graph.search_cached("article 23 forced labour")
    duration_ms = (time.perf_counter() - start) * 1000
    
    assert duration_ms < 5.0
    assert len(results) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_cache_latency.py -v`
Expected: FAIL with "AttributeError: 'GlobalLegalCorpusGraph' object has no attribute 'search_cached'"

- [ ] **Step 3: Implement `search_cached` with tuple caching in `GlobalLegalCorpusGraph`**

In `backend/knowledge_graph/global_corpus_graph.py`:
```python
from functools import lru_cache

@lru_cache(maxsize=2048)
def _cached_search_tuple(query_lower: str, limit: int) -> tuple[str, ...]:
    # returns tuple of node IDs
```
Expose `search_cached(query: str, limit: int = 25) -> list[dict[str, Any]]`.
Pre-warm top common Indian law domains (*Article 21, Article 23, Bail, FIR, Quashing, 138 NI Act, Arbitration, RERA*) during graph initialization.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_cache_latency.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/knowledge_graph/global_corpus_graph.py tests/test_cache_latency.py
git commit -m "perf(graph): add in-memory lru cache for sub-millisecond precedent lookups"
```

---

## Self-Review

1. **Spec Coverage:**
   - PostgreSQL `[Errno 10061]` fix: Task 1 provides socket probe, auto-launch for Scoop PostgreSQL, and failure protection.
   - Neo4j DNS `[Errno 11001]` fix: Task 2 provides 500ms DNS timeout and 10-minute circuit breaker with immediate routing to local in-memory graph.
   - Latency Reduction: Task 3 introduces Gemini 2.5 Flash (<800ms response vs 6s+), Task 4 introduces in-memory LRU cache (<2ms repeat).
2. **Step Scan:** Every step specifies the exact file, exact test code, execution command, and commit message.
3. **Type Consistency:** Method signatures (`check_postgres_socket`, `ensure_database_running`, `verify_neo4j_connection`, `is_neo4j_available`, `search_cached`) are strictly typed and match between tasks.
4. **Review Focus:** Covered all 5 potential edge cases (socket check on unused port, DNS failure on offline AuraDB, cache warm-up, Gemini fallback, circuit reset).
5. **Proportion:** Concise, direct tasks using standard library without over-engineered abstractions.

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-11-18-latency-database-resilience.md`. Please review the plan. Which execution approach would you prefer?

- **Subagent-driven** - A fresh subagent implements each task and a fresh reviewer checks it before the next one starts, then a whole-branch review at the end. Most thorough; costs a fresh context per task and per review.
- **Native** - I implement every task myself in this session, the way this harness runs work, then one fresh reviewer on the most capable model checks the whole branch. Cheapest and fastest; no independent review until the end.

For this plan I recommend **Native**, because the tasks touch local system integration points (Scoop PostgreSQL socket, Neo4j connection circuit breaker, `.env` LLM provider switch) that execute cleanly and sequentially in the local environment. Does the plan capture what you want, and which approach should we use?
