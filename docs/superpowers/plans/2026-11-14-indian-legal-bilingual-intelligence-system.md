# Indian Legal Bilingual Intelligence System & Practice Courtroom Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a production-grade bilingual (Hindi & English) Indian legal intelligence platform featuring hybrid RAG, statutory cross-walk (IPC ↔ BNS, CrPC ↔ BNSS, IEA ↔ BSA), Hindi legal document ingestion (FIRs, charge sheets, bail petitions), an interactive 3-tier adversarial Courtroom Simulator with AI Judge verdicts, legal document drafting, hearing calendar reminders, and a free Puter.js preview deployment.

**Architecture:** Hybrid Resilient Architecture. In Connected Mode, routes through FastAPI (Argon2id, JWT, PostgreSQL, Neo4j, Qdrant). In Standalone Preview Mode (Puter.site / local offline), the frontend dynamically uses Puter.js for free multi-model AI execution (`puter.ai.chat` with Claude/GPT-4o/Gemini), Puter cloud storage, and client-side legal cross-walk data.

**Tech Stack:** React 19, TypeScript 5.9, Tailwind CSS 4, Lucide Icons, FastAPI, Python 3.11, Pydantic v2, Puter.js v2.

**Spec:** `docs/superpowers/specs/2026-11-14-indian-legal-bilingual-intelligence-system-design.md`

## Global Constraints

- **Minimal Code (Ponytail Rule):** Minimal necessary code lines, no unnecessary wrappers or heavy 50MB WASM dependencies; prefer clean standard library and browser-native APIs.
- **Zero Hallucinated Citations:** All statutory and landmark precedents must be grounded in canonical registries or explicitly marked as unverified.
- **Full Bilingual Parity:** English and native Hindi Devanagari (`हिन्दी`) must be supported across UI labels, statutory terms, legal document analysis, and courtroom dialogues.
- **Free Puter.js Compliance:** Standalone preview mode must operate 100% free with automatic model failover (`claude-3-5-sonnet` → `gemini-1.5-flash` → `gpt-4o-mini`).

## Review Focus

1. **Devanagari Hindi FIR / Document Parsing:** Non-ASCII Devanagari text must not crash entity extraction or prompt builders.
2. **Statutory Transition Accuracy:** IPC Section 302 must accurately map to BNS Section 103(1); CrPC Section 438 must accurately map to BNSS Section 482.
3. **Puter.js Offline Graceful Fallback:** When FastAPI is unreachable, the UI must smoothly transition to Puter AI without infinite loading spinners or unhandled network errors.
4. **Courtroom Difficulty Modulation:** District Court must focus on procedural/factual parameters; Supreme Court bench must aggressively question constitutional validity and proportionality.
5. **Hearing Calendar Timezone Safety:** Date handling for hearing reminders must strictly adhere to Indian Standard Time (IST / UTC+05:30).

---

### Task 1: Puter.js SDK Client & Hybrid Service Adapter

**Files:**
- Modify: `frontend/index.html`
- Create: `frontend/src/services/puter/puterClient.ts`
- Create: `frontend/src/services/hybridAdapter.ts`
- Test: `frontend/tests/test_hybrid_adapter.test.ts` (or node verification script)

- [x] **Step 1: Include Puter.js v2 SDK in `frontend/index.html`**
Add `<script src="https://js.puter.com/v2/"></script>` cleanly to `frontend/index.html`.
- [x] **Step 2: Create typed Puter client wrapper in `frontend/src/services/puter/puterClient.ts`**
Expose `getPuter()`, `isPuterAvailable()`, `callPuterAI(prompt, systemPrompt, options)`, and `signInPuter()`.
- [x] **Step 3: Build `hybridAdapter.ts`**
Implement health detection pinging `/api/v1/health` with a 1.5s timeout. If unavailable, set mode to `standalone-puter` and route AI chat, case storage, and courtroom turns through Puter AI.
- [x] **Step 4: Verify via build and automated test**
Run: `npm --prefix frontend run build` and verify clean compilation.
- [x] **Step 5: Commit**
`git commit -m "feat(puter): add puter.js client sdk and hybrid execution adapter"`

