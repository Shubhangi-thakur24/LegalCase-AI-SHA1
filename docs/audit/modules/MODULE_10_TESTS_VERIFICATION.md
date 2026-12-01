# Module 10 Audit Report: Test Suite & Verification Baseline

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Test Runner Config, Isolation, Assertion Quality, Security Coverage Gaps)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Local Execution Baseline Observed

- **`backend` syntax check (`compileall -q backend`):** **PASSED** (`exit 0`).
- **`pytest --collect-only -q`:** Collected **449 tests** from `tests/` only (with 3 `StarletteDeprecationWarning`s on `HTTP_422_UNPROCESSABLE_ENTITY`).
- **Offline Security/Unit Subset (`pytest -q tests/test_security.py tests/test_auth_audit_units.py tests/test_firebase_admin_unit.py tests/test_case_permission.py tests/test_normalizer.py`):** Printed `.................................F.FF` (33 passed, 3 failed) before timing out/hanging on a later test (`task-106` cancelled).
- **`frontend` TypeScript check (`npx tsc --noEmit`):** **FAILED** (2 errors in `VerifyOTPPage.tsx:1` and `firebase.ts:255`).
- **`frontend` Vite build (`npm run build`):** **PASSED** (`dist/index.html 2,076.97 kB`).
- **`frontend` unit tests (`node --test` across 7 non-Firebase `.test.mjs` files):** **PASSED** (`23/23` tests).

---

