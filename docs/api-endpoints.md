# LegalCase AI API Endpoint Inventory

**Generated**: 2026-11-22
**Source**: All files under `backend/api/*.py`

---

## 1. Authentication & Auth Guards

### Core Dependencies
| Dependency | Location | Purpose |
|------------|----------|---------|
| `get_current_user` | `backend/core/dependencies.py` | Validates JWT, returns `User` object |
| `get_authorized_case` | `backend/core/case_permission.py` | Checks case access (VIEWER/EDITOR roles) |
| `bearer` (HTTPBearer) | `fastapi.security` | Extracts Bearer token for manual auth |

### User Roles
- `USER` - Standard user
- `ADMIN` - Can manage legal sources
- `SUPERADMIN` - Full access

### Case Access Roles
- `VIEWER` - Read-only access
- `EDITOR` - Read/write access

---

## 2. Endpoint Inventory by Module

### 2.1 Authentication (`/api/v1/auth`) - `backend/api/auth.py`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/register` | None | User registration |
| POST | `/login` | None | Email/password login |
| POST | `/firebase-login` | None | Firebase token login |
| POST | `/refresh` | Bearer | Refresh access token |
| POST | `/change-password` | Bearer | Change password |
| POST | `/verify-email` | Bearer | Email verification |
| POST | `/resend-verification` | Bearer | Resend verification |
| POST | `/forgot-password` | None | Password reset request |
| POST | `/reset-password` | None | Password reset |
| GET | `/me` | Bearer | Get current user profile |
| PATCH | `/me` | Bearer | Update profile |
| POST | `/avatar` | Bearer | Upload avatar |
| GET | `/avatars/{filename}` | None | Serve avatar |
| POST | `/firebase-phone-verify` | None | Phone verification |

### 2.2 Health Checks (`/health`) - `backend/api/health.py`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/` | None | Basic health |
| GET | `/ready` | None | Readiness probe |
| GET | `/db` | None | Database connectivity |
| GET | `/llm` | None | LLM service |
| GET | `/redis` | None | Redis connectivity |
| GET | `/qdrant` | None | Qdrant connectivity |
| GET | `/neo4j` | None | Neo4j connectivity |

### 2.3 Cases (`/api/v1/cases`) - `backend/api/cases.py`
All endpoints require `get_current_user` + `get_authorized_case` (VIEWER/EDITOR)

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| POST | `/` | — | Create case |
| POST | `/{case_id}/parties` | EDITOR | Add party |
| POST | `/{case_id}/parties/batch` | EDITOR | Batch add parties |
| POST | `/{case_id}/events` | EDITOR | Add case event |
| GET | `/{case_id}` | VIEWER | Get case details |
| GET | `/{case_id}/events` | VIEWER | List events |
| POST | `/{case_id}/documents` | EDITOR | Upload document |
| POST | `/{case_id}/documents/batch` | EDITOR | Batch upload |
| POST | `/{case_id}/classify` | EDITOR | Classify case |
| PATCH | `/{case_id}` | EDITOR | Update case |
| DELETE | `/{case_id}` | EDITOR | Delete case |
| POST | `/{case_id}/search` | VIEWER | Search within case |

### 2.4 Documents (`/api/v1/cases/{case_id}/documents` + root) - `backend/api/documents.py`
All endpoints require `get_current_user` + `get_authorized_case` (VIEWER/EDITOR)

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/{case_id}/documents` | VIEWER | List case documents |
| GET | `/{case_id}/documents/{document_id}` | VIEWER | Get document with text/chunks |
| GET | `/{case_id}/documents/{document_id}/canonical` | VIEWER | Full canonical structure |
| POST | `/{case_id}/documents` | EDITOR | Upload document |
| POST | `/{case_id}/documents/batch` | EDITOR | Batch upload |
| POST | `/{case_id}/documents/{document_id}/process` | EDITOR | Extract text, classify, extract entities, index |
| POST | `/{case_id}/documents/{document_id}/retry` | EDITOR | Retry failed processing |
| POST | `/{case_id}/documents/{document_id}/classify` | EDITOR | Document classification |
| POST | `/{case_id}/documents/{document_id}/precedents` | VIEWER | Precedent retrieval |
| POST | `/{case_id}/documents/{document_id}/download-url` | VIEWER | Signed download URL |
| GET | `/{case_id}/documents/{document_id}/download` | VIEWER | Secure file download |
| GET | `/{case_id}/documents/{document_id}/view` | VIEWER | Inline PDF/HTML view |
| DELETE | `/{case_id}/documents/{document_id}` | EDITOR | Delete document |

**Root Documents** (`/api/v1/documents`):
| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/` | VIEWER | List all accessible docs across cases |
| GET | `/retention-policy` | VIEWER | Document retention policy |

