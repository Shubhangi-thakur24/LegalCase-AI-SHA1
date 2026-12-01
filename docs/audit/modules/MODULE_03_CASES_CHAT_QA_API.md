# Module 3 Audit Report: Case Management, Chat & QA APIs

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Authorization/IDOR, Correctness, API Contracts, Prompt Safety, Concurrency)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed

- **Routers:**
  - `backend/api/cases.py`
  - `backend/api/case_chat.py`
  - `backend/api/important_facts.py`
  - `backend/api/similar_cases.py`
  - `backend/api/qa.py`
- **Authorization, Schemas & Services Verified:**
  - `backend/core/case_permission.py`
  - `backend/schemas/case.py`, `case_chat.py`, `case_analysis.py`, `important_facts.py`, `search.py`, `ai_case.py`
  - `backend/services/case_chat.py`, `important_facts.py`, `case_analysis_service.py`, `ai_case_draft.py`
  - `backend/agents/orchestrator/__init__.py`, `backend/agents/orchestrator/agent.py`, `backend/agents/legal_research/agent.py`

---

## 2. Trust Boundaries & Access Model

- Case routes rely on `get_current_user` + `get_authorized_case` (`backend/core/case_permission.py`), distinguishing case owners and `CaseAccess` roles (`VIEWER`, `EDITOR`).
- `qa.py` acts as an administrative operational gate exposing server-side `npm run build` and `pytest` execution.

---

