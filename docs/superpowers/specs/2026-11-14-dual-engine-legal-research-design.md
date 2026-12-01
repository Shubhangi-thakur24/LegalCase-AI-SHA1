# Dual-Engine Legal Research System Design

**Date:** 2026-11-14  
**Status:** Approved  
**Topic:** Live Legal Research with Dual Retrieval Engines, AI Answer Synthesis, Full-Text Case Import, Official Links, and Credential Transparency  

---

## 1. Intent and The Why

Legal researchers require trustworthy, verifiable primary authorities (court judgments and statutory provisions) that directly address their queries, along with:
1. **Direct Official & Open Links**: Every source must link to authentic primary documents (e.g. `indiankanoon.org/doc/...`, `indiacode.nic.in/...`, and official court portals).
2. **Substantive Short Descriptions**: Every card must provide a verified holding excerpt so lawyers can assess relevance immediately.
3. **AI Synthesis Without Hallucinations**: An introductory summarized legal answer citing retrieved evidence `[1]`, `[2]`, with a strict prohibition on synthetic/hallucinated answers.
4. **One-Click Import to Case**: The ability to import judgments and statutes found via public research directly into an active case's document library for courtroom RAG and analysis.
5. **Clear Credential Transparency**: If the commercial eCourts Partner API key is not configured, the system must clearly display an informational notice explaining that eCourts certified docket copies require credentials, while seamlessly continuing research via public open legal sources.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Dual-Engine Legal Retrieval**:
  - **Engine 1 (Free Live Public Search)**: Searches Indian Kanoon (judgments) and India Code (statutory provisions) with zero API keys required.
  - **Engine 2 (Commercial eCourts Partner API)**: Queries `webapi.ecourtsindia.com` for official case records and certified PDFs when configured with `ECOURTSINDIA_API_KEY`.
- **AI Synthesis Overview**: Generates a grounded legal answer at the top of the results page citing retrieved sources `[1]`, `[2]`. If evidence is insufficient, states so plainly without fabricating text.
- **Full-Text Document Import**: Implements `fetch_for_import` on open legal sources so users can import a public judgment or statutory provision directly into a case document repository.
- **Accurate Excerpts & Official Links**: Parses excerpts directly from search result cards and pairs them with authentic URLs, citations, court names, and decision dates.
- **Transparent Credential Notice**: If `ECOURTSINDIA_API_KEY` is missing or disabled, reports an informational warning explaining how to configure it in `.env`, without interrupting public search.

### Non-Goals
- Bypassing or solving image CAPTCHAs or Cloudflare bot challenges on government websites (`sci.gov.in`, `services.ecourts.gov.in`).
- Scraping third-party subscription databases (e.g. SCC Online, Manupatra).

### Anti-Goals
- Generating synthetic or fabricated case laws, citations, or statutory provisions.
- Blocking public legal research when commercial eCourts credentials are absent.
- Cluttering search results with static placeholder cards ("*This source is linked, not read*").

---

## 3. Approaches and Decisions

### Considered Approaches
1. **Strict eCourts Commercial API Only**: Require `ECOURTSINDIA_API_KEY` for all queries. (Rejected: blocks users without a paid subscription).
2. **Dual-Engine Architecture with Free Live Retrieval (Selected)**: Combines open live search (Indian Kanoon & India Code) with commercial eCourts partner APIs.

### Key Decisions
- **AI Synthesis (Selected: Option B)**: Include an AI legal overview at the top of the research page citing retrieved sources, strictly constrained against hallucinations.
- **Case Import (Selected: Option B)**: Enable one-click import for open legal sources (`permits_import = True`), fetching document text from Indian Kanoon / India Code and storing it in the user's case library.
- **Snippet Extraction (Builder Call)**: Parse holding excerpts directly from the search result HTML container to eliminate secondary HTTP latency and avoid rate limits.
- **Portal Clean-Up (Builder Call)**: Suppress static `OfficialLinkAdapter` cards from search results; official portal links remain organized in their dedicated header directory.
- **Response Envelope (Builder Call)**: `POST /legal-sources/search` returns `{ results, answer, sections, warnings, sources_skipped }` so the frontend can display both the AI summary and credential notices cleanly.