---

### Task 2: Indian Statutory Corpus & BNS/BNSS/BSA Cross-Walk Engine

**Files:**
- Create: `backend/legal_sources/statutory_crosswalk.py`
- Create: `frontend/src/utils/statutoryCrosswalk.ts`
- Test: `tests/test_statutory_crosswalk.py`

- [x] **Step 1: Write backend statutory cross-walk test**
Write `tests/test_statutory_crosswalk.py` asserting bidirectional lookups for IPC ↔ BNS, CrPC ↔ BNSS, IEA ↔ BSA, and Constitution Articles (14, 19, 21, 32, 226).
- [x] **Step 2: Implement `statutory_crosswalk.py` in backend**
Create deterministic tables and resolver functions `resolve_provision(statute, section, target_era)` and `search_statutes(query, language)`.
- [x] **Step 3: Implement matching TypeScript cross-walk in `frontend/src/utils/statutoryCrosswalk.ts`**
Provide identical offline lookup in the frontend for instantaneous preview mode.
- [x] **Step 4: Verify tests pass**
Run: `python tests/test_statutory_crosswalk.py`.
- [x] **Step 5: Commit**
`git commit -m "feat(statutes): implement bns bnss bsa statutory crosswalk engine"`

---

### Task 3: Native Hindi Legal Document Intake, NER & Classification

**Files:**
- Create: `backend/knowledge_graph/nlp/hindi_legal_processor.py`
- Create: `frontend/src/utils/hindiLegalProcessor.ts`
- Modify: `frontend/src/pages/app/CaseAnalysisPage.tsx`
- Test: `tests/test_hindi_legal_processor.py`

- [x] **Step 1: Write test for Hindi legal parsing**
Create `tests/test_hindi_legal_processor.py` with an authentic Hindi FIR snippet (धारा 302 भा.दं.सं. / धारा 103 बीएनएस, थाना, प्रार्थी, आरोपी) and assert extraction of entities and document type.
- [x] **Step 2: Implement `hindi_legal_processor.py`**
Implement regex and pattern-based extractor for Devanagari legal roles, police stations, courts, sections, and dates.
- [x] **Step 3: Implement client-side `hindiLegalProcessor.ts`**
Mirror extraction logic in TypeScript for instant client-side analysis in Puter mode.
- [x] **Step 4: Connect into `CaseAnalysisPage.tsx`**
Render extracted Hindi legal entities, predicted BNS/IPC sections, and timeline dates with clear bilingual tags.
- [x] **Step 5: Verify build & tests**
Run Python test and `npm --prefix frontend run build`.
- [x] **Step 6: Commit**
`git commit -m "feat(nlp): add native hindi legal document ner and classification engine"`

---

### Task 4: Interactive Courtroom Simulator (3 Tiers, Multi-Agent & Judgment)

**Files:**
- Modify: `frontend/src/pages/app/NewCourtroomSimulationPage.tsx`
- Modify: `frontend/src/pages/app/CourtroomPage.tsx`
- Create: `frontend/src/utils/courtroomEngine.ts`
- Test: `tests/test_courtroom_engine.py` (or frontend courtroom test)

- [x] **Step 1: Build `courtroomEngine.ts`**
Implement the 3-tier rules and personas:
- Tier 1: District & Sessions Court (Focus: FIR facts, bail, witness credibility)
- Tier 2: High Court (Focus: Appellate statutory interpretation, procedural error)
- Tier 3: Supreme Court Bench (Focus: Constitutional validity, proportionality, overruling)
- [x] **Step 2: Upgrade `NewCourtroomSimulationPage.tsx`**
Allow user to:
1. Select difficulty level (District / High Court / Supreme Court).
2. Choose position (Petitioner / Respondent Counsel).
3. Input case via: existing case selection, file upload, or raw text input.
- [x] **Step 3: Upgrade `CourtroomPage.tsx`**
Implement the turn sequence: Counsel Argument → Opposing Counsel Counter/Objection → AI Judge Question/Ruling → Final Oral & Written Verdict with Gavel audio cue and 6-criteria scorecard.
- [x] **Step 4: Verify build**
Run: `npm --prefix frontend run build`.
- [x] **Step 5: Commit**
`git commit -m "feat(courtroom): implement 3-tier adversarial courtroom simulation with judgment and feedback"`

