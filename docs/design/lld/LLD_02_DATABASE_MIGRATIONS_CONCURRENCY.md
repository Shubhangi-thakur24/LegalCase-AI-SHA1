# LLD-02: Database Schema, Migrations & Transaction Concurrency

**Maps to Audit Findings:** `M2-01..M2-24`, `M3-09`, `M3-10`, `M3-17`, `M3-18`, `M5-06`, `M5-15`

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ refresh_sessions : "has"
    users ||--o{ cases : "owns"
    users ||--o{ case_access : "granted"
    cases ||--o{ case_access : "shares"
    cases ||--o{ documents : "contains"
    cases ||--o{ analyses : "has"
    cases ||--o{ courtroom_sessions : "runs"
    cases ||--o{ legal_source_imports : "imports"
    documents ||--o{ document_chunks : "splits_into"
    users ||--o{ audit_logs : "performs"

    users {
        uuid id PK
        varchar255 email UK
        varchar255 password_hash "NULLABLE (Firebase/OAuth)"
        varchar255 firebase_uid UK
        varchar20 phone UK
        varchar20 role "DEFAULT 'USER'"
        boolean is_active
        boolean is_verified
    }
    cases {
        uuid id PK
        uuid owner_id FK
        uuid intake_request_id UK
        varchar255 title
        varchar10 language
        varchar30 status
    }
    documents {
        uuid id PK
        uuid case_id FK
        uuid uploaded_by FK
        varchar500 storage_path
        varchar30 status
        tsvector search_tsv "NEW: FTS fallback"
    }
    document_chunks {
        uuid id PK
        uuid document_id FK
        int page_number
        int chunk_index
        text text
        tsvector search_tsv "NEW: Persistent lexical search"
    }
```

---

## 2. Schema & Alembic Reconciliation Migration Spec

Create a single reconciliation migration fixing all drifted models vs migrations:

1. **`users` Table Drift:**
   - `op.alter_column("users", "password_hash", existing_type=sa.String(255), nullable=True)`
   - `op.alter_column("users", "firebase_uid", existing_type=sa.String(128), type_=sa.String(255), nullable=True)`
   - Explicitly create missing unique indexes: `op.create_index("ix_users_firebase_uid", "users", ["firebase_uid"], unique=True)` and `op.create_index("ix_users_phone", "users", ["phone"], unique=True)` (after deduplicating any pre-existing null/non-null collisions if any).
2. **`case_access` Cascade Safety:**
   - Alter `case_access.granted_by` to `nullable=True` with `ondelete="SET NULL"` (replacing `RESTRICT`) so user account deletion is never blocked.
3. **ORM Cascade Fixes (`passive_deletes=True`):**
   - `Case.documents`: `relationship("Document", back_populates="case", passive_deletes=True)`
   - `User.uploaded_documents`: `relationship("Document", back_populates="uploader", passive_deletes=True)`
4. **Drop Duplicate Unique Constraint/Index:**
   - Reconcile `legal_source_settings.source_id` (keep one unique constraint/index) and `cases.intake_request_id`.
   - Consolidate single canonical `alembic.ini` at repo root with empty `sqlalchemy.url =` (populated by `backend/alembic/env.py`).

---

## 3. Production Indexing Plan

| Table | Index Columns | Purpose |
|---|---|---|
| `document_chunks` | `(document_id, page_number, chunk_index)` | Ordered chunk loading (`documents.py:292`) without filesort |
| `document_chunks` | `GIN(search_tsv)` (generated `to_tsvector('simple', text)`) | Persistent multi-worker lexical search replacing in-memory `KeywordSearch` |
| `cases` | `(owner_id, updated_at DESC)`, `(status)` | Paginated `GET /cases` sorting |
| `documents` | `(case_id, status, created_at DESC)` | Case document listing & processed-doc checks |
| `analyses` | `(case_id, analysis_type, created_at DESC)` | Latest `READY` / active `PENDING` analysis lookup |
| `courtroom_sessions` | `(case_id, user_id, updated_at DESC)` | Every courtroom session lookup filters on both |
| `audit_logs` | `(resource_type, resource_id, created_at DESC)` | Courtroom QA audit trail queries |
| `refresh_sessions` | `(user_id, revoked_at)`, `(expires_at)` | Active-session checks and expired token cleanup job |
| `phone_verifications` | `(expires_at)` | Periodic expired verification purge |

---

## 4. Session Lifecycle & Non-Blocking Concurrency Protocol

### 4.1 Database Pool & SSL Configuration (`backend/database/session.py` + `alembic/env.py`)
- Add `database_ssl_mode: Literal["disable", "prefer", "require"] = "prefer"` to `Settings` instead of guessing SSL from `hostname not in ("localhost", "127.0.0.1")`.
- Share `_build_connect_args(settings)` between `session.py` and `alembic/env.py`.
- Configure explicit pool bounds: `pool_size=10`, `max_overflow=20`, `pool_timeout=10`, `pool_pre_ping=True`.
- Add explicit `except Exception: await session.rollback(); raise` in `get_db()`, and call `await engine.dispose()` during `main.py` lifespan shutdown.

### 4.2 Eliminating Long `SELECT ... FOR UPDATE` Locks Across External LLM Calls

**Problem:** `courtroom.py` currently holds a PostgreSQL row lock (`FOR UPDATE`) and DB pool connection for up to 3 × 120s while awaiting external LLM APIs.  
**Production Pattern (Optimistic State / Lease Guard):**

1. **Short Read + Lease Transaction (~5 ms):**
   - `SELECT ... FOR UPDATE` session row.
   - Verify `status in ("setup", "in_progress")` and `turn_in_progress_until is None or turn_in_progress_until < now()`.
   - Record `expected_turn_count = len(session.rounds)` and set `turn_in_progress_until = now() + 180s` (or acquire Redis lock `lock:courtroom:{session_id}` TTL 180s).
   - `COMMIT` and **release DB connection**.
2. **External Execution Phase (No DB Connection Held):**
   - Execute STT / `VakilAgent` / `SakshiAgent` / `NyayaAgent` / `TulaAgent` asynchronously.
3. **Short Write Transaction (~5 ms):**
   - Open fresh DB session, `SELECT ... FOR UPDATE` session row, verify `len(session.rounds) == expected_turn_count`, append the new round, clear `turn_in_progress_until = None`, and `COMMIT`.

### 4.3 `Analysis` Deduplication & Safe Error Rollback (`backend/api/case_chat.py`)
- Before inserting a `PENDING` `Analysis` row, check for an active `PENDING` row on `(case_id, analysis_type)` updated within the last 10 minutes (return `202` with existing `analysis_id` or `409 Conflict`).
- Inside worker `_run_analysis`: wrap every DB write in `try/except`, always `await session.rollback()` before writing `status="FAILED"` with a **sanitized** `failure_reason`, and move execution from FastAPI `BackgroundTasks` to the durable Redis worker queue.

---

## 5. Schema Cleanup & Strict Validation Contracts

- **Remove duplicate router from `backend/schemas/important_facts.py`** and define strict `ImportantFactItem` & `ImportantFactsResponse` `BaseModel`s (`extra="forbid"`).
- **Remove shadowed `SearchResponse`** in `backend/schemas/search.py`; type `case_id: Optional[UUID]`, `document_ids: list[UUID]`, and `filters: SearchFilters` (with `datetime.date` for `filing_date_from`/`filing_date_to`).
- **Enforce `AnyHttpUrl` / `http(s)` validator** on all persisted or returned `url` fields (`CourtroomSourceReference`, `SimilarCaseResponse`, `CaseAnalysis`, `LegalResearch`, `WebResearch`).
- **Fix `UserResponse.id: UUID`** and persist `CaseCreate.language` and `intake_request_id` (scoped to `owner_id == user.id` for idempotency; `409` on cross-user collision).
- **Escape `ILIKE` wildcards (`\`, `%`, `_`)** via a shared `escape_like(term)` helper wherever pattern filters are used.

