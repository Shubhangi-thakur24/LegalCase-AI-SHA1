# LegalCase AI — Module-by-Module Deep Audit Index

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Correctness, Code Quality, API Contracts, Test Baseline)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Module Audit Reports

| # | Module | Report | Critical | High | Medium | Low / Info |
|---|---|---|---:|---:|---:|---:|
| **1** | Core, Auth, Config & Secrets | [MODULE_01_CORE_AUTH_CONFIG.md](./MODULE_01_CORE_AUTH_CONFIG.md) | 4 | 4 | 8 | 2 |
| **2** | Database, Migrations & Schemas | [MODULE_02_DATABASE_MIGRATIONS_SCHEMAS.md](./MODULE_02_DATABASE_MIGRATIONS_SCHEMAS.md) | 1 | 9 | 11 | 3 |
| **3** | Case Management, Chat & QA APIs | [MODULE_03_CASES_CHAT_QA_API.md](./MODULE_03_CASES_CHAT_QA_API.md) | 3 | 13 | 12 | 7 |
| **4** | Documents & Document Intelligence | [MODULE_04_DOCUMENTS_INTELLIGENCE.md](./MODULE_04_DOCUMENTS_INTELLIGENCE.md) | 1 | 9 | 10 | 4 |
| **5** | AI Agents & Courtroom Services | [MODULE_05_AI_AGENTS_COURTROOM.md](./MODULE_05_AI_AGENTS_COURTROOM.md) | 0 | 6 | 9 | 7 |
| **6** | RAG, Vectorstore & Knowledge Graph | [MODULE_06_RAG_VECTORSTORE_KG.md](./MODULE_06_RAG_VECTORSTORE_KG.md) | 3 | 6 | 5 | 4 |
| **7** | Legal Research, Sources, Web & eCourts | [MODULE_07_LEGAL_RESEARCH_SOURCES_WEB_ECOURTS.md](./MODULE_07_LEGAL_RESEARCH_SOURCES_WEB_ECOURTS.md) | 3 | 9 | 7 | 3 |
| **8** | ML Pipelines & Utility Scripts | [MODULE_08_ML_SCRIPTS.md](./MODULE_08_ML_SCRIPTS.md) | 0 | 2 | 6 | 6 |
| **9** | Frontend Web Application | [MODULE_09_FRONTEND.md](./MODULE_09_FRONTEND.md) | 2 | 8 | 7 | 6 |
| **10** | Test Suite & Verification Baseline | [MODULE_10_TESTS_VERIFICATION.md](./MODULE_10_TESTS_VERIFICATION.md) | 1 | 7 | 6 | 2 |

---

## 2. Top Cross-Cutting Critical Blockers (Fix Immediately)

1. **Secrets in VCS:** Git-tracked `.env.example` contains live API keys/tokens (`.env.example:6,11,21,31,34-35,39-42,49,67-68`) — revoke, rotate, scrub, and clean history.
2. **Unauthenticated Account Takeover & Admin Escalation:**
   - `RegisterRequest.role` (`backend/schemas/auth.py:37`, `backend/api/auth.py:152`) allows self-registering as `"ADMIN"`/`"SUPERADMIN"`.
   - `/resend-verification` & `/forgot-password` (`backend/api/auth.py:672-714`) return verification/reset tokens directly in HTTP JSON responses.
   - `firebase-login` (`backend/api/auth.py:324-388`) matches unverified emails and bypasses `firebase_uid` conflict checks.
3. **Confidential Storage & Cross-Tenant IDOR:**
   - `GET /api/v1/auth/avatars/{filename}` (`backend/api/auth.py:866-881`) serves files from flat `private_storage/` (`STORAGE_DIR`) with zero auth.
   - `GET /api/v1/knowledge-graph/cases/{case_id}` (`backend/knowledge_graph/router.py:33-47`) lacks `get_authorized_case`, and KG build endpoints (`knowledge_graph_build.py`, `knowledge_graph_web.py`) crash on missing `payload.case_id` or permit `VIEWER`/global graph writes.
4. **Hardcoded External LLM Proxy Exfiltration:** `Settings.claude_base_url` defaults to `"https://api.ai.kodekloud.com/v1"` (`backend/core/config.py:129`), routing fallback traffic from `LLMFactory.create()` externally.
5. **SSRF & Broken Runtime Routes:**
   - `backend/web_research/security.py:155` follows redirects *before* URL validation and lacks DNS-rebinding & IPv4-mapped IPv6 protections.
   - `backend/api/cases.py:35` misses `SearchResultSource` (`NameError` 500 on case search).
   - `backend/legal_sources/settings.py:33` calls `.all()` on an unawaited coroutine (`AttributeError` 500).
   - `backend/document_intelligence/llm_ner.py:388` & `llm_classifier.py:198` call `asyncio.run()` inside FastAPI's event loop, and `orchestrator.py:430-484` fails `Page` validation.
   - Frontend `ProfilePage.tsx:46-51` and `DocumentTextViewer.tsx:9-25` violate React Rules of Hooks, `LegalResearchWorkspacePage.tsx:121-130` has DOM XSS in `Highlight`, and `searchApi.search` / `researchApi.search` / `historyApi` / `documents.listAcrossCases` / `qaApi` fail due to camelCase/route mismatches.

---

## 3. Local Verification Snapshot

| Check | Result | Notes |
|---|---|---|
| `compileall -q backend` | **Passed** (`exit 0`) | All backend Python files compile cleanly. |
| `pytest --collect-only -q` | **449 tests collected** | `pytest.ini` (`testpaths = tests`) hides 52 backend test files under `backend/`. |
| `pytest -q` (offline unit subset) | **Partial / Timed out** | Printed `.................................F.FF` (33 pass, 3 fail) before hanging (`task-106`). |
| `npx tsc --noEmit` (frontend) | **Failed** (`exit 1`) | 2 errors: `VerifyOTPPage.tsx:1` (`TS6133`), `firebase.ts:255` (`TS2322`). |
| `npm run build` (`vite build`) | **Passed** | Built `dist/index.html` (`2,076.97 kB`) in 34.82s. |
| `node --test` (7 frontend `.test.mjs`) | **Passed** (`23/23`) | `firebaseAuth.test.mjs` excluded due to hardcoded local Windows path. |

