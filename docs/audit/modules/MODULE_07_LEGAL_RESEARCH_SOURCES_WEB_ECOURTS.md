also# Module 7 Audit Report: Legal Research, Legal Sources, Web Research & eCourts

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (SSRF, XSS/Sanitization, Authorization, Provenance Integrity, Availability & Correctness)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed (78 Files + Callers)

- **API Routers (`5`):** `backend/api/{ecourts,legal_research,legal_sources,precedents,web_research}.py`
- **`backend/legal_research/` (`24`):** service, retrievers, query analyzer/normalizer, fusion, reranker, evidence processor, citation builder, router, schemas, tests
- **`backend/legal_sources/` (`16`):** registry, settings, adapters (`ecourtsindia`, `india_code`, `official_link`), `acquisition/import_service.py`, `evidence/provenance.py`, schemas
- **`backend/web_research/` (`26`):** `security.py`, `orchestrator.py`, `synthesizer.py`, `validator.py`, `fusion.py`, `ecourts_kg_builder.py`, `web_research_kg_builder.py`, 6 connectors (`duckduckgo`, `ecourts_web`, `ijfmr`, `indian_kanoon`, `india_code`, `supreme_court`), tests
- **`backend/ecourts/` (`7`):** `client.py`, `config.py`, `errors.py`, `schemas.py`, `tests/test_client.py`

---

