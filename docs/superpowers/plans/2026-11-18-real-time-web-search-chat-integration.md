# Real-Time Web Search & Case Chat Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable and integrate real-time Indian legal web research (Indian Kanoon, India Code, Supreme Court, DuckDuckGo) directly into the AI Case Chat pipeline for both standard and streaming responses, allowing users to query live precedents, statutes, and citations seamlessly even when no case documents are uploaded.

**Architecture:**
- In `backend/core/config.py` and `backend/.env`, declare and enable `web_search_enabled` and update `web_search_host_allowlist` to include search domains (`indiankanoon.org`, `duckduckgo.com`).
- In `backend/web_research/connectors/duckduckgo.py`, use standard browser headers to prevent bot-detection rejection on public search endpoints.
- In `backend/api/web_research.py`, ensure case ID parameters are safely coerced to UUID objects for SQLAlchemy compatibility.
- In `backend/api/cases.py`, wire real-time web research into `chat_with_case` and `stream_chat_with_case`:
  - When in `"web"` mode or when a case has no processed documents in `"all"` mode, execute live web research and return grounded answers with clickable external source citations.
  - When in `"all"` mode with processed documents, concurrently run live web research alongside case document retrieval, streaming citations and appending the live precedent analysis to the answer.
- In `frontend/src/api/chat.ts` and `frontend/src/components/legal/Badges.tsx`, map citations with `kind: "web"` and render them as clickable `"Live Web"` badges with external link routing.

**Tech Stack:** FastAPI, Python 3.11, Pydantic 2, SQLAlchemy (asyncio), Vite, React 19, Lucide React, Pytest.

---

## Global Constraints

- **Minimal Code & Zero Extra Dependencies (Ponytail Principle)**: Implement real-time web retrieval and streaming using existing FastAPI, SSE, and `WebResearchOrchestrator` primitives.
- **Strict Evidence Citation Fidelity**: All web citations must include authentic external URLs, clear source references (`W1`, `W2`, etc.), and excerpted passage text.
- **Non-Negotiable User Experience**: An empty case must never block the user with hard document errors when asking general or web-scoped legal queries.

---

## Task Structure

### Task 1: Enable Web Search Connectors & Host Allowlists
- [x] Declare `web_search_enabled`, `web_search_provider`, `web_search_timeout_seconds`, and `web_search_host_allowlist` in `backend/core/config.py`.
- [x] Update `backend/.env` allowlist with `indiankanoon.org` and `duckduckgo.com`.
- [x] Verify `build_registry()` registers all connectors as `enabled=True`.

### Task 2: Connector Security & User-Agent Hardening
- [x] Update `DuckDuckGoConnector.search` to use `STANDARD_BROWSER_HEADERS` to avoid 403 bot blocks.
- [x] Add safe UUID coercion in `backend/api/web_research.py`.

### Task 3: Grounded Real-Time Web Search in Standard Chat
- [x] Update `chat_with_case` in `backend/api/cases.py` to handle `"web"` and `"all"` modes.
- [x] Allow live web research when case documents are not yet uploaded.
- [x] Synthesize live web findings into the AI chat answer text and return `CaseChatCitation` with `kind="web"`.

### Task 4: Real-Time Web Precedent Streaming in SSE Chat
- [x] Update `stream_chat_with_case` in `backend/api/cases.py` to support `"web"` and `"all"` modes.
- [x] Concurrently run live web research and emit SSE `citations` events containing web URLs and titles.
- [x] Stream synthesized precedent analysis tokens to the client.

### Task 5: Frontend Live Web Citation Styling
- [x] Update `mapCitations` in `frontend/src/api/chat.ts` to preserve `kind="web"`.
- [x] Add `web: { tone: "navy", label: "Live Web" }` in `frontend/src/components/legal/Badges.tsx`.
- [x] Verify external URLs open in a new tab when clicked.

### Task 6: Unit Testing & Frontend Verification
- [x] Add test cases to `tests/test_realtime_case_chat.py`.
- [x] Verify Python test suite passes with `pytest`.
- [x] Verify frontend builds with `npm --prefix frontend run build`.
