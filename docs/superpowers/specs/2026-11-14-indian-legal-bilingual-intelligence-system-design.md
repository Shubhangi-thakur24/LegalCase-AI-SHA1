# Design Specification: Indian Legal Bilingual Intelligence System & Practice Courtroom

**Date:** 2026-11-14  
**Status:** Under Review  
**Target File:** `docs/superpowers/specs/2026-11-14-indian-legal-bilingual-intelligence-system-design.md`

---

## 1. Intent & The Why

Indian legal practice and education face acute challenges:
1. **Transition to New Criminal Laws (Bharatiya Nyaya Sanhita - BNS, Bharatiya Nagarik Suraksha Sanhita - BNSS, Bharatiya Sakshya Adhiniyam - BSA):** Advocates, judges, and law students must constantly translate between historical precedents citing IPC/CrPC/IEA and the active provisions of BNS/BNSS/BSA.
2. **Linguistic Divide:** The vast majority of litigating citizens and district/sessions court filings in India operate in Hindi or regional languages, while high-level research and appellate precedents are documented in English. A true bilingual (Hindi & English) intelligence engine bridges this critical divide without semantic degradation.
3. **Courtroom Readiness Deficit:** Law students and young advocates rarely get realistic adversarial oral advocacy practice before facing a real judge. An interactive courtroom simulator with dynamic judicial intervention, varying difficulty levels, and constructive post-trial critique dramatically improves advocacy skills.
4. **Research Fragmentation:** Precedents (Supreme Court, High Courts, District/Sessions), central acts, constitutional articles, personal/family laws, and research papers are scattered across fragmented portals. A unified hybrid RAG and Knowledge Graph connects these into a single searchable, verifiable web of legal authorities.
5. **Cost & Deployment Barrier:** Traditional enterprise legal tech requires heavy GPUs, expensive subscriptions, and complex server setups. Utilizing a **hybrid architecture with Puter.js** unlocks 100% free, zero-friction client-side previews, free multi-model AI execution (Claude 3.5 Sonnet, GPT-4o, Gemini 1.5 Flash), and instant browser deployment.

---

## 2. Personas & Stakeholders

- **Litigation Advocates:** Need rapid cross-statute provision mapping (IPC ↔ BNS), case timeline chronologies, instant legal drafting (bail, legal notices), and hearing date reminder tracking.
- **Law Students & Interns:** Need realistic moot court and courtroom advocacy simulation across 3 difficulty tiers (District, High Court, Supreme Court bench), with objective AI judicial scoring and pedagogical feedback.
- **Legal Researchers & Academics:** Need deep bilingual search, citation verification, and knowledge-graph traversal across the Constitution, Central Acts, UCC proposals, and Supreme Court ratio decidendi.

---

## 3. Goals, Non-Goals, and Anti-Goals

### Goals
- **True Bilingual Experience & Hindi Legal Document Understanding:**
  - Seamless Hindi (`हिन्दी`) and English toggling with native Devanagari legal terminology throughout navigation, case analysis, citations, and simulation dialogues.
  - **Native Hindi Legal Document Ingestion & Comprehension:** First-class processing of Devanagari Hindi legal documents—including Hindi FIRs (प्राथमिकी), Charge Sheets (आरोप पत्र), Bail Petitions (जमानत याचिका), District Court Orders, and Pleadings.
  - **Cross-Lingual Extraction & Querying:** Automatic extraction of legal entities, provisions, and timeline events from Hindi texts, allowing users to analyze or chat about Hindi case files in either Hindi or English.
- **Comprehensive Indian Legal Corpus:** Unified access and knowledge-graph indexing for:
  - Constitution of India (Articles, Amendments, Schedules)
  - New Criminal Laws (BNS 2023, BNSS 2023, BSA 2023) with bi-directional IPC, CrPC, and Evidence Act cross-walk mapping
  - Civil & Personal Laws (CPC, Hindu Law, Muslim Personal Law, Special Marriage Act, UCC provisions)
  - Multi-tier case law (Supreme Court, High Courts, Sessions/District precedents) and legal academic research papers.
- **Multimodal Case Intake & Analysis:** Support case filing via file upload (PDF/scanned text/OCR), camera snapshot capture, or direct text input; automatically extract legal NER, classify document type, predict relevant articles/sections, and construct the chronological timeline.
- **Adversarial Courtroom Simulator:**
  - 3 Difficulty Tiers: District Court (Beginner), High Court (Intermediate), Supreme Court Constitutional Bench (Advanced).
  - Flexible Roles: Petitioner Counsel vs. Respondent Counsel.
  - Multi-Agent Dynamics: Autonomous AI Judge, Opposing Counsel, and Witness agents.
  - Comprehensive Verdict & Scorecard: Delivery of final oral & written judgment, scoring across 6 advocacy criteria, and actionable tactical improvement suggestions.
