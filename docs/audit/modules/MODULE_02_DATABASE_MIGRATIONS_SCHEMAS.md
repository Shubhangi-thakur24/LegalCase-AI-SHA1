# Module 2 Audit Report: Database, Migrations & Schemas

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, SQLAlchemy/Alembic Integrity, Pydantic Schema Contracts, Concurrency & Indexing)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed (48 Files + Cross-Checked Callers)

- **Config (`2`):** `alembic.ini`, `backend/alembic.ini`
- **Database Core & ORM Models (`16`):** `backend/database/__init__.py`, `base.py`, `session.py`, `models/__init__.py`, `analysis.py`, `audit_log.py`, `case.py`, `case_access.py`, `conversation.py`, `courtroom_session.py`, `document.py`, `document_chunk.py`, `legal_source.py`, `phone_verification.py`, `refresh_session.py`, `user.py`
- **Alembic (`16`):** `backend/alembic/__init__.py`, `env.py`, `script.py.mako`, and all 13 migration versions in `backend/alembic/versions/`
- **Pydantic Schemas (`14`):** `backend/schemas/__init__.py`, `ai_case.py`, `auth.py`, `case.py`, `case_analysis.py`, `case_chat.py`, `courtroom.py`, `document.py`, `ecourts.py`, `important_facts.py`, `legal_research.py`, `legal_sources.py`, `search.py`, `web_research.py`

---

## 2. Trust Boundaries & Positive Controls

- **SQL Injection Check:** **Clean.** No unsafe raw SQL string interpolation exists across `backend/database/`, `backend/alembic/`, or `backend/schemas/`. All `sqlalchemy.text()` usages are static literals (`SELECT 1` or DDL `server_default`s).
- **Schema Design:** Most schemas use Pydantic v2 `BaseModel` with `from_attributes=True` where appropriate, and core `User`/`Case`/`Document`/`CaseAccess` tables enforce UUID PKs and foreign keys.

---

