# Legal Source Registry & Provenance Protocol

**Document Version:** 1.0.0-M1  
**Classification:** Foundational Architecture Contract (Milestone 1)  
**System:** LegalCase AI

---

## 1. Architectural Purpose & Legal Data Invariants

In Indian jurisprudence, an artificial intelligence system must never generate case names, statutory sections, or judicial citations from ungrounded parametric memory. A legal AI that hallucinates an authority is worse than useless—it is active malpractice.

This registry establishes:
1. The authoritative hierarchy of legal sources across three distinct tiers.
2. The permitted access mechanisms, authentication credentials, and request rate limits.
3. Strict non-bypass policies (no automated CAPTCHA solving, no undocumented scraping of restricted portals).
4. Mandatory cryptographic provenance, source snapshotting, and judicial treatment ledgers.

---

## 2. The Three-Tier Source Hierarchy

```mermaid
flowchart TD
    subgraph L1 [Level 1: Official Primary Legal Sources (Highest Authority)]
        direction TB
        IC["1. India Code (Central Acts & Statutory Text)<br/>https://www.indiacode.gov.in"]
        eSCR["2. Supreme Court e-SCR (Official Reports & Multilingual Judgments)<br/>https://scr.sci.gov.in"]
        eCourts["3. eCourts Services (District & High Court Orders)<br/>https://judgments.ecourts.gov.in"]
        SCI["4. Supreme Court Official Portal (Daily Orders & Notices)<br/>https://www.sci.gov.in"]
        eGaz["5. eGazette (Notifications, Acts, Commencement Dates)<br/>https://egazette.gov.in"]
    end

    subgraph L2 [Level 2: Legal Research Discovery Sources (Secondary Indices)]
        direction TB
        IK["1. Indian Kanoon (Judgment Discovery & Citation Network)<br/>Documented API with Attribution"]
        OA["2. OpenAlex & Crossref (Scholarly Publications & DOIs)<br/>Academic Literature & Law Commission Indices"]
        GS["3. Google Scholar (Legal Scholarship & Treatises)"]
    end

    subgraph L3 [Level 3: General Internet Research (Discovery Only)]
        direction TB
        Web["Egress-Controlled Web Search (Tavily / DDG)<br/>Discovers research papers, notifications, commentary"]
    end

    L1 --> Authority["Primary Authority<br/>(Establishes Binding Law)"]
    L2 --> Discovery["Research Discovery<br/>(Finds Precedent Candidates)"]
    L3 --> Lead["Investigation Lead<br/>(Must Open & Inspect Original Document)"]
```

---

## 3. Level 1 — Official Primary Legal Sources

### 3.1 India Code (National Portal for Legislative Information)
- **Domain:** `indiacode.nic.in`, `www.indiacode.gov.in`
- **Legal Authority:** Official repository of Central and State Acts, repealed statutes, and amending legislation enacted by Parliament.
- **Access Protocol:** HTTPS REST endpoints / structured HTML extraction.
- **Egress Policy:** Host pinned to `indiacode.nic.in`. Parameterized queries: `params={"query": query}`. No raw string formatting.
- **Data Extracted:** Act Title, Act Number, Year, Enactment Date, Ministry, Sections, Footnotes, Schedules, and Statement of Objects and Reasons.
- **Limitations:** Does not contain case law or judicial interpretations.

