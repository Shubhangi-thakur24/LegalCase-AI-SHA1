# LegalCase AI — Production High-Level Design (HLD)

**Version:** 1.0  
**Date:** 2026-11-11  
**Target Baseline:** Commit `d72d0af` + Audit Remediation ([docs/audit/modules/README.md](../audit/modules/README.md))  

---

## 1. Architectural Strategy & Production Drivers

`LegalCase AI` is a multi-tenant legal workspace combining case management, bilingual document intelligence (OCR/Docling/NER/Classification), hybrid RAG + Neo4j Knowledge Graph retrieval, live court/web research, and multi-agent courtroom simulations.

Current single-process assumptions (in-memory verification/reset tokens, in-memory BM25 index, synchronous PyTorch/Tesseract inference inside FastAPI async routes, `asyncio.run()` inside running event loops, flat shared local file storage, and cross-origin cookie/CSRF mismatches) block horizontal scaling and create critical security vulnerabilities.

This HLD establishes:
1. **Strict Process & Workload Isolation:** Stateless HTTP API tier decoupled from CPU/GPU-heavy Document Intelligence, ML Inference, and multi-agent background workers.
2. **Defense-in-Depth Trust Boundaries:** Mandatory edge authentication, fail-closed tenant/case authorization (`owner_id` / `CaseAccess`), separate object-storage prefixes, and an SSRF-safe outbound egress layer.
3. **Zero Single-Worker State:** All ephemeral auth, rate-limit, job, and lexical-search state moved out of Python globals into Redis and PostgreSQL.
4. **Single-Source Contracts:** Backend OpenAPI schemas as the authoritative source for Frontend TypeScript types and client serialization.

---

## 2. Production System Context & Container Architecture (C4)

```mermaid
flowchart TB
    Client["Web Browser (React 19 + Vite SPA)"]
    Edge["Edge Reverse Proxy (TLS / WAF / Rate-Limit / Same-Origin /api Routing)"]
    API["Stateless FastAPI API Tier (Uvicorn Workers)"]
    Worker["Async Job Worker Tier (ARQ / Celery Workers)"]
    ML["Isolated ML Inference Service (bge-m3 / Legal-NER / Classifier / Precedents)"]
    Egress["SSRF-Safe Outbound Egress & LLM Gateway"]

    PG[("PostgreSQL 16 (System of Record + tsvector FTS)")]
    Redis[("Redis 7 (Sessions / OTP / JTI / Rate-Limit / Job Queue)")]
    Qdrant[("Qdrant (Case-Scoped Dense/Sparse Vectors)")]
    Neo4j[("Neo4j (Case-Scoped & Reference Knowledge Graph)")]
    Obj[("Object Storage / Isolated Volumes: /documents vs /avatars")]

    ExtAuth["Firebase Auth / Google OAuth"]
    ExtLLM["Approved LLM Providers (Anthropic / HF / Local GGUF)"]
    ExtLegal["eCourts / IndiaCode / SCI / Web Search"]

    Client -->|"HTTPS (Same-Origin / + /api/v1/*)"| Edge
    Edge -->|"Static SPA Bundle"| Client
    Edge -->|"HTTP/1.1 + X-Request-ID"| API

    API -->|"Async SQLAlchemy Pool"| PG
    API -->|"Auth / CSRF / Cache / Enqueue"| Redis
    API -->|"Mandatory case_id Filter"| Qdrant
    API -->|"Read-Only Case Subgraph"| Neo4j
    API -->|"Auth-Gated Stream / Presigned"| Obj
    API -->|"Internal gRPC/HTTP + Auth"| ML
    API -->|"Verify ID Token"| ExtAuth

    Worker -->|"Dequeue Jobs"| Redis
    Worker -->|"State Transitions + Chunks"| PG
    Worker -->|"Upsert/Delete Chunks"| Qdrant
    Worker -->|"Scoped MERGE"| Neo4j
    Worker -->|"Read/Write Docs & ROIs"| Obj
    Worker -->|"Inference RPC"| ML
    Worker -->|"Validated Egress"| Egress

    Egress -->|"TLS + No Unauthorized Proxy"| ExtLLM
    Egress -->|"IP-Pinned + Allowlisted Hosts"| ExtLegal
```

---

## 3. Trust Zones & Security Boundaries

| Zone | Components | Trust Level | Enforced Controls |
|---|---|---|---|
| **Z0: Public Edge** | Reverse Proxy, SPA static assets, `/api/v1/auth/*`, `/health` | Untrusted | TLS 1.2+, HSTS, CSP, `COOP: same-origin-allow-popups`, `X-Content-Type-Options: nosniff`, per-IP SlowAPI+Redis rate limits, strict CORS (no `*` with credentials), OpenAPI `/docs` disabled in `production`. |
| **Z1: Authenticated API** | FastAPI routers (`cases`, `documents`, `courtroom`, `research`, `knowledge-graph`) | Authenticated User | Verified JWT (`sub`, `exp`, `iat`, `iss`, `aud`, `type == "access"`) + active DB user check; CSRF double-submit (`Path=/`, `Origin` + `X-CSRF-Token`) on cookie-authenticated endpoints; role normalization (`USER`/`ADMIN`). |
| **Z2: Tenant / Case Data** | `PostgreSQL`, `Qdrant`, `Neo4j`, `Object Storage` | Case-Scoped | Every case-scoped API and retriever must pass `get_authorized_case(case_id, user, db, allowed_roles)`; `QdrantService` and `Neo4jRepository` fail closed when `case_id` is absent; avatars isolated under `avatars/` prefix separate from `documents/`. |
| **Z3: AI / Untrusted Content Processing** | `DocumentIntelligence`, `LLMNER`, `CaseChat`, `Courtroom` Agents | Untrusted Document/Web Data | OOXML/PDF structural bomb limits before parsing; randomized/escaped prompt delimiters (`<evidence>` / JSON envelopes); allowlisted `language` enum; strict schema validation on all LLM outputs; `CitationVerifier` grounding. |
| **Z4: Outbound Egress & ML** | `web_research`, `ecourts`, `legal_sources`, `ml/remote_predictor`, `LLMFactory` | Restricted Egress | `follow_redirects=False` with per-hop validation; non-global/IPv4-mapped IPv6 blocking + DNS pinning; domain allowlists; **no hardcoded third-party LLM proxies** (`api.ai.kodekloud.com` removed); `trust_remote_code=False` & `use_safetensors=True`. |