## 3. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M3-01** | Correctness / Crash | `backend/api/cases.py:35, 651, 738, 795, 1003` | **Missing `SearchResultSource` import causes HTTP 500 `NameError` on search.** `POST /api/v1/cases/{case_id}/search` references `SearchResultSource` in every search mode (`ai`, `keyword`, `advanced`, `citation`, `act_section`), crashing whenever >=1 result matches. | Import `SearchResultSource` at `backend/api/cases.py:35`. |
| **M3-02** | Security / Authz | `backend/api/qa.py:229,241,254,267` vs `backend/api/auth.py:152` | **Role casing mismatch breaks `/api/qa/*` admin gate (and pairs dangerously with `RegisterRequest.role`).** `qa.py` checks `current_user.role != "admin"` (lowercase), rejecting valid `"ADMIN"` users; conversely, because `auth.py:152` allows self-assigning `role` on `/register`, fixing casing alone without fixing `auth.py` would expose server-side `npm run build` / `pytest` execution to any public registrant. | Enforce `(current_user.role or "").upper() != "ADMIN"` via a shared `require_admin` dependency AND hardcode `role="USER"` in `auth.py:152`. |
| **M3-03** | Concurrency / DoS | `backend/api/qa.py:227-236, 265-271` | **Side-effecting `GET /api/qa/status` and `GET /api/qa/history` run subprocesses without `_lock`.** When `_last_run is None`, concurrent `GET` requests bypass `_lock` and spawn parallel `npm run build` + `pytest` subprocesses (up to 1500s each), risking CPU/RAM exhaustion and corrupting `_last_run`. | Do not run checks inside `GET` endpoints (return `"not_run"`/`_last_run`), or acquire `async with _lock:` and re-check `_last_run is None` inside the lock. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M3-04** | Security / Prompt Injection | `backend/schemas/case_chat.py:19-22`, `backend/services/case_chat.py:56, 128-138` | **Unvalidated `CaseChatRequest.language` allows direct system-prompt injection.** Any case `VIEWER` can pass arbitrary multi-line instructions in `language`, which `CaseChatService.answer` interpolates directly into `system_message`. | Constrain `language` to `Literal["en", "hi", "hinglish"]` in `CaseChatRequest` and validate against an allowlist in `CaseChatService.answer`. |
| **M3-05** | Correctness / 500 Bug | `backend/api/cases.py:680-764` | **Unhandled `DataError` (500) & broken chunk-join pagination in `_search_advanced`.** Raw filter strings (`filing_date_from`/`filing_date_to`) are passed directly to PostgreSQL `DATE` comparison (`asyncpg` raises `DataError`), and `.limit(top_k)` runs on the `(Document, DocumentChunk, Case)` join *before* deduplicating `document.id`, collapsing results. | Parse ISO dates safely (422 on invalid), validate filter value types, and deduplicate/limit at the `Document` level before chunk join. |
| **M3-06** | Security / Correctness | `backend/api/cases.py:641-645, 687-691, 785-789, 980-1026` | **Invalid `document_ids` silently dropped; AI search skips `case_id` & `processed_document_ids` checks.** Non-UUID `document_ids` hit `except (ValueError, AttributeError): pass`, silently widening search to *all* case documents; AI search (`line 981`) omits `Document.case_id == case.id` in filename lookup and does not filter by `processed_document_ids`. | Type `document_ids: list[UUID]` in `SearchRequest`, filter `Document.case_id == case.id`, and enforce `processed_document_ids` in AI search. |
| **M3-07** | Security / Authz | `backend/api/cases.py:914-919` | **`search_case_documents` omits `allowed_roles` + dead `if case is None` check.** `get_authorized_case(case_id, user, db)` runs with `allowed_roles=None`, and lines 915–919 are unreachable dead code. | Pass `allowed_roles={"VIEWER", "EDITOR"}` and remove lines 915–919. |
| **M3-08** | Security / Authz | `backend/api/case_chat.py:339-344, 420-430` | **`VIEWER` privilege escalation on `POST /api/v1/cases/{case_id}/analysis`.** Read-only `VIEWER`s can trigger expensive multi-agent/LLM analysis jobs with cherry-picked `document_ids`/`query` and overwrite the canonical latest `Analysis` row for the case owner and editors. | Restrict `start_case_analysis` to `allowed_roles={"EDITOR"}`. |
| **M3-09** | State / Transaction Bug | `backend/api/case_chat.py:159-169, 428-431` | **Unhandled commit errors leave `Analysis` permanently stuck in `PENDING`.** Lines 159–169 sit outside `try/except`, lack `session.rollback()` on prior DB errors, and `start_case_analysis` lacks `try/except SQLAlchemyError`. | Wrap lines 159–169 in `try/except` with `await session.rollback()` and fallback `FAILED` persistence. |
| **M3-10** | Concurrency / DoS | `backend/api/case_chat.py:318-455` | **Duplicate concurrent `POST /{case_id}/analysis` runs.** No check prevents concurrent requests from spawning parallel multi-agent + LLM + precedent jobs and racing on latest `Analysis`. | Guard against an active non-stale `PENDING` `Analysis` for `case_id` (`409` or return existing `202`). |
| **M3-11** | Authz / Validation | `backend/api/case_chat.py:369-382` | **Foreign/unprocessed `document_ids` silently ignored when mixed with valid IDs.** | Reject with HTTP 404/422 whenever any requested `document_id` is absent from the case's processed documents. |
| **M3-12** | Contract / Crash | `backend/api/important_facts.py:13,24,69`, `backend/schemas/important_facts.py:1-95` | **`ResponseValidationError` (500) on every `important-facts` call.** `schemas/important_facts.py` is a duplicate router defining `ImportantFactsResponse = dict[str, Any]`, while the service returns a Pydantic `BaseModel`. | Define real Pydantic `ImportantFactsResponse` / `ImportantFact` models in `backend/schemas/important_facts.py`. |
| **M3-13** | Security / DoS | `backend/api/important_facts.py:22-32` | **Missing rate limit on 50k-char LLM endpoint (`important-facts`).** Any `VIEWER` can flood the LLM provider with 50k-char requests. | Add `request: Request` and `@limiter.limit("10/minute")`. |
| **M3-14** | Security / Secrets | `backend/api/qa.py:73-96, 132, 153` | **Full `os.environ` passed to `qa` subprocesses & incomplete secret redaction.** `DATABASE_URL`, `JWT_SECRET_KEY`, and LLM/API keys are inherited by `npm`/`pytest`; `_redact()` does not scrub DB/Redis URLs or multi-token secrets; `((err or out) or "")` hides `stdout` whenever `stderr` is non-empty. | Pass a minimal allowlisted `env` dict to `_run_cmd`, scrub credential URLs in `_redact()`, and combine `out` + `err`. |
| **M3-15** | Correctness / Bug | `backend/api/qa.py:90-96, 121-123, 143` | **Wrong `cwd` for `npm run build` & unhandled `FileNotFoundError` on Windows.** Checks `FRONTEND_DIR / "package.json"`, then runs `npm run build` in `ROOT_DIR`; raw `"npm"` fails with `FileNotFoundError` (500) on Windows. | Pass `cwd=FRONTEND_DIR` for frontend build, resolve `npm` via `shutil.which` (`npm.cmd`) / `sys.executable`, and catch `OSError`. |
| **M3-16** | Contract / DoS | `backend/api/qa.py:239-263` | **`/qa/run` and `/qa/run/{check_id}` ignore request filters, return `history=[]`, and hold `_lock` synchronously for up to 25 min.** | Filter checks by `categories`/`checkIds`/`check_id` (404 on unknown), retain bounded run history, and add rate limiting. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M3-17** | Contract / Correctness | `backend/api/cases.py:111-131` vs `tests/test_cases.py:25-44` | **`create_case` drops `language` and `intake_request_id`.** Breaks idempotency on `intake_request_id` retries and skips automatic language detection. | Check `Case.intake_request_id == payload.intake_request_id` scoped to `Case.owner_id == user.id` (409 on cross-user conflict) and persist `language`. |
| **M3-18** | DoS / Pagination | `backend/api/cases.py:183-211` | **Unbounded `GET /api/v1/cases` query.** Loads and serializes every owned/shared case with full text fields. | Add `limit` (`le=100`) and `offset` query parameters. |
| **M3-19** | Correctness / Query | `backend/api/cases.py:630-635, 695-704, 774-779` | **Unescaped `ILIKE` wildcards (`%`, `_`), cross-chunk false positives, and missing `Document.status` filter.** Matching `Document.normalized_text` returns unrelated chunks; `"%"` matches all documents. | Escape `\`, `%`, `_` in `ilike`, match `DocumentChunk.text` only, and filter `Document.status.in_(["PROCESSED", "REVIEW_REQUIRED"])`. |
| **M3-20** | State Consistency | `backend/api/cases.py:525-564` | **`delete_case` leaves orphaned Qdrant vectors, in-memory BM25 chunks, Neo4j nodes, and files on disk.** | Clean up vectors, BM25 entries, and stored files when deleting a case. |
| **M3-21** | Contract / Validation | `backend/schemas/case_chat.py:12-17`, `schemas/search.py:32-36`, `api/cases.py:316-325, 972-977` | **Whitespace-only `query` returns 503/502 instead of 422.** | Reject blank `query.strip() == ""` via Pydantic `field_validator`. |
| **M3-22** | Confidentiality | `backend/api/case_chat.py:219-252, 408-417` | **Confidential document text sent to external `PRECEDENT_INFERENCE_URL`.** `_similar_cases_query` embeds up to 2,000 chars of `document.normalized_text` when `payload.query` is omitted. | Derive query from non-sensitive metadata/legal issues or require explicit user opt-in/query. |
| **M3-23** | Security / Error Leak | `backend/agents/orchestrator/__init__.py:13-14`, `backend/api/case_chat.py:130-133` | **Raw `str(exc)` persisted in `Analysis.failure_reason` and exposed via `GET /{case_id}/analysis`.** | Store a generic failure message and log the raw exception server-side. |
| **M3-24** | Correctness / Contract | `backend/api/case_chat.py:300-315` | **`GET /{case_id}/analysis` misses `analysis_type` filter & crashes on `ValidationError`.** | Filter by `Analysis.analysis_type == ANALYSIS_TYPE` and handle `ValidationError` safely. |
| **M3-25** | Security / Prompt Injection | `backend/services/important_facts.py:163-166, 222-224, 274-278` | **`</source_document>` breakout in `important_facts` prompt.** | Strip/escape `<source_document>` tags or use randomized boundary delimiters. |
| **M3-26** | Config / Error Leak | `backend/api/important_facts.py:72-90`, `backend/services/important_facts.py:195-206` | **Env var details leaked in 503 & `os.getenv` bypasses `get_settings()`.** | Return generic 503 detail and resolve LLM config via `get_settings()` / `LLMFactory`. |
| **M3-27** | Correctness | `backend/api/similar_cases.py:51-59` | **Missing `analysis_type` and `status == "READY"` filter in `GET /{case_id}/similar`.** Active `PENDING`/`FAILED` runs hide prior valid similar cases. | Filter `Analysis.analysis_type == "case_analysis", Analysis.status == "READY"`. |
| **M3-28** | Security / Validation | `backend/schemas/case_analysis.py:93`, `backend/api/similar_cases.py:65` | **Unvalidated `SimilarCaseResponse.url` allows `javascript:`/`data:` URIs.** | Restrict `url` to `http://`/`https://` schemes. |

