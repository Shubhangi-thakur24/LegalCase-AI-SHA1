# LegalCase AI — Production System Design Index

**Date:** 2026-11-11  
**Design Strategy:** High-Level Design (HLD) + Targeted Low-Level Design (LLD)  
**Audit Baseline:** [docs/audit/modules/README.md](../audit/modules/README.md)

---

## 1. Design Documents

| Document | Scope | Link |
|---|---|---|
| **High-Level Design (HLD)** | Production topology, trust zones, async worker decoupling, polyglot persistence, lifecycle & CI gates | [HLD.md](./HLD.md) |
| **LLD-01: Identity, Auth, CSRF & RBAC** | Auth flows, Redis OTP/JTI store, Firebase verification, RBAC normalization, cookie & avatar isolation | [LLD_01_IDENTITY_AUTH_RBAC.md](./lld/LLD_01_IDENTITY_AUTH_RBAC.md) |
| **LLD-02: Database, Migrations & Concurrency** | Reconciled ERD, Alembic migration fixes, composite/GIN indexes, optimistic lease replacing `FOR UPDATE` | [LLD_02_DATABASE_MIGRATIONS_CONCURRENCY.md](./lld/LLD_02_DATABASE_MIGRATIONS_CONCURRENCY.md) |
| **LLD-03: Document Ingestion & Intelligence** | OOXML/PDF bomb caps, storage prefix isolation, async job state machine, Docling/LLM NER hardening | [LLD_03_DOCUMENT_INGESTION_INTELLIGENCE.md](./lld/LLD_03_DOCUMENT_INGESTION_INTELLIGENCE.md) |
| **LLD-04: Hybrid RAG & Knowledge Graph** | Fail-closed Qdrant/Neo4j scoping, persistent PG FTS, prompt injection defense, LLM proxy removal | [LLD_04_HYBRID_RAG_KG_ISOLATION.md](./lld/LLD_04_HYBRID_RAG_KG_ISOLATION.md) |
| **LLD-05: Multi-Agent & Courtroom Engine** | Orchestrator contracts, strict LLM JSON parsing, `Saar` validator fixes, bounded turns, audio validation | [LLD_05_AGENTS_COURTROOM_ENGINE.md](./lld/LLD_05_AGENTS_COURTROOM_ENGINE.md) |
| **LLD-06: External Research & SSRF Egress** | Redirect-safe & DNS-pinned fetcher, IPv4/IPv6 global check, host allowlists, import ledger fixes | [LLD_06_EXTERNAL_RESEARCH_SSRF_EGRESS.md](./lld/LLD_06_EXTERNAL_RESEARCH_SSRF_EGRESS.md) |
| **LLD-07: Frontend Contracts & Client** | OpenAPI-typed client, refresh/CSRF/`AbortSignal` fixes, React hooks & DOM XSS remediation, TS build fixes | [LLD_07_FRONTEND_CONTRACTS_CLIENT.md](./lld/LLD_07_FRONTEND_CONTRACTS_CLIENT.md) |

---

## 2. Audit-to-Design Traceability (Critical & High Blockers)