---

## 4. Synchronous vs. Asynchronous Execution Model

| Workload | Execution Mode | Target SLA | Rationale |
|---|---|---|---|
| Auth, Case CRUD, Case List (paginated), Subgraph Read | **Sync HTTP (Async FastAPI)** | `< 150 ms` p95 | Pure Indexed DB / Redis operations. |
| Case Chat, Hybrid Search, Quick Courtroom Turn | **Sync HTTP + Async I/O + ML RPC** | `1–5 s` | Calls `EmbeddingService` via isolated ML service (or `asyncio.to_thread`), Qdrant, and async LLM client without holding DB `FOR UPDATE` locks. |
| Document Processing (Docling/OCR/NER/ROI/ColPali) | **Async Job Queue (`202 Accepted`)** | `10–120 s` | Eliminates `asyncio.run()` event-loop crashes and worker OOMs; tracks state in PostgreSQL `documents.status`. |
| Multi-Agent Case Analysis (`Sutradhar`), KG Web/eCourts Build | **Async Job Queue (`202 Accepted`)** | `15–180 s` | Replaces FastAPI `BackgroundTasks` (which die on worker restart and lack deduplication); enforces single active `PENDING` job per case. |
| CI/Admin QA Verification (`/qa`) | **External CI Pipeline (GitHub Actions)** | N/A | Production API should not run `npm run build` / `pytest` on live web servers; `/api/qa` restricted to non-prod/admin with strict env isolation. |

---

## 5. Multi-Store Data Ownership & Consistency

1. **PostgreSQL (Authoritative Source of Truth):**
   - Owns users, refresh sessions, case ownership & `CaseAccess`, document metadata/chunks, analysis jobs, courtroom sessions, audit logs, and legal-source import ledgers.
   - Replaces in-memory `KeywordSearch` via indexed `DocumentChunk` FTS (`tsvector` + GIN index) so lexical search survives restarts and scales across replicas.
2. **Redis (Ephemeral Security & Coordination State):**
   - Owns email verification codes, consumed password-reset & verification `jti` blacklists (atomic `SET NX EX`), `SlowAPI` distributed rate-limit counters, and background job queues.
3. **Qdrant (Derived Vector Index):**
   - Derived asynchronously from `DocumentChunk` rows. Every point carries `case_id` and `document_id`; `case_id` deletion removes Qdrant points via transactional outbox/cleanup worker.
4. **Neo4j (Derived Graph Index):**
   - `Case` / `Document` / `Chunk` / case-extracted `LegalEntity` nodes carry `case_id` property isolation; global canonical statutes/acts live under distinct read-only reference labels so case ingestion never mutates another case's entities.
5. **Object Storage (`private_storage/` locally → S3/MinIO in cloud):**
   - Partitioned prefixes: `documents/{case_id}/{document_id}/...`, `rois/{case_id}/{document_id}/...`, `avatars/{user_id}/{uuid}.{ext}`. Never served without an authenticated, path-confined handler.

---

## 6. Deployment, Lifecycle & Observability Standards

- **Reverse Proxy Same-Origin Pattern:** Deploy Nginx/Envoy/Cloudflare routing `/` → Frontend static bundle and `/api/*` → FastAPI backend on the **same origin**, resolving cross-origin `csrf_token` cookie visibility and simplifying CORS.
- **Startup & Shutdown Lifecycle (`backend/main.py`):**
  - Validate production invariants at boot (`ENVIRONMENT=production` requires `COOKIE_SECURE=true`, `len(JWT_SECRET_KEY) >= 32`, `JWT_ALGORITHM in {HS256,HS384,HS512}`, explicit `CORS_ORIGINS` without `*`, non-empty `FIREBASE_ADMIN_PROJECT_ID`).
  - Initialize shared `httpx.AsyncClient` pools, Qdrant schema, and Neo4j driver once on startup; close `engine.dispose()`, `close_redis_client()`, `close_qdrant_client()`, `close_neo4j_driver()`, and LLM HTTP clients on shutdown.
- **Health vs. Diagnostics:**
  - `/health` (public, unauthenticated): liveness `{"status": "ok"}`.
  - `/health/ready` (internal/admin-gated): checks DB/Redis/Qdrant/Neo4j connectivity without leaking raw exception strings, hostnames, or credentials.
- **CI/CD Quality Gates:**
  - `pytest` consolidated across `tests/` and `backend/` (offline suite with `@pytest.mark.live` excluded by default).
  - `tsc --noEmit` + `vite build` + `node --test` (all zero-error).
  - Secret scanning (Gitleaks/TruffleHog) to prevent `.env.example` credential leaks.

