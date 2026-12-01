# LLD-06: External Research & SSRF-Safe Egress Layer

**Maps to Audit Findings:** `M7-01..M7-22`, `M8-04`

---

## 1. SSRF-Safe Fetcher & DNS-Pinning Architecture (`backend/web_research/security.py`)

```mermaid
flowchart LR
    URL["Candidate URL (Connector / Redirect Hop)"] --> Parse["validate_url_syntax: https/http only, no userinfo (@), host allowlist check"]
    Parse --> DNS["Async getaddrinfo(host, port)"]
    DNS --> IPCheck["For ALL resolved IPs: unwrap ipv4_mapped; require ip.is_global and not private/loopback/link_local/reserved/multicast/unspecified"]
    IPCheck --> Pin["Pinned Transport: connect directly to validated IP with Host header + TLS SNI=host"]
    Pin --> Stream["httpx.stream(follow_redirects=False) + enforce max_bytes while streaming chunks"]
    Stream -->|"301/302/303/307/308 (hops < 5)"| URL
    Stream -->|"200 OK"| Out["Return Bounded Bytes / Sanitized Text"]
```

### Mandatory Rules
1. **No Automatic Redirects:** Always pass `follow_redirects=False`; inspect `Location` and re-run full `validate_url` + IP validation on every redirect hop (max 5 hops).
2. **Eliminate DNS Rebinding (TOCTOU):** Connect using the validated IP from `loop.getaddrinfo()` via a custom `httpx.AsyncBaseTransport` / socket connect hook while preserving `Host` header and TLS `server_hostname` (SNI).
3. **Complete IPv4/IPv6 Blocklist:** Replace partial `_BLOCKED_NETWORKS` with `ip_obj = ip.ipv4_mapped or ip` followed by `ip_obj.is_global and not (ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified)` (covers `0.0.0.0/8`, `100.64.0.0/10`, `169.254.0.0/16`, `::/128`, `::ffff:127.0.0.1`).
4. **Mandatory Host Allowlists per Connector:**
   - `ecourts_web` → `{"services.ecourts.gov.in"}`
   - `indian_kanoon` → `{"indiankanoon.org", "www.indiankanoon.org"}`
   - `india_code` → `{"indiacode.nic.in", "www.indiacode.nic.in"}`
   - `supreme_court` → `{"main.sci.gov.in"}`
   - `ijfmr` → `{"ijfmr.com", "www.ijfmr.com"}`
   - `ml/*/inference/remote_predictor.py` → shared `_validate_endpoint_url` (`http`/`https`, no userinfo, `follow_redirects=False`, response byte cap, optional `Authorization` bearer header).
5. **Client & Memory Hygiene:** Reuse shared `httpx.AsyncClient` pools (closed on `lifespan` shutdown); stream bodies with chunk byte limits instead of unbounded `await client.get(...)`.

---

## 2. Connector Resilience, Rate Limiting & Sanitization

- **Fix `duckduckgo.py:248`:** Replace blocking/crashing `await time.sleep(...)` with `await asyncio.sleep(...)` and share `ConnectorRegistry` on `app.state` so rate limits persist across requests.
- **Bound `IJFMRConnector.search`:** Replace sequential 18-request loop (270s hang risk) with bounded concurrent fetches (semaphore=3, overall `asyncio.wait_for` budget=15s) and abort after 2 consecutive timeouts.
- **Parameterize `IndiaCodeConnector`:** Use `params={"query": query}` rather than `.format(query=query)` string interpolation; fix `IndiaCodeAdapter.search` `has_more` pagination boundary (`50`).
- **Sanitize Scraped HTML & URLs:**
  - Strip HTML tags from `IndiaCodeAdapter` `footnotes_html` using BeautifulSoup `.get_text(" ", strip=True)` before storing or returning.
  - Drop raw `response.text` fallbacks in web connectors when HTML parsing fails.
  - Validate every extracted search result `url` through `validate_url` before emitting `SearchResult` / `Citation`.
- **Bound Regex Extraction (`web_research_kg_builder.py`):** Cap input text slice and replace `[A-Z][a-zA-Z\s]*` with bounded non-backtracking quantifiers run inside `asyncio.to_thread` (preventing ReDoS / event-loop stalls).

---

## 3. Legal Sources, eCourts & Provenance Integrity

1. **Fix `backend/legal_sources/settings.py:33`:** Change `(await db.scalars(...).all())` to `(await db.scalars(...)).all()`.
2. **Enforce Admin Source Toggles Everywhere:**
   - Pass `enabled=True` into `get_adapter(source_id, enabled=True)` after DB `is_source_enabled` check in `api/legal_sources.py`.
   - Enforce `is_source_enabled(source_id, db)` inside `import_source_document` before contacting any external adapter.
3. **Fix `LegalSourceResponse.health`:** Make `health: Optional[SourceHealth] = None` in `backend/schemas/legal_sources.py:53`.
4. **Fix `LegalSourceImport` Ledger State Machine (`import_service.py`):**
   - Track `last_reached_state` accurately; on `IMPORT_FAILED`, mark `reached: True` *only* for steps completed prior to failure.
   - Persist initial `LegalSourceImport` row before external fetch (or persist failure in a fresh transaction after `rollback()`); clear `row.error = None` on retry; unlink `stored_path` if validation/processing throws.
5. **Fix `ECourtsIndiaAdapter._search_record`:** Never fall back to `response.cases[0]` when `cnr` does not match `case_identifier` — raise `LookupError`. Extract clean basenames in `_as_orders`.
6. **Fix `ECourtsClient`:** Reuse `httpx.AsyncClient`, enforce `allowed_content_types` and response max bytes in `_get_bytes`, enforce `https://` on `ECOURTSINDIA_BASE_URL`, align `max_page_size` across `config.py`/`schemas/ecourts.py`/`ecourts_kg_builder.py`, honor `Retry-After` on `429`, and replace deprecated `datetime.utcnow()` with `datetime.now(timezone.utc)`.
7. **Fix `WebResearchOrchestrator` & `CitationBuilder`:**
   - Delete unauthenticated `backend/legal_research/router.py`.
   - Use `SourceType.WEB_SEARCH` for web items, preserve `document_id`/`page_number` for `local_rag`, keep `events` request-local and attach to `AgentResult.events`, run `CitationVerifier` on synthesized answers, fix `CitationValidator._extract_date_status` regex (`((?:19|20)\d{2})`), and default `CitationBuilder` `verified=False`.
   - Type `case_id: UUID` in `backend/api/web_research.py` and redact raw `str(exc)` from HTTP responses.