- **Legal Document Drafting Studio:** Template-driven drafts for Bail Applications, Legal Notices, Written Statements, Writ Petitions, and Affidavits adhering to Indian court formats.
- **Hearing Calendar & Reminders:** Next-hearing date tracking with badge alerts and downloadable `.ics` / calendar sync.
- **Hybrid Puter.js Integration:** Zero-configuration instant live browser preview, free multi-model Puter AI fallback (`puter.ai.chat`), free Puter cloud hosting (`*.puter.site`), and local FastAPI + PostgreSQL fallback.

### Non-Goals
- Replacing licensed human legal counsel or offering direct binding consumer legal representation.
- Training proprietary LLM weights from scratch (system uses structured prompt engineering, deterministic parsers, and hybrid RAG retrieval).

### Anti-Goals
- **Hallucinated Citations:** Generating fake citations or non-existent Supreme Court volumes. The system must verify all citations against real statutory/judgment registries or flag them as unverified.
- **Opaque Legal Advice:** The system must never present AI answers without provenance, document chunk references, or verifiable statutory sources.
- **Over-engineered Lock-in:** The frontend must work smoothly whether running against a live local FastAPI backend or running standalone in the browser via Puter.js.

---

## 4. Architectural Approaches & Selection

### Approach A: Pure Server-Dependent (FastAPI + Local PostgreSQL/Neo4j/Qdrant + React)
- Heavy requirements: User must have local PostgreSQL, Redis, Neo4j, and paid LLM API keys running.
- Impossible for instant zero-friction browser demo by students.

### Approach B: Hybrid Resilient Architecture with Puter.js (Selected)
- The React application is built as a self-contained client package that works in dual mode:
  1. **Connected Mode:** When FastAPI (`http://localhost:8000`) is live, all requests route to PostgreSQL, Neo4j, Qdrant, and local Python agents.
  2. **Standalone / Puter.js Mode:** When backend services are offline or the app is opened on `*.puter.site`, the frontend automatically uses Puter.js for free AI execution (`puter.ai.chat` with Claude/GPT/Gemini), Puter FS/KV for case storage, and in-memory knowledge-graph traversal.
- **Why Selected:** Delivers the maximum enterprise capability when connected, while remaining 100% free, accessible, and functional anywhere with zero setup.

### Approach C: Pure Client-Side SPA (Puter.js Only)
- Completely serverless, but completely discards existing Python backend agents and pipelines.

---

## 5. Detailed System Architecture & Modules

```mermaid
flowchart TD
    User["Advocate / Law Student (Web Browser)"] --> UI["Bilingual React 19 Frontend (English / हिन्दी)"]
    
    subgraph ClientAdapter["Hybrid Execution Adapter (frontend/src/services/hybridAdapter.ts)"]
        UI --> Dispatcher{"Backend Available?"}
        Dispatcher -->|Yes| LocalAPI["FastAPI Backend (Port 8000)"]
        Dispatcher -->|No / Standalone Preview| PuterSDK["Puter.js SDK (Free Cloud / AI)"]
    end

    subgraph BackendServices["FastAPI Enterprise Backend"]
        LocalAPI --> AuthEngine["Argon2id + JWT + CSRF Security Engine"]
        LocalAPI --> AgentRegistry["Multi-Agent Orchestrator (Judge, Counsel, NER, Classifier)"]
        LocalAPI --> FusionRAG["Dual-Engine Legal Research & Kanoon / India Code Connectors"]
        LocalAPI --> Neo4jKG["Neo4j Knowledge Graph (Precedent Bridge)"]
        LocalAPI --> PGDB[("PostgreSQL Durable Storage")]
    end

    subgraph PuterCloud["Puter.js Free Cloud Services"]
        PuterSDK --> PuterAI["Free Puter AI (Claude 3.5 / GPT-4o / Gemini)"]
        PuterSDK --> PuterKV[("Puter Cloud KV & File Storage")]
        PuterSDK --> PuterHost["Free *.puter.site Live Hosting"]
    end
```

### Module 1: App Shell, Authentication & Bilingual Core
- **Bilingual Interface:** Global language context supporting English and Hindi (`हिन्दी`). Topbar toggle updates all typography, navigation labels, badges, forms, and instructions.
- **Authentication Engine:**
  - Password auth with Argon2id hashing and dummy constant-time verification.
  - JWT Access Token (in-memory) + HTTP-only CSRF-protected Refresh Cookie.
  - Google / Firebase OAuth bridge with auto-provisioning.
  - Native Puter Auth (`puter.auth.signIn()`) for 1-click zero-config authentication in preview mode.