## 3. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M2-01** | Security / Schema | `backend/schemas/auth.py:37`, `backend/database/models/user.py:25`, `backend/api/auth.py:152,157` | **Client-controllable `role` in `RegisterRequest` enables Admin escalation & DB truncation crash.** `RegisterRequest.role` accepts arbitrary strings (`max_length=50`) while `User.role` is `String(20)`. Unauthenticated callers can register as `"ADMIN"`/`"SUPERADMIN"`, or pass 21–50 chars to trigger a `500 StringDataRightTruncationError`. | Remove `role` from `RegisterRequest`, add `ConfigDict(extra="forbid")`, and hardcode `role="USER"` on registration. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M2-02** | Migration Drift | `backend/database/models/user.py:20` vs `backend/alembic/versions/first_migration.py:20` | **`users.password_hash` nullability drift.** ORM declares `nullable=True`, whereas `first_migration.py` creates `nullable=False` and no migration alters it. Inserting a passwordless user raises PostgreSQL `NotNullViolation`. | Add an Alembic migration altering `users.password_hash` to `nullable=True`. |
| **M2-03** | Migration / Security | `backend/database/models/user.py:21` vs `backend/alembic/versions/4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c_add_firebase_uid.py:22-25` | **`users.firebase_uid` length mismatch (`255` vs `128`) & missing unique index in migration.** `op.add_column(..., sa.Column(..., unique=True, index=True))` ignores `unique=True`/`index=True` in Alembic; neither the unique constraint nor index exists in PostgreSQL, allowing duplicate `firebase_uid` bindings. | Add a migration altering `firebase_uid` to `String(255)` and creating `op.create_index("ix_users_firebase_uid", "users", ["firebase_uid"], unique=True)`. |
| **M2-04** | Migration / Security | `backend/database/models/user.py:22` vs `backend/alembic/versions/9f2b1a7c8d3e4f5a6b7c8d9e0f1a2b3c_add_phone_to_users.py:22-25` | **`users.phone` missing unique index in migration.** Same Alembic `op.add_column` bug leaves `users.phone` without a unique constraint or index in PostgreSQL, allowing duplicate phone accounts. | Add a migration calling `op.create_index("ix_users_phone", "users", ["phone"], unique=True)`. |
| **M2-05** | ORM / Async Bug | `backend/database/models/case.py:60-63`, `backend/database/models/user.py:30`, `backend/api/cases.py:552` | **`Case.documents` & `User.uploaded_documents` omit `passive_deletes=True`.** `Document.case_id` and `uploaded_by` are `nullable=False` with `ondelete="CASCADE"`, so `await db.delete(case)` triggers an async lazy-load (`MissingGreenlet` 500) or `UPDATE documents SET case_id = NULL` (`IntegrityError`). | Add `passive_deletes=True` to `Case.documents` and `User.uploaded_documents`. |
| **M2-06** | Schema / Architecture | `backend/schemas/important_facts.py:1-95`, `backend/api/important_facts.py:13,24,69` | **Duplicate FastAPI router file inside `backend/schemas/important_facts.py` & `dict[str, Any]` response alias.** Pulls FastAPI/SQLAlchemy/service layers into `schemas/` and defines `ImportantFactsResponse = dict[str, Any]`, causing `ResponseValidationError` (500) when the router returns the `services.important_facts.ImportantFactsResponse` `BaseModel`. | Replace `backend/schemas/important_facts.py` with clean Pydantic `BaseModel` definitions (`ConfigDict(extra="forbid")`) and remove router/DB code. |
| **M2-07** | Secrets / Config | `alembic.ini:3`, `backend/alembic.ini:3` | **Committed DB credentials & duplicate `alembic.ini`.** Both files hardcode `postgresql+asyncpg://legaluser:legalpass@localhost:5432/legaldb` and duplicate Alembic config. | Clear `sqlalchemy.url =` in `alembic.ini` (resolved via `env.py`) and remove the duplicate `backend/alembic.ini`. |
| **M2-08** | DB Transaction Bug | `backend/api/case_chat.py:106-169` | **Missing `await session.rollback()` in `_run_analysis` error handler.** After catching a DB error inside `async with SessionLocal()`, lines 159–169 query and commit without rolling back, failing with `InFailedSQLTransactionError` and leaving `Analysis` stuck in `PENDING`. | Add `await session.rollback()` inside `except Exception:` at `case_chat.py:143`. |
| **M2-09** | Schema Contract | `backend/schemas/legal_sources.py:53` vs `backend/api/legal_sources.py:144,155,182` | **`LegalSourceResponse.health` non-optional mismatch.** Router assigns `health=None` on missing adapter or health-check exception, raising `pydantic.ValidationError` (500). | Change `health: SourceHealth` to `health: Optional[SourceHealth] = None`. |
| **M2-10** | Migration / Cascade | `backend/alembic/versions/6a08c1e304d4_align_case_access_schema.py:21-25,31`, `backend/database/models/case_access.py:26` | **Non-nullable `case_access` migration without `server_default` & `RESTRICT` FK on `granted_by`.** Migration fails on non-empty `case_access` tables; `ondelete="RESTRICT"` on `CaseAccess.granted_by` prevents deleting any user who ever shared a case. | Supply `server_default`/backfill in migration and make `CaseAccess.granted_by` `nullable=True` with `ondelete="SET NULL"`. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M2-11** | Schema Validation | `backend/schemas/web_research.py:10-19` | **Unbounded `WebResearchRequest` fields.** `query` lacks `min_length`/`max_length` or non-blank check (allows MBs of input or empty prompts); `language`, `document_ids` (non-UUID strings), and `filters` (`Dict[str, Any]`) are unvalidated. | Bound `query` (`min_length=1, max_length=4000`), allowlist `language`, type `document_ids: list[UUID]`, and type `filters`. |
| **M2-12** | Schema / Contract | `backend/schemas/search.py:48-63, 92-105, 138-152`, `backend/api/cases.py:643,713` | **Duplicate `SearchResponse` + unvalidated `SearchRequest.filters` (`DataError` 500).** `SearchResponse` is defined twice; `case_id` and `document_ids` are plain `str`; unvalidated `filing_date_from`/`to` strings hit PostgreSQL `DATE` comparison and raise unhandled 500 `DataError`. | Remove shadowed `SearchResponse` (`lines 92-105`), use `UUID` types, and validate `filters` with typed `date` fields. |
| **M2-13** | Security / Schema | `backend/schemas/courtroom.py:27`, `case_analysis.py:93,112`, `legal_research.py:97`, `web_research.py:31` | **Unvalidated `url` fields allow `javascript:`/`data:`/`file:` URIs.** `CourtroomSourceReference.url` is persisted in `CourtroomSession.rounds` JSONB and returned in reports, creating a stored XSS vector. | Validate `http`/`https` schemes via `@field_validator("url")` or `AnyHttpUrl`. |
| **M2-14** | Schema Validation | `backend/schemas/ai_case.py:7`, `auth.py`, `case.py:7,23` | **Missing `ConfigDict(extra="forbid")` & dead `RegisterRequest.organisation`.** Unknown keys are silently ignored; `organisation` is accepted on register but never stored. | Add `ConfigDict(extra="forbid")` to request schemas and drop/persist `organisation`. |
| **M2-15** | Schema Validation | `backend/schemas/auth.py:7-9,34-35,79-82,94,99-103,119,137,139,144`, `case_analysis.py:38`, `case_chat.py:19`, `legal_research.py:26,40,53`, `ecourts.py:28-29` | **Missing length/format/cross-field constraints.** Unbounded tokens (`firebase_id_token`, `VerifyEmailRequest.token`, `ResetPasswordRequest.token`), >20-char `phone` hitting DB `String(20)` overflow, `VerifyEmailRequest` allowing both `code=None, token=None`, whitespace-only `full_name`, unconstrained `language` strings, and raw `date_from`/`date_to` strings. | Add explicit `max_length`, `Literal`/pattern checks on `language`, `UUID` types, and cross-field validators. |
| **M2-16** | Security / Schema | `backend/schemas/auth.py:123-127` | **`OTPSendDelivery.code` models plaintext OTP in HTTP response schemas.** Enables leakage if wired outside strictly gated dev-only preview paths. | Remove `code`/`link` from production response schemas. |
| **M2-17** | Schema / Contract | `backend/schemas/case.py:10-11,23-58` (`api/cases.py:119-131`), `schemas/auth.py:49` (`models/user.py:18`) | **`CaseCreate.language` and `intake_request_id` silently dropped; `UserResponse.id: str` vs `UUID`.** `create_case` drops both fields; `UserResponse.model_validate(user)` fails on `uuid.UUID` when `from_attributes=True` is used. | Persist `language` and `intake_request_id` in `create_case`; type `UserResponse.id: UUID`. |
| **M2-18** | Migration Drift | `backend/alembic/versions/first_migration.py`, `fa716de371ad`, `b7d3f2a91c45`, `d4c8f11a2b90`, `c3d4e5f6a7b8` vs models | **`server_default` drift across migrations & models.** Early migrations use Python `default=` instead of `server_default=`, and later models omit `server_default=` present in migrations (`legal_source_imports`, `legal_source_settings`). | Align `server_default` definitions between ORM models and migrations. |
| **M2-19** | Performance / Indexing | `audit_log.py:40-43`, `courtroom_session.py:30-41`, `refresh_session.py:24,27-28`, `phone_verification.py:19`, `case.py:53`, `document.py:55,68`, `document_chunk.py:24-27`, `analysis.py:23` | **Missing indexes on hot query/sort columns.** `audit_logs(resource_type, resource_id)` and `created_at`, `courtroom_sessions(case_id, user_id)`, `refresh_sessions(user_id, revoked_at)`, `document_chunks(document_id, page_number, chunk_index)`, and `status`/`updated_at` columns lack indexes. | Add composite and single-column indexes via an Alembic migration. |
| **M2-20** | DB Pool / Lifecycle | `backend/database/session.py:9-29`, `backend/alembic/env.py:81-85`, `backend/main.py:126-140` | **SSL mismatch, missing `get_db` rollback, and missing `engine.dispose()`.** `session.py` forces `ssl="require"` for non-localhost hosts (breaking non-TLS Docker hosts like `postgres`), while `alembic/env.py` configures no SSL; `get_db()` omits explicit `rollback()` on exceptions; `main.py` never calls `await engine.dispose()` on shutdown. | Make SSL mode configurable and shared across `session.py`/`env.py`; add `try/except rollback` in `get_db()`; dispose engine in `lifespan`. |
| **M2-21** | Concurrency / Pooling | `backend/api/courtroom.py:500-629, 645-697` | **Long-lived `FOR UPDATE` row locks held across 120s LLM HTTP calls.** Ties up DB connections from the pool and blocks concurrent session operations. | Release DB transaction before external LLM calls and re-acquire briefly with optimistic version/idempotency check. |

