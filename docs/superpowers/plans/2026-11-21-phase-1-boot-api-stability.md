# Phase 1: Boot & API Stability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Resolve critical boot configuration failures, missing dependency declarations, broken QA Dashboard routes, and the missing `/api/v1/history` endpoint in LegalCase AI.

**Architecture:**
Synchronize root environment variables to prevent startup validation crashes; formalize all 33 imported third-party packages in `pyproject.toml` and `requirements.txt`; fix the `/api/v1/qa` route prefix mismatch; and implement a clean, paginated `/api/v1/history` router backed by the PostgreSQL `AuditLog` ORM model.

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy 2.0 (asyncpg), Python 3.11, Pytest.

**Spec:** [audit_report.md](file:///C:/Users/HP/.gemini/antigravity/brain/f6ac4f7c-fa97-4094-b349-0a056a95ea00/audit_report.md)

## Global Constraints

- Never break backward compatibility for existing endpoints (`/api/v1/cases`, `/api/v1/auth`, `/health`).
- Apply the Ponytail Engineering rule: minimal necessary lines of code, standard library/existing ORM primitives, zero bloat.
- Input validation at trust boundaries (UUID parsing, pagination bounds).
- Red-green test verification before marking any task complete.

## Review Focus

1. `DATABASE_URL` and `JWT_SECRET_KEY` presence and validation during FastAPI app instantiation.
2. `pyproject.toml` dependency specification matching all 33 AST-imported packages.
3. QA Dashboard router mounting under `/api/v1/qa` so all 4 endpoints match frontend `qaApi`.
4. `/api/v1/history` endpoint pagination, authentication, user scoping, and field compatibility with frontend `HistoryEntry`.
5. Non-regression of existing auth, case, and agent test suites.

---

### Task 1: Environment Boot Configuration (`.env.example`)

**Files:**
- Modify: `.env.example`
- Test: `tests/test_env_config_boot.py`

- [ ] **Step 1: Write failing test**
  Create `tests/test_env_config_boot.py` to verify that when `.env.example` keys are parsed into `Settings()`, no mandatory field (`DATABASE_URL`, `JWT_SECRET_KEY`) is missing, and Pydantic validation passes without error.
- [ ] **Step 2: Run test to observe failure**
  Run `python tests/test_env_config_boot.py` and confirm failure due to missing `DATABASE_URL` / `JWT_SECRET_KEY`.
- [ ] **Step 3: Update `.env.example`**
  Add `DATABASE_URL=postgresql+asyncpg://legaluser:legalpass@127.0.0.1:5432/legaldb` and `JWT_SECRET_KEY=change-this-to-a-secure-random-secret-in-production-min-32-chars` and missing provider keys to root `.env.example`.
- [ ] **Step 4: Re-run test to verify pass**
  Run `python tests/test_env_config_boot.py` and confirm pass.

---

### Task 2: Dependency Specification (`pyproject.toml` & `requirements.txt`)

**Files:**
- Modify: `pyproject.toml`
- Create: `requirements.txt`
- Test: `tests/test_dependencies_declared.py`

- [ ] **Step 1: Write failing test**
  Create `tests/test_dependencies_declared.py` verifying that all 33 third-party packages imported across `backend/` are declared in `pyproject.toml` and `requirements.txt`.
- [ ] **Step 2: Run test to observe failure**
  Run `python tests/test_dependencies_declared.py` and confirm failure because `pyproject.toml` currently has no `dependencies` table.
- [ ] **Step 3: Add dependencies to `pyproject.toml` and generate `requirements.txt`**
  Add the complete, cleanly pinned/bounded dependencies list to `pyproject.toml` under `project.dependencies` and write `requirements.txt`.
- [ ] **Step 4: Re-run test to verify pass**
  Run `python tests/test_dependencies_declared.py` and confirm pass.

---

### Task 3: QA Dashboard Route Prefix Fix (`/api/v1/qa`)

**Files:**
- Modify: `backend/api/qa.py`
- Modify: `backend/main.py`
- Test: `tests/test_qa_route_prefix.py`

- [ ] **Step 1: Write failing test**
  Create `tests/test_qa_route_prefix.py` asserting that routes `/api/v1/qa/status`, `/api/v1/qa/run`, `/api/v1/qa/run/{check_id}`, and `/api/v1/qa/history` exist and resolve on the FastAPI app.
- [ ] **Step 2: Run test to observe failure**
  Run `python tests/test_qa_route_prefix.py` and observe 404 / route mismatch.
- [ ] **Step 3: Update `backend/api/qa.py` and `backend/main.py`**
  Adjust `backend/api/qa.py` prefix to `/api/v1/qa` and ensure backward-compatible mounting in `main.py` so both `/api/v1/qa` and legacy `/api/qa` resolve without breaking existing monitors.
- [ ] **Step 4: Re-run test to verify pass**
  Run `python tests/test_qa_route_prefix.py` and confirm all 4 endpoints match.

---

### Task 4: Missing `/api/v1/history` Endpoint Implementation

**Files:**
- Create: `backend/api/history.py`
- Modify: `backend/main.py`
- Test: `tests/test_history_api.py`

- [ ] **Step 1: Write failing test**
  Create `tests/test_history_api.py` testing `GET /api/v1/history` with authentication, pagination (`page`, `page_size`), optional `case_id` filtering, and checking response structure matches frontend `HistoryEntry` / `Paginated<HistoryEntry>`.
- [ ] **Step 2: Run test to observe failure**
  Run `python tests/test_history_api.py` and confirm 404 route missing.
- [ ] **Step 3: Implement `backend/api/history.py` and mount in `backend/main.py`**
  Implement minimal, robust router querying `AuditLog` in PostgreSQL using SQLAlchemy 2.0 async select, order by `created_at DESC`, paginated, and mounted in `backend/main.py`.
- [ ] **Step 4: Re-run test to verify pass**
  Run `python tests/test_history_api.py` and confirm pass.

---

### Task 5: Integration Verification & Regression Gate

**Files:**
- Test: `tests/run_phase1_verification.py`

- [ ] **Step 1: Run comprehensive verification script**
  Execute `tests/run_phase1_verification.py` running all Phase 1 test suites end-to-end to verify 0 regressions across config, dependencies, QA routes, and history API.