### Module 2: Indian Legal Corpus & Cross-Statute Provision Engine
- **Statutory Cross-Walk Mapping Engine:** Deterministic mapping linking historical criminal statutes to 2023 enacted acts:
  - Indian Penal Code (IPC) ↔ Bharatiya Nyaya Sanhita (BNS) (e.g., IPC §302 ↔ BNS §103(1), IPC §420 ↔ BNS §318(4))
  - Code of Criminal Procedure (CrPC) ↔ Bharatiya Nagarik Suraksha Sanhita (BNSS) (e.g., CrPC §438 ↔ BNSS §482)
  - Indian Evidence Act (IEA) ↔ Bharatiya Sakshya Adhiniyam (BSA)
- **Constitutional & Civil Law Corpus:**
  - Constitution of India (Articles 1–395, Fundamental Rights, Writs, Directive Principles)
  - Civil Procedure Code (CPC), Hindu Marriage/Succession Acts, Muslim Personal Law, Special Marriage Act, and Uniform Civil Code (UCC) framework.
- **Multi-Tier Court Case Laws & Research Papers:**
  - Supreme Court landmark rulings (Kesavananda Bharati, Maneka Gandhi, Navtej Johar, Puttaswamy).
  - High Courts and District/Sessions rulings with ratio decidendi and bench composition.

### Module 3: Search Engine & Bilingual Knowledge Graph Explorer
- **Hybrid Search Engine:** Combines keyword search (acts, section numbers, citations) with semantic vector search.
- **Knowledge Graph Visualization:**
  - Interactive canvas (Cytoscape / Canvas) representing interconnected nodes: `(:Case)`, `(:Statute)`, `(:Section)`, `(:LandmarkPrecedent)`, `(:Judge)`, `(:Court)`.
  - Relationship edges: `[:CITES]`, `[:INVOKES_SECTION]`, `[:SUPERSEDES]`, `[:SIMILAR_TO]`.
  - Filterable by court tier, statute, and bilingual search queries.

### Module 4: Case Intake, Bilingual Legal NER, Classification & Auto-Timeline
- **Flexible Filing Channels:**
  1. PDF file drag-and-drop / upload (English and Hindi Devanagari documents).
  2. Camera capture with OCR normalization (supporting Devanagari script).
  3. Raw text paste / direct case filing wizard (accepting English, Hindi, and mixed Hinglish legal drafts).
- **Hindi & English Legal Document Comprehension:**
  - Ingests Hindi legal documents: FIRs (प्राथमिकी), Police Station records (थाना), Charge Sheets (आरोप पत्र), Bail Petitions (जमानत याचिका), Witness statements (गवाह बयान), and Subordinate Court Orders.
  - Normalizes Hindi legal jargon (e.g. `वादी`, `प्रतिवादी`, `अभिलेख`, `सत्र न्यायालय`, `आपराधिक प्रक्रिया संहिता`, `भारतीय न्याय संहिता`).
- **Deterministic & ML Legal NER (Pehchaan):** Identifies Petitioners, Respondents, Judges, Advocates, Sections, Acts, Dates, Police Stations, and Citations across both English and Hindi text.
- **Document Classification (Varg):** Classifies documents into Petition, FIR, Charge Sheet, Written Statement, Bail Application, Order, or Judgment in both languages.
- **Automated Procedural Timeline:** Parses factual narrative (English or Hindi) and extracts chronological milestones (Incident Date, FIR Date, Arrest Date, Charge Sheet, First Hearing, Interim Order, Next Hearing).

### Module 5: Secure Private Case Chat & Research Assistant
- **Private Case Chat:** Scoped strictly to the selected case dossier with 3-tier workspace security (`PRIVATE`, `RESTRICTED`, `PUBLIC`).
- **Cross-Lingual Comprehension:** Enables seamless queries across languages—advocates can ask questions in English regarding a Hindi FIR or charge sheet, or query in Hindi about an English Supreme Court judgment, receiving answers with accurate citations and translated evidence snippets.
- **Research Fusion:** Automatically cross-references external Indian Kanoon and India Code sources, generating verified citations and statutory context with exact section summaries.

### Module 6: Courtroom Simulator (3 Tiers, Multi-Agent & Judgment)
- **3 Difficulty Tiers:**
  1. **District & Sessions Court (Beginner):** Focus on basic procedural compliance, FIR facts, statutory ingredients, bail parameters. Moderate objection frequency.
  2. **High Court (Intermediate):** Focus on statutory interpretation, procedural irregularity, admissibility, appellate precedents. Rigorous bench questioning.
  3. **Supreme Court Constitutional Bench (Advanced):** Focus on constitutional validity, fundamental rights (Articles 14, 19, 21), doctrine of proportionality, overruling earlier precedents. Probing judicial interruptions.