## 2. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M10-01** | Security Coverage | `backend/knowledge_graph/router.py:33-47` | **Untested cross-tenant IDOR on `GET /api/v1/knowledge-graph/cases/{case_id}`.** `backend/knowledge_graph/tests/test_schemas.py` covers only Pydantic schemas; zero HTTP/authorization tests exist for the router. | Add `get_authorized_case` to the router and add cross-user `403`/`404` `TestClient` tests. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M10-02** | Test Config | `pytest.ini:1-3` vs `pyproject.toml:16-21`, `backend/api/qa.py:143` | **Conflicting `pytest.ini` vs `pyproject.toml` excludes 52 backend test files.** `pytest.ini` sets `testpaths = tests`, causing `pytest` (and `qa.py`'s release gate) to ignore all tests inside `backend/` (including SSRF, ML API, eCourts, search, RAG, and KG schema tests). | Consolidate `testpaths = ["tests", "backend"]` and `asyncio_mode = "auto"` in one config and gate live tests behind `@pytest.mark.live`. |
| **M10-03** | Test Isolation | `tests/conftest.py:17-26, 63-95` | **Falls back to primary `DATABASE_URL` & permanently commits test rows.** When `TEST_DATABASE_URL` is unset, `test_cases.py` and `test_case_intake_batch_api.py` write permanent `User`/`Case`/`Document` records into the configured dev DB (and fail when PostgreSQL is offline). | Require an isolated `TEST_DATABASE_URL` (`*_test`) and wrap tests in rollback teardown. |
| **M10-04** | Tautological Test | `tests/test_security.py:105-115` | **Tautological refresh-expiry assertion.** Checks `refreshed_at >= refreshed_at - timedelta(days=days)`, which passes regardless of actual expiry offset. | Bracket `refresh_expiry()` with `before`/`after` UTC timestamps and assert `before + days <= refreshed_at <= after + days`. |
| **M10-05** | Broken Test Mock | `tests/test_security.py:254-282, 402-441` | **CSRF tests set `scope["cookies"]` (ignored by Starlette) and catch broad `Exception`.** `validate_csrf` sees `{}` cookies, so `hmac.compare_digest` mismatch rejection and missing-header-with-cookie checks are never exercised. | Send `(b"cookie", ...)` in `scope["headers"]`, test a valid roundtrip, and assert `HTTPException` (`status_code == 403`). |
| **M10-06** | Weakened Assertion | `tests/test_security.py:490-512`, `test_firebase_admin_unit.py:89-98` | **Firebase wrong-audience test asserts acceptance.** Tests leave `firebase_admin_project_id` unset and assert acceptance of `"different-project"` tokens instead of testing rejection. | Configure `firebase_admin_project_id = "expected-project"` and assert `ValueError` on mismatched `aud`. |
| **M10-07** | External Dependency | `backend/agents/similar_case/tests/test_agent.py:94-333`, `summarization/tests/test_agent.py:54-124` | **Agent tests call live LLM APIs / local `.gguf` files and `pytest.skip`/`pytest.fail`.** Un-runnable offline in CI; `test_llm_failure_reported_as_failure` performs live outbound HTTP requests. | Mark live tests with `@pytest.mark.live` and add deterministic mocked-LLM unit tests. |
| **M10-08** | Security Coverage | `backend/api/auth.py` (14 routes), `legal_sources.py`, `qa.py`, `knowledge_graph_build.py`, `knowledge_graph_web.py`, `web_research.py`, `case_chat.py`, `cases.py`, `documents.py`, `web_research` SSRF & prompt injection | **Zero HTTP integration tests across Auth lifecycle, Admin RBAC (`qa.py`/`legal_sources.py`), KG build, Web Research, Case Chat Analysis, and Prompt Injection / Redirect SSRF.** Critical bugs (self-assigned `ADMIN` role, `qa.py` role casing, token leakage in HTTP JSON, unauthenticated avatar download, `legal_sources` `await` crash, `cases.py` `NameError`) escaped detection. | Add `TestClient` security & contract suites for all 19 registered routers, plus redirect SSRF and prompt-injection tests. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M10-09** | Test Runner / Hygiene | `frontend/package.json:6-10`, `frontend/tests/firebaseAuth.test.mjs:9, 13-20` | **No `"test"` script in `frontend/package.json`; hardcoded Windows path `C:/Users/HP/...`; 7 leftover `.tmp-firebase-*.mjs` files on disk.** | Add `"test"` script, compute `ROOT` via `import.meta.url`, clean temp files in `finally`, and delete committed `.tmp-*` files. |
| **M10-10** | Dead / Placeholder Tests | `tests/test_health.py:1-21`, `backend/document_intelligence/tests/{conftest,test_ocr_engine,test_text_extractor,test_router,test_pipeline,test_inference_client,test_evaluation}.py` | **`tests/test_health.py` is a router copy with 0 tests; 7 files in `document_intelligence/tests/` are empty/import-only stubs.** | Replace with real `TestClient` / unit assertions or remove empty stubs. |
| **M10-11** | Over-Mocked Tests | `tests/test_security.py:563-972`, `test_case_permission.py:10-19`, `test_document_processing_api.py:61-64`, `test_document_precedents.py` | **Auth unit tests bypass SlowAPI/FastAPI/validation via `.__wrapped__`; `FakeDatabase` ignores SQL `WHERE` clauses; API tests monkeypatch `get_authorized_case` to no-op.** | Test real FastAPI HTTP routes, inspect SQL predicates (including `revoked_at`), and assert real 403/404 IDOR enforcement. |
| **M10-12** | Fixture Corruption | `tests/test_stt.py:417-427` | **Teardown assigns 4-tuple fixture `(client, db, case, user)` to `dependency_overrides[get_current_user]`.** Breaks subsequent tests with `TypeError`. | Save and restore the previous callable override in `finally`. |
| **M10-13** | External Binary | `tests/test_ocr_engine.py`, `test_processor.py:50,105`, `test_doc_agent.py`, `test_dox_extraction.py` | **Unit tests shell out to local Tesseract binary & system fonts.** | Tag with `@pytest.mark.ocr` and add fast mocked-OCR unit tests. |
| **M10-14** | Coverage Gap | `backend/api/documents.py:370`, `backend/api/auth.py:828` | **Zero HTTP upload-validation tests for single-document upload, `.docx`/`.txt`/`.jpg` polyglots, or `/auth/avatar` magic bytes.** | Add `TestClient` multipart upload security tests. |

### Low

- `tests/test_api_integration.py`: Interactive `input()`/`getpass()` script targeting `http://127.0.0.1:8000` (0 pytest tests); move to `scripts/`.
- `tests/test_stage4_indexing_retrieval.py:185-195`, `document_intelligence/tests/test_classifier.py:4-15`, `legal_research/tests/test_query_analyzer.py:4-7`: Weak assertions (`isinstance(results, list)`, `in ["contract", "other"]`, `"language" in result`).