### 2.5 Legal Content Explorer (`/api/v1/legal-sources`) - `backend/api/legal_sources.py`
All endpoints require `get_current_user`

| Method | Path | Rate Limit | Description |
|--------|------|------------|-------------|
| GET | `/` | 30/min | List all registered sources |
| POST | `/search` | 20/min | Search across enabled sources |
| GET | `/{source_id}/document` | 30/min | Get document metadata |
| GET | `/{source_id}/content` | 30/min | Get document content |
| POST | `/import` | 10/min | Import document into case (EDITOR) |
| GET | `/imports?case_id=` | 30/min | List case imports (VIEWER) |
| PUT | `/{source_id}/settings?enabled=` | 10/min | Enable/disable source (ADMIN) |

**Auth Notes**: 
- `/import` requires EDITOR role on case via `get_authorized_case`
- `/imports` requires VIEWER role on case
- `/settings` requires ADMIN/SUPERADMIN role

### 2.6 eCourtsIndia Partner API (`/api/v1/ecourts`) - `backend/api/ecourts.py`
All endpoints require `get_current_user`

| Method | Path | Rate Limit | Description |
|--------|------|------------|-------------|
| POST | `/cases/search` | 10/min | Search court records |
| GET | `/status` | 30/min | Provider status |
| GET | `/partner/enums` | 30/min | Enumeration catalogs |
| GET | `/partner/court-structure/states` | 60/min | States/UTs |
| GET | `/partner/court-structure/states/{state}/districts` | 60/min | Districts |
| GET | `/partner/court-structure/states/{state}/districts/{district}/complexes` | 60/min | Court complexes |
| GET | `/partner/court-structure/states/{state}/districts/{district}/complexes/{complex_code}/courts` | 60/min | Courts |
| GET | `/partner/causelist/available-dates` | 60/min | Cause list dates |
| POST | `/partner/causelist/cnr/batch` | 30/min | Batch CNR check |
| GET | `/partner/causelist/search` | 30/min | Cause list search |
| GET | `/partner/electoral/search` | 30/min | Electoral roll search |
| GET | `/partner/electoral/epic/{epic}` | 30/min | Voter by EPIC |
| GET | `/partner/electoral/capabilities` | 60/min | Electoral filters |
| POST | `/partner/legal-check` | 10/min | Start litigation screening |
| GET | `/partner/legal-check/models` | 60/min | Available models |
| GET | `/partner/legal-check/{code}` | 60/min | Job status |
| GET | `/partner/legal-check/{code}/report` | 60/min | Risk report |
| GET | `/partner/legal-check/{code}/log` | 60/min | Audit log |
| POST | `/partner/case/bulk-refresh` | 10/min | Bulk case refresh |
| POST | `/partner/case/bulk-refresh-status` | 60/min | Bulk refresh status |
| POST | `/partner/case/{cnr}/refresh` | 10/min | Single case refresh |
| GET | `/partner/case/{cnr}/order-ai/{filename}` | 30/min | AI order analysis |

### 2.7 Legal Research Assistance (`/api/v1/library`) - `backend/api/library_research.py`
All endpoints require `get_current_user`

| Method | Path | Description |
|--------|------|-------------|
| POST | `/cross-reference` | Statute↔case bidirectional mapping |
| POST | `/ai-explain` | Grounded legal explanation with citations |