- **Roles:** User selects Petitioner Counsel or Respondent Counsel.
- **Multi-Agent Simulation:**
  - AI Judge: Intervenes with judicial questions, maintains courtroom decorum, and delivers judgment.
  - Opposing Counsel: Raises objections ("Irrelevant", "Hearsay", "Misleading statutory citation"), presents counter-arguments.
  - Witness (where applicable): Responds to examination-in-chief and cross-examination.
- **Comprehensive Post-Trial Judgment & Scorecard:**
  - Formal Written Judgment & Order signed by the Bench.
  - Advocacy Scorecard (Scores out of 100):
    1. Statutory Precision & Section Applicability
    2. Citation & Precedent Accuracy
    3. Factual Command & Evidence Handling
    4. Argument Structure & Logic
    5. Responsiveness to Judicial Questions
    6. Courtroom Demeanor & Etiquette
  - Tactical Recommendations: Specific tips on which sections or precedents could have strengthened the argument.

### Module 7: Legal Document Drafting & Hearing Calendar Reminders
- **Legal Drafting Studio:** Instant generation of formal legal pleadings formatted according to Indian Court standards:
  - Regular & Anticipatory Bail Application (BNSS §480 / §482)
  - Legal Demand Notice (NI Act §138 / Civil)
  - Written Statement & Reply
  - Writ Petition under Article 226 / 32
  - Standard Legal Affidavit
- **Hearing Calendar Reminders:**
  - Dashboard calendar view displaying upcoming court hearings.
  - Visual status badges (Today, Overdue, Upcoming in X days).
  - One-click `.ics` download / Google Calendar sync.

### Module 8: Performance Dashboard & Puter Live Preview
- **Student & Advocate Analytics:**
  - Simulation track record (Hearings completed, average score, win/order favorable rate).
  - Weakness radar (e.g., citation recall vs. factual argument).
  - Historical progress over time across difficulty tiers.
- **Puter.js Live Preview:**
  - Single-file automated distribution script (`scripts/deploy_puter.js` or `npm run preview`).
  - Seamless instant live preview on Puter with free AI fallback.

---

## 6. Resolved Architectural Decisions (Builder Check Review)

Following the architectural review, the following implementation choices are locked in adherence to the Ponytail simplicity principles:

1. **Puter.js Standalone Mode Scope (Lightweight Zero-Cost Preview):**
   - Standalone mode runs as a lightweight, agile client preview. Case analysis, drafting, and courtroom turns in preview mode utilize `puter.ai.chat` (Claude/GPT-4o/Gemini) over a bundled pre-seeded static corpus (landmark Supreme Court decisions, BNS/BNSS/BSA cross-walk table, and Constitution articles).
   - Heavy 50MB+ browser WASM vector engines and Tesseract WASM are avoided in favor of clean native browser APIs and zero-shot prompt completion. Live external scraper connectors and PostgreSQL storage run in Connected Mode via FastAPI.

2. **Courtroom Simulation Execution Protocol (Turn-Based Adversarial Pipeline):**
   - Implemented as a structured, sequential turn-based pipeline matching `backend/api/courtroom.py`:
     - *Turn Sequence:* User Submission → Opposing Counsel Counter/Objection → AI Judge Interlocutory Question / ruling → Next Turn → Final Trial Verdict & Scorecard.
   - Eliminates fragile real-time audio socket collisions while delivering a sharp, focused moot court experience.

3. **Data Persistence & Isolation:**
   - Connected Mode (PostgreSQL) and Standalone Preview Mode (Puter KV/FS) are independent storage silos. No fragile distributed sync protocol or CRDT layer is needed. When running on Puter.site, cases and drafts are stored in the user's free Puter cloud drive.

4. **Bilingual Strategy (Authoritative English with Deterministic Devanagari Bridge):**
   - Precedents and statutory indices use authoritative English canonical citations paired with a deterministic bilingual legal terminology dictionary (e.g. `धारा 302` ↔ `Section 302 IPC / Section 103 BNS`, `जमानत` ↔ `Bail`, `याचिकाकर्ता` ↔ `Petitioner`) and multilingual LLM translation for Hindi Devanagari generation.

5. **Advocacy Modality:**
   - Clean interactive text dialogue transcript with courtroom sound cues (gavel strike) and optional browser-native Web Speech API speech-to-text dictation.

---

## 7. What is Left to the Builder

- Exact prompt templates for the 3 Courtroom Judge personas (District, High Court, Supreme Court).
- Pre-seeded local static dataset for immediate offline preview (Top 50 landmark Supreme Court cases, BNS/BNSS/BSA section mapping table, Constitution articles).
- CSS animations and gavel sound effect integration for courtroom immersion.
- Standalone HTML preview script enabling immediate one-click testing in browser.