### Low

- **`backend/api/cases.py:272-276`:** Loads full `Document` ORM rows (`raw_text`) unnecessarily just to check processed status/IDs.
- **`backend/api/cases.py:385-387`:** `line_end` off-by-one when `quote` ends with `\n`.
- **`backend/api/cases.py:570` / `schemas/search.py:92-153`:** Duplicate `Optional` import and duplicate `SearchResponse` class definition.
- **`backend/api/case_chat.py:108-116` & `agents/orchestrator/agent.py:42-54`:** `AgentContext` omits `ecourts_service` (so `MilaanAgent` always fails inside `SutradharAgent`) and `SutradharAgent` never sets `WorkflowResult.analysis`.
- **`backend/services/important_facts.py:99-104`:** Sequential cursor regresses backwards on out-of-order LLM quotes.
- **`backend/api/similar_cases.py:32-41`:** Missing `@limiter.limit` decorator.
- **`backend/core/case_permission.py:44`:** Case-sensitive `access.access_role` check against `allowed_roles`.

---

## 4. Needs Validation & Verification Status
- DB-backed tests in `tests/test_cases.py`, `tests/test_case_intake_batch_api.py` require a running PostgreSQL cluster (offline during this audit).
- `backend/api/qa.py`, `important_facts.py`, `similar_cases.py`, `case_chat.py` currently have minimal or zero HTTP integration coverage (see Module 10).