| Audit Finding(s) | Summary | Addressed In |
|---|---|---|
| `M1-01` | Live secrets in `.env.example` | `HLD.md` §6 (CI secret scan + rotation) |
| `M1-02`, `M2-01`, `M3-02`, `M9-05` | Self-assigned `ADMIN` role & role casing drift (`ADMIN` vs `admin`) | `LLD-01` §1, §4; `LLD-07` §2 |
| `M1-03`, `M1-04`, `M1-06`, `M1-08` | Token disclosure in HTTP JSON, unverified Firebase email takeover, `aud` bypass, in-memory replay | `LLD-01` §1–§3 |
| `M1-05`, `M4-01` | Unauthenticated `private_storage/` read via `/avatars/{filename}` | `HLD.md` §3, §5; `LLD-01` §5; `LLD-03` §1 |
| `M1-07`, `M9-04` | CSRF cookie `Path=/api/v1/auth` & refresh missing `X-CSRF-Token` | `HLD.md` §6; `LLD-01` §3, §5; `LLD-07` §2 |
| `M2-02..M2-05`, `M2-08`, `M2-10` | Alembic drift, missing `passive_deletes=True`, `CaseChat` missing rollback | `LLD-02` §2, §4.3 |
| `M2-06`, `M3-12`, `M3-01` | Duplicate router in `schemas/important_facts.py`, missing `SearchResultSource` import | `LLD-02` §5; `LLD-07` §1 |
| `M3-03`, `M3-14..M3-16` | `/api/qa` subprocess races, env secret leaks, wrong `cwd` | `HLD.md` §4; `LLD-07` §1 |
| `M3-08`, `M3-10`, `M2-21`, `M5-06`, `M5-15` | `VIEWER` analysis write escalation, duplicate jobs, `FOR UPDATE` across LLM calls | `LLD-01` §4; `LLD-02` §4.2–4.3 |
| `M4-02..M4-09` | `asyncio.run()` in event loop, `_build_canonical` crash, `NameError`, XML prompt breakout, ZIP/PDF bombs | `HLD.md` §4; `LLD-03` §1–§4 |
| `M5-01..M5-05` | Courtroom `ValueError` JSON parse crash, `validator.py` `TypeError`, `Sutradhar` empty analysis | `LLD-05` §1–§3 |
| `M6-01..M6-07` | Hardcoded `api.ai.kodekloud.com` proxy, KG IDOR & build crash, `trust_remote_code=True`, optional Qdrant filters | `HLD.md` §3; `LLD-04` §1–§3 |
| `M7-01..M7-12` | Redirect/DNS-rebinding SSRF, `legal_sources` `await` crash, DuckDuckGo `time.sleep`, provenance loss | `LLD-06` §1–§3 |
| `M8-01`, `M8-02` | Cloud loader path traversal, `trust_remote_code=True` in scripts | `LLD-03` §4 |
| `M9-01..M9-03`, `M9-06..M9-10`, `M9-14` | React hooks crash, DOM XSS in `Highlight`, camelCase crashes, 404 routes, `AbortSignal` drop, TS errors | `LLD-07` §1–§3 |
| `M10-01..M10-08` | `pytest.ini` hiding 52 backend test files, `conftest.py` prod DB fallback, broken/tautological security tests | `HLD.md` §6 |

---

## 3. Recommended Production Rollout Order

1. **Wave 0 — Emergency Security Containment:** Rotate keys from `.env.example` & scrub history; remove `RegisterRequest.role`; remove `api.ai.kodekloud.com` default; disable HTTP token preview delivery; lock down `/avatars/{filename}` & `/knowledge-graph/cases/{case_id}`; fix `firebase-login` email-verified check.
2. **Wave 1 — Core Stability & Contracts:** Fix `cases.py` `SearchResultSource`, `legal_sources/settings.py` `await`, `important_facts` schema, `qa.py` locks/admin gate, Frontend `ProfilePage`/`DocumentTextViewer` hooks, `Highlight` XSS, `searchApi`/`researchApi` casing, CSRF `Path=/` + `X-CSRF-Token`, and `tsc --noEmit` errors.
3. **Wave 2 — Infrastructure Decoupling & Data Integrity:** Apply Alembic reconciliation + GIN/composite indexes (`LLD-02`), move OTP/JTI/rate limits to Redis (`LLD-01`), migrate `KeywordSearch` to PostgreSQL FTS, offload Docling/OCR/LLM pipelines to async workers (`LLD-03`), and replace `FOR UPDATE` LLM locks with optimistic leases.
4. **Wave 3 — Egress Hardening & CI Verification Gate:** Deploy SSRF redirect/DNS-pinning transport (`LLD-06`), enforce fail-closed Qdrant/Neo4j filters (`LLD-04`), unify `pytest` config (`tests/` + `backend/`), fix broken tests in `tests/test_security.py`, and enable OpenAPI TS contract checks in CI.