---

## 4. Architecture & Workflow

```mermaid
flowchart TD
    Query[User Research Query] --> API["POST /api/v1/legal-sources/search"]
    
    API --> OpenEngine["Engine 1: Open Live Retrieval\n(Indian Kanoon & India Code)"]
    API --> ECourtsCheck{"Engine 2: eCourts API\nConfigured?"}
    
    ECourtsCheck -- "Yes" --> QueryECourts["Fetch from webapi.ecourtsindia.com"]
    ECourtsCheck -- "No" --> AddWarning["Add Warning: 'eCourts API key unconfigured.\nPublic legal sources active.'"]
    
    OpenEngine --> ParseSnippet["Parse Titles, URLs, Excerpts, Citations"]
    QueryECourts --> MergeResults["Merge & Deduplicate Results"]
    ParseSnippet --> MergeResults
    AddWarning --> MergeResults
    
    MergeResults --> HasEvidence{"Evidence Found?"}
    HasEvidence -- "Yes" --> Synthesize["LLM Synthesis with Citations [1], [2]\nStrictly Grounded in Evidence"]
    HasEvidence -- "No" --> NoSynth["answer = None\n'No authoritative evidence found.'"]
    
    Synthesize --> ReturnPayload["Return Results + AI Answer + Warnings"]
    NoSynth --> ReturnPayload
    
    ReturnPayload --> UI["Render on ResearchPage:\n1. AI Answer Overview\n2. Credential Notice Banner\n3. Source Cards with 'Import to Case' Button"]
```

---

## 5. Detailed Component Specifications

### 5.1 Backend Adapters & Connectors
1. **`backend/web_research/connectors/indian_kanoon.py`**:
   - Enhance `search()` to extract snippet text from each result item block in HTML.
   - Enhance `fetch()` to retrieve full text of judgments for document import.
2. **`backend/legal_sources/adapters/open_legal.py`**:
   - Create `OpenLegalSourceAdapter(LegalSourceAdapter)` implementing:
     - `search(query, filters, page, page_size) -> SearchPage`
     - `read_document(ref) -> SourceDocumentDetail`
     - `fetch_document(ref) -> FetchedDocument` (enabling `permits_import = True` with text content and SHA-256 hash).
3. **`backend/legal_sources/registry.py`**:
   - Register `indian_kanoon` and `india_code_live` as active searchable sources.
   - Configure official portal adapters (`OfficialLinkAdapter`) so they do not populate query search results.
4. **`backend/api/legal_sources.py`**:
   - Update `POST /search` to optionally run `WebSynthesizer` over retrieved evidence if `generate_answer=True`.
   - Include `answer`, `sections`, and `warnings` in `LegalSourceSearchResponse`.
   - Guard against synthetic answers: if zero sources match, return `answer=None` and an explicit note.

### 5.2 Frontend UI
1. **`frontend/src/api/research.ts`**:
   - Update `researchApi.search` to return the complete response envelope:
     `{ results: ResearchResult[], answer?: string, sections?: Record<string, string>, warnings: string[], sourcesSkipped?: Record<string, string> }`.
2. **`frontend/src/pages/app/ResearchPage.tsx`**:
   - **Credential Notice Banner**: Show dismissible notice if eCourts API key is unconfigured.
   - **AI Synthesis Card**: Display structured answer (`short_answer`, `legal_principles`, `supporting_sources`) with citation badges matching `[1]`, `[2]`.
   - **Source Cards**: Display Title, direct URL link, Court, Date, Citation, holding excerpt, and an "Import to Case" button with modal to select target case.

---

## 6. What's Left to the Builder

- Exact CSS styling matching the design tokens (`paper`, `ink`, `brass`, `navy`).
- Integration tests in `tests/test_open_legal_sources.py` validating search, excerpt extraction, import, and empty-state anti-hallucination behavior.