### 2.8 Courtroom (`/api/v1/cases/{case_id}/courtroom`) - `backend/api/courtroom.py`
All endpoints require `get_current_user` + case access

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sessions/{session_id}/voice/transcribe` | Voice transcription |
| POST | `/sessions/{session_id}/voice/synthesize` | Voice synthesis |
| GET | `/sessions/{session_id}/transcript` | Get transcript |
| POST | `/sessions/{session_id}/argument` | Submit argument |
| GET | `/sessions/{session_id}/scorecard` | Get scorecard |
| GET | `/sessions/{session_id}/evidence` | List evidence |
| POST | `/sessions/{session_id}/evidence` | Submit evidence |
| POST | `/sessions/{session_id}/objection` | Raise objection |
| GET | `/sessions/{session_id}/ruling` | Get ruling |

### 2.9 Case Chat (`/api/v1/cases/{case_id}/chat`) - `backend/api/case_chat.py`
All endpoints require `get_current_user` + case access

| Method | Path | Description |
|--------|------|-------------|
| GET | `/sessions` | List chat sessions |
| POST | `/sessions` | Create session |
| GET | `/sessions/{session_id}` | Get session |
| POST | `/sessions/{session_id}/messages` | Send message |
| GET | `/sessions/{session_id}/messages` | Get messages |
| POST | `/sessions/{session_id}/summarize` | Summarize session |

### 2.10 Personal Library (`/api/v1/library`) - `backend/api/personal_library.py`
All endpoints require `get_current_user` (user-scoped)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/bookmarks` | List bookmarks |
| POST | `/bookmarks` | Create/update bookmark |
| DELETE | `/bookmarks/{doc_id}` | Remove bookmark |
| GET | `/highlights?doc_id=` | List highlights |
| POST | `/highlights` | Create highlight |
| PUT | `/highlights/{highlight_id}` | Update highlight |
| DELETE | `/highlights/{highlight_id}` | Delete highlight |
| GET | `/notes?doc_id=` | List notes |
| POST | `/notes` | Create note |
| PUT | `/notes/{note_id}` | Update note |
| DELETE | `/notes/{note_id}` | Delete note |
| GET | `/collections` | List collections |
| POST | `/collections` | Create collection |
| PUT | `/collections/{collection_id}` | Update collection |
| DELETE | `/collections/{collection_id}` | Delete collection |
| GET | `/progress/{doc_id}` | Get reading progress |
| POST | `/progress` | Save reading progress |
| GET | `/history?limit=20` | Reading history |
| POST | `/history` | Record history |

### 2.11 Classification (`/api/v1/classification`) - `backend/api/classification.py`
Requires `get_current_user` + case access

| Method | Path | Description |
|--------|------|-------------|
| POST | `/{case_id}/classify` | Document classification |

### 2.12 Precedents (`/api/v1/precedents`) - `backend/api/precedents.py`
Requires `get_current_user` + case access

| Method | Path | Description |
|--------|------|-------------|
| POST | `/{case_id}/precedents` | Precedent retrieval |

### 2.13 Knowledge Graph (`/api/v1/knowledge-graph`) - `backend/api/knowledge_graph_build.py`
Requires `get_current_user`

| Method | Path | Description |
|--------|------|-------------|
| POST | `/build/ecourts` | Build eCourts knowledge graph |

### 2.14 Web Research (`/api/v1/web-research`) - `backend/api/web_research.py`
Requires `get_current_user`

| Method | Path | Description |
|--------|------|-------------|
| POST | `/search` | Web search with synthesis |

### 2.15 QA (`/api/v1/qa` + legacy `/api/qa`) - `backend/api/qa.py`
Requires `get_current_user`

| Method | Path | Description |
|--------|------|-------------|
| GET | `/status` | QA run status |
| POST | `/run` | Run QA |
| POST | `/run/{check_id}` | Run specific check |
| GET | `/history` | QA history |

---

## 3. Auth Guard Patterns

### Pattern 1: User-Scoped (Personal Library)
```python
user: User = Depends(get_current_user)
# Query filters by user_id = user.id
```

### Pattern 2: Case-Scoped with Role (Cases, Documents)
```python
user: User = Depends(get_current_user)
case = await get_authorized_case(
    case_id=case_id,
    user=user,
    db=db,
    allowed_roles={"VIEWER", "EDITOR"}  # or {"EDITOR"}
)
```

### Pattern 3: Admin-Only (Legal Source Settings)
```python
user: User = Depends(get_current_user)
if user.role not in {"ADMIN", "SUPERADMIN"}:
    raise HTTPException(403, "Admin required")
```

### Pattern 4: Public (Health, Auth Login)
```python
# No auth dependency
```

---

## 4. Rate Limiting (via `@limiter.limit()`)

| Module | Limits |
|--------|--------|
| Auth | Varies by endpoint |
| Legal Sources | 30/min (list), 20/min (search), 30/min (doc), 10/min (import) |
| eCourts | 10-60/min depending on endpoint |
| Personal Library | No explicit limit (uses global) |
| Documents | No explicit limit (uses global) |
| Cases | No explicit limit |

---

## 5. Missing Endpoints (Phase 1C.1 / 1D.1)

| Endpoint | Purpose | Priority |
|----------|---------|----------|
| `GET /api/v1/library/stats` | Per-section counts for dashboard | HIGH |
| `GET /api/v1/library/search` | Unified full-text search | HIGH |
| `GET /api/v1/library/sync` | Full state sync with ETag | HIGH |
| `POST /highlights/{id}/verify` | Anchor mismatch detection | MEDIUM |
| `GET /api/v1/library/documents` | Paginated document list with filters | MEDIUM |

---