### 3.2 Supreme Court of India — e-SCR Portal
- **Domain:** `scr.sci.gov.in`
- **Legal Authority:** Official publication of Supreme Court Reports (SCR). Serves authoritative headnotes, ratio decidendi, and full judgments in English and scheduled Indian languages (Hindi, etc.).
- **Access Protocol:** Documented public search query interface and PDF retrieval.
- **Egress Policy:** Host pinned to `scr.sci.gov.in`.
- **Data Extracted:** Official SCR citation (e.g. `[2024] 2 S.C.R. 450`), Neutral Citation (e.g. `2024 INSC 120`), Coram / Bench (Hon'ble Judges), Judgment Date, Headnote, Ratio, and authentic PDF stream.
- **Multilingual Support:** Preserves bilingual English/Hindi judgment versions when indexed by e-SCR.

### 3.3 eCourts Services (Judgments and Orders Portal)
- **Domain:** `judgments.ecourts.gov.in`, `services.ecourts.gov.in`
- **Legal Authority:** Public record of orders and judgments delivered by District Courts and High Courts across India.
- **Access Protocol:** Official eCourts Web API (where keys are provisioned) or public judgment discovery search.
- **CAPTCHA & Access Rule:** The public eCourts portal frequently employs CAPTCHA gates. **The system shall never attempt to solve, OCR, or bypass eCourts CAPTCHAs.** If an API key is not active, the system links the user directly to the official portal with search parameters pre-populated.

### 3.4 Supreme Court Official Website
- **Domain:** `main.sci.gov.in`, `www.sci.gov.in`
- **Legal Authority:** Daily orders, interim notices, cause lists, office reports, and administrative circulars.
- **Access Protocol:** HTTPS direct fetch under `services.ecourts.gov.in` / `main.sci.gov.in` allowlist.

### 3.5 eGazette of India
- **Domain:** `egazette.gov.in`
- **Legal Authority:** Official publication of extraordinary gazettes, statutory rules, orders (SROs), and commencement notifications.
- **Access Protocol:** Official search index by notification number and year.

---

## 4. Level 2 — Legal Research Discovery Sources

### 4.1 Indian Kanoon
- **Domain:** `indiankanoon.org`
- **Role:** Comprehensive full-text search, citation cross-linking, and snippet fragment discovery.
- **Legal Classification:** Independent commercial index (Secondary).
- **Access Protocol:** Official Indian Kanoon HTTP API (`/api/search/`, `/api/doc/`).
- **Policy & Attribution:** All citations and passages derived via Indian Kanoon must explicitly preserve the Kanoon doc ID and display official attribution. The original judgment text is treated as primary once fetched.

### 4.2 OpenAlex & Crossref
- **Role:** Discovery of peer-reviewed legal research papers, Law Commission reports, comparative constitutional analyses, and DOIs.
- **Access Protocol:** OpenAlex REST API (`api.openalex.org`), Crossref REST API.
- **Classification:** Research and Academic Secondary Literature (categorized separately from judgments).

---

## 5. Level 3 — General Internet Research

- **Providers:** Tavily Legal, DuckDuckGo, Firecrawl.
- **Role:** Broad web discovery for emerging notifications, press releases, high-court circulars, and secondary commentary.
- **Non-Negotiable Rule:** **A web search snippet is never legal evidence.** When a search result identifies a relevant judgment or notification, the research agent must follow the URL, validate the host against the SSRF allowlist, and retrieve the primary document before formulating any legal conclusion.

---

## 6. Cryptographic Provenance Ledger Schema

Every document or statutory fragment imported into LegalCase AI is persisted in PostgreSQL with an immutable provenance audit record:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "LegalSourceProvenanceLedger",
  "type": "object",
  "required": [
    "source_id",
    "source_level",
    "canonical_url",
    "resolved_ip",
    "retrieval_timestamp",
    "content_sha256",
    "judicial_status",
    "status_verified_at"
  ],
  "properties": {
    "source_id": { "type": "string", "format": "uuid" },
    "source_level": { "type": "string", "enum": ["LEVEL_1_PRIMARY", "LEVEL_2_DISCOVERY", "LEVEL_3_WEB"] },
    "canonical_url": { "type": "string", "format": "uri" },
    "resolved_ip": { "type": "string" },
    "retrieval_timestamp": { "type": "string", "format": "date-time" },
    "content_sha256": { "type": "string", "pattern": "^[a-f0-9]{64}$" },
    "raw_byte_count": { "type": "integer" },
    "http_status_code": { "type": "integer" },
    "court_or_authority": { "type": "string" },
    "case_or_act_identifier": { "type": "string" },
    "judicial_status": {
      "type": "string",
      "enum": [
        "FOLLOWED",
        "REFERRED_TO",
        "DISTINGUISHED",
        "OVERRULED",
        "PARTIALLY_OVERRULED",
        "REVERSED",
        "RECONSIDERED",
        "STATUS_NOT_ESTABLISHED"
      ]
    },
    "status_verified_at": { "type": "string", "format": "date-time" }
  }
}
```

---

## 7. Administrative Controls & Emergency Source Kill-Switches

1. **Database Source Disabling:** Admins can toggle `is_active=False` in `legal_source_settings`. Disabled sources are immediately bypassed in all agent workflows.
2. **SSRF Fail-Closed Enforcement:** All outbound research requests pass through `web_research/security.py`, blocking non-global IPs (`0.0.0.0/8`, `100.64.0.0/10`, `127.0.0.0/8`, `169.254.0.0/16`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `::1`, and IPv4-mapped `::ffff:`).
3. **Egress Host Allowlists:** Each connector enforces a strict host allowlist:
   - `ecourts_web` -> `{"services.ecourts.gov.in", "judgments.ecourts.gov.in"}`
   - `indian_kanoon` -> `{"indiankanoon.org", "www.indiankanoon.org"}`
   - `india_code` -> `{"indiacode.nic.in", "www.indiacode.nic.in"}`
   - `supreme_court` -> `{"main.sci.gov.in", "scr.sci.gov.in"}`