## 2. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M7-01** | Security / SSRF | `backend/web_research/security.py:20-30, 46-66, 134-184`, `web_research/connectors/*.py` | **SSRF via redirect-before-validation, DNS rebinding, missing IP ranges, & missing `allowed_hosts`.** `safe_fetch` enables `follow_redirects=True` and validates `response.url` only *after* redirect execution; `socket.getaddrinfo` runs separately from `client.get` (TOCTOU DNS rebinding); `_BLOCKED_NETWORKS` omits `0.0.0.0/8`, `100.64.0.0/10`, `::/128`, and `::ffff:` IPv4-mapped IPv6; and none of the 6 connectors pass `allowed_hosts` while following scraped `href.startswith("http")` links. | Set `follow_redirects=False` and validate every redirect hop; use `ip.is_global` + unwrap `ipv4_mapped`; pin resolved IPs in transport; pass domain `allowed_hosts` per connector. |
| **M7-02** | Correctness / Crash | `backend/legal_sources/settings.py:32-34` | **Runtime `AttributeError` breaks `GET /legal-sources` & `POST /legal-sources/search`.** Executes `(await db.scalars(select(LegalSourceSetting)).all())` — calling `.all()` on the unawaited coroutine before `await`. | Change to `(await db.scalars(select(LegalSourceSetting))).all()`. |
| **M7-03** | Security / Authz | `backend/legal_research/router.py:8-47` | **Unauthenticated case-scoped router (`backend/legal_research/router.py`).** Has no `get_current_user` or `get_authorized_case`, instantiates `LegalResearchService()` at import time, and returns raw `str(e)`. (Unmounted in `main.py`, which uses `backend/api/legal_research.py`, but dangerous if imported/mounted.) | Delete `backend/legal_research/router.py` or secure with `get_current_user` + `get_authorized_case`. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M7-04** | Async / Crash | `backend/web_research/connectors/duckduckgo.py:248`, `api/web_research.py:140` | **`await time.sleep(...)` blocks event loop & raises `TypeError` on 2nd search; registry rebuilt per request.** | Use `await asyncio.sleep(...)` and cache `ConnectorRegistry` on `app.state`. |
| **M7-05** | Resource / DoS | `web_research/security.py:50, 148, 176-182`, `web_research/connectors/*.py` (`fetch`) | **Unclosed `httpx.AsyncClient` instances, unbounded `client.get` RAM buffering, and blocking `socket.getaddrinfo`.** Every `fetch` leaks sockets; chunked responses bypass `Content-Length` check and can OOM workers. | Use `async with httpx.AsyncClient(...)`, stream responses inside `safe_fetch` with a byte cap, and use async DNS resolution. |
| **M7-06** | Authz / Policy | `backend/api/legal_sources.py:142,238,318,382`, `import_service.py:175-185`, `adapters/__init__.py:48-49` | **Admin DB source disable switch ignored by `get_adapter` and `import_source_document`.** Calling `get_adapter` without `enabled=True` falls back to env defaults, and `import_source_document` skips `is_source_enabled(source_id, db)`. | Check `is_source_enabled` in `import_source_document` and pass `enabled=True` after DB authorization. |
| **M7-07** | Contract / Crash | `backend/api/legal_sources.py:144,155,182`, `schemas/legal_sources.py:53` | **500 `ResponseValidationError` on `GET /api/v1/legal-sources` when health check fails.** `LegalSourceResponse.health` is non-optional while router sets `None` on failure. | Make `health: Optional[SourceHealth] = None`. |
| **M7-08** | Availability / DoS | `backend/web_research/connectors/ijfmr.py:67-84, 132` | **Unbounded 18-request sequential scrape loop swallows `TimeoutException` (~270s hang).** | Bound archive scans / concurrent budget and stop on repeated timeouts. |
| **M7-09** | Security / XSS & Prompt | `legal_sources/adapters/india_code.py:401,422-481`, `web_research/connectors/*.py`, `orchestrator.py:416`, `synthesizer.py:84`, `schemas/web_research.py:15-18` | **Raw HTML (`footnotes_html`, raw `response.text` fallback), unvalidated `javascript:` URLs, and prompt injection via `WebResearchRequest.language`.** | Strip HTML tags, validate extracted URLs (`https://`), remove raw `response.text` fallback, and allowlist `WebResearchRequest.language` + bound `query`. |
| **M7-10** | Provenance / Bugs | `web_research/orchestrator.py:56,68,168-227,380-391`, `synthesizer.py:138-163,203-216`, `api/web_research.py:205-241`, `validator.py:43-45,115-141` | **Citation & provenance corruption.** `orchestrator.py` discards `validated_citations`, mislabels web sources as `RETRIEVED_JUDGMENT`, drops `document_id`/`page_number` for `local_rag`, desynchronizes `[N]` vs `S{N}`, skips `CitationVerifier`, leaks `self._events` across calls while returning `[]` in API, and `CitationValidator._extract_date_status` captures `"20"` instead of 4-digit years. | Populate provenance from `validated_citations`, use `SourceType.WEB_SEARCH`, align indices, run `CitationVerifier`, pass local `events` on `AgentResult`, and fix the year regex. |
| **M7-11** | Provenance / Leaks | `backend/legal_sources/acquisition/import_service.py:94-115, 203-219, 257-263, 366-397` | **Import ledger marks all 5 steps `reached: True` on failure, loses failed rows on `rollback()`, retains stale errors on retry, and leaks orphan disk files.** | Mark steps only up to `last_reached_state`, commit initial row or persist failure cleanly, clear `row.error` on retry, and unlink `stored_path` on failure. |
| **M7-12** | Provenance / Crash | `backend/legal_research/service.py:34,41-43,86-93`, `citation_builder.py:8-25` | **`CitationBuilder` hardcodes `"verified": True` with stub `verify_citations`; `LegalResearchService.answer()` breaks `CitationVerifier`; punctuation-only queries raise unhandled `ValueError`.** | Default `verified: False`, align `answer()` format or deprecate, and handle empty normalized queries gracefully. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M7-13** | Validation / 500 | `backend/api/web_research.py:77, 92, 142` | **`case_id: str` triggers DB `DataError` 500 on malformed UUIDs; unused `synthesizer`.** | Type `case_id: UUID` and remove dead `synthesizer`. |
| **M7-14** | Integrity / ReDoS | `web_research/ecourts_kg_builder.py:775-782`, `web_research_kg_builder.py:153-168,217,541-548` | **Unscoped Neo4j edge `MATCH (a), (b)` across cases; unanchored regex scan on up to 5 MB text on event loop.** | Constrain edges by label/`case_id`, bound text length, and use bounded regex quantifiers. |
| **M7-15** | Availability / Config | `ecourts/client.py:409-526`, `ecourts/config.py:102-134`, `schemas/ecourts.py:11,22` | **Per-retry `AsyncClient` churn, unbounded response body, `_get_bytes` skips `allowed_content_types`, `https://` unverified on `base_url`, `max_page_size=10` conflicts with schema/builder `50`, and `Retry-After` ignored.** | Reuse `AsyncClient`, enforce `allowed_content_types` and byte limit, require `https://`, and align `max_page_size`. |
| **M7-16** | Provenance | `backend/legal_sources/adapters/ecourtsindia.py:423, 693-707, 800` | **`_search_record` falls back to `cases[0]` even when `cnr` doesn't match; `_as_orders` passes URL paths into filename.** | Require exact identifier match before returning a record and extract clean basenames. |
| **M7-17** | Bug / Injection | `legal_sources/adapters/india_code.py:173-197`, `web_research/connectors/india_code.py:49` | **`has_more` infinite pagination loop past 50 hits; raw `.format(query=query)` URL interpolation.** | Cap `has_more` at `50` and pass `params={"query": query}`. |
| **M7-18** | Perf / Security | `backend/api/precedents.py:77-86, 129`, `ml/precedents/inference/remote_predictor.py:68-74` | **No rate limit on `/precedents/search`; sync `httpx.post` blocks threadpool; unvalidated `source_url` schemes.** | Add `@limiter.limit`, use async client/bound timeout, and allow only `http`/`https` `source_url`. |
| **M7-19** | Security / Error Leak | `api/legal_sources.py:252,254,341,405,471`, `api/web_research.py:196`, `web_research/orchestrator.py:101-153` | **Raw `str(exc)` returned in HTTP `detail` / `warnings` / `sources_skipped`.** | Log `exc` server-side and return generic sanitized error messages. |

### Low

- `backend/legal_sources/registry.py:358`: `LEGAL_SOURCE_HIGH_COURTS` checks only `.startswith("https://")` without `urlparse`/host check.
- `backend/ecourts/schemas.py:176,190` & `legal_research/schemas.py:69`: Deprecated naive `datetime.utcnow()` mixed with aware UTC datetimes.
- `legal_research/vector_retriever.py:46-47`: Unguarded lazy `_retriever` init; `citation_builder.py:24-25`: stray unused import; `answer_generator.py` / `reranker.py` / `evaluate_retrieval.py`: unimplemented stubs; `web_research/orchestrator.py:277-298`: `_decide_mode` never returns `"local_only"`.