### Low

| ID | Category | Location | Finding | Smallest Effective Fix |
|---|---|---|---|---|
| **M2-22** | Migration Drift | `legal_source.py:138-143`, `case.py:33`, `19a4d2f67c10:23` | Duplicate unique constraint + unique index on `legal_source_settings.source_id`, and constraint-vs-index drift on `cases.intake_request_id`. | Drop redundant index/constraint and align model/migration definitions. |
| **M2-23** | Code Quality | `backend/alembic/env.py:13-22`, `backend/database/models/__init__.py:15-29` | `env.py` omits 5 models from explicit imports; `models/__init__.py:__all__` omits `RefreshSession`. | Import `backend.database.models` in `env.py` and export `RefreshSession` in `__all__`. |
| **M2-24** | Dead Code | `backend/schemas/document.py:8-20`, `case.py:61-69`, `auth.py:98-140` | Unused `DocumentResponse`, `CaseListResponse`, `PhoneNumberRequest`, `OTPRequest`, `OTPSendResponse`, `PhoneOTPVerifyRequest`, `FirebaseLinkRequest`. | Wire them into the corresponding routers or remove unused schemas. |

---

## 4. Needs Validation
- **Live PostgreSQL Schema State:** PostgreSQL (`127.0.0.1:5432`) was offline during this audit; `alembic check` / `alembic current` against the target DB is needed to confirm which migrations are currently applied.