---

### Task 5: AI Legal Document Drafting Studio & Hearing Calendar Reminders

**Files:**
- Create: `frontend/src/pages/app/LegalDraftingPage.tsx`
- Create: `frontend/src/utils/legalDraftTemplates.ts`
- Create: `frontend/src/utils/hearingCalendar.ts`
- Modify: `frontend/src/App.tsx` (route `/app/drafting`)
- Modify: `frontend/src/components/layout/Sidebar.tsx` (add Drafting and Calendar items)
- Test: `frontend/tests/test_legal_drafts.test.ts` (or build verification)

- [x] **Step 1: Create `legalDraftTemplates.ts`**
Provide formal Indian court pleading templates for:
1. Anticipatory / Regular Bail Application (BNSS §482 / §480)
2. Legal Demand Notice (NI Act §138)
3. Written Statement under Order VIII CPC
4. Writ Petition under Article 226 / Article 32
5. Formal Verification Affidavit
- [x] **Step 2: Build `LegalDraftingPage.tsx`**
Interactive bilingual drafting studio: user selects draft type, inputs case details or autofills from active case, clicks generate, and can edit/copy/export the draft as `.txt` / `.doc`.
- [x] **Step 3: Create `hearingCalendar.ts` and UI in `CaseOverviewPage.tsx`**
Generate `.ics` calendar files, calculate countdown days to next hearing, and show urgency status badges.
- [x] **Step 4: Register route in `App.tsx` and `Sidebar.tsx`**
Add Drafting Studio and Calendar navigation links.
- [x] **Step 5: Verify build**
Run: `npm --prefix frontend run build`.
- [x] **Step 6: Commit**
`git commit -m "feat(drafting): add legal document drafting studio and hearing calendar reminders"`

---

### Task 6: Practitioner / Student Performance Scorecard Dashboard

**Files:**
- Modify: `frontend/src/pages/app/CourtroomScorecardPage.tsx`
- Modify: `frontend/src/pages/app/CaseAnalyticsPage.tsx`
- Create: `frontend/src/utils/performanceMetrics.ts`

- [x] **Step 1: Create `performanceMetrics.ts`**
Calculate aggregate advocacy metrics: Overall Win/Order rate, Statutory precision index, Citation accuracy score, and Courtroom decorum rating.
- [x] **Step 2: Upgrade `CourtroomScorecardPage.tsx`**
Display visual score breakdown across all 6 advocacy dimensions, judicial verdict summary, highlighted deficiencies, and AI improvement suggestions.
- [x] **Step 3: Update `CaseAnalyticsPage.tsx`**
Present practitioner development trends across difficulty tiers.
- [x] **Step 4: Verify build**
Run: `npm --prefix frontend run build`.
- [x] **Step 5: Commit**
`git commit -m "feat(analytics): add advocate advocacy scorecard and performance progression dashboard"`

---

### Task 7: Puter.js Live Preview & Single-Page Distribution Verification

**Files:**
- Create: `scripts/preview_puter.py` (or preview script)
- Modify: `frontend/package.json`
- Test: End-to-end preview check

- [x] **Step 1: Build production singlefile bundle**
Run: `npm --prefix frontend run build` and ensure `dist/index.html` is generated cleanly.
- [x] **Step 2: Add Puter preview runner script `scripts/preview_puter.py`**
Provide a lightweight local preview server that serves `dist/` and tests Puter SDK initialization.
- [x] **Step 3: Execute comprehensive end-to-end verification**
Verify that all routes (`/app/courtroom`, `/app/cases`, `/app/drafting`, `/app/analytics`, `/app/research`) open, bilingual toggle switches to `हिन्दी`, and Puter AI adapter initializes.
- [x] **Step 4: Commit**
`git commit -m "feat(deploy): finalize puter preview integration and production singlefile bundle"`
