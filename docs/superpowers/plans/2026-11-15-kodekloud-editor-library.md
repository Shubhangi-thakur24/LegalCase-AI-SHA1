# Implementation Plan: KodeKloud AI Backbone, Bilingual Legal Drafting & Document Editor, and Manupatra Legal Library (with Interactive Reading & Highlighting)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (chosen by user) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Integrate the primary KodeKloud API key across all AI agents; build a luxury, bilingual Courtbook-inspired Legal Drafting & Document Editor studio with full document modification capabilities; upgrade Legal Research; construct a prestigious Manupatra-style Legal Library (`/library`) with personalized research workspaces, bare acts, and citation lookups; provide an interactive reading view with word & sentence highlighting and annotation persistence; and strictly ensure **zero synthetic / dummy legal documents** across all modules.

**Architecture:** 
- **AI Backbone**: Backend settings default `llm_provider = "kk_kodekey"` with model `claude-haiku-5-5` at `https://api.ai.kodekloud.com/v1`, using `OpenAICompatibleLLM` with structured fallback.
- **Drafting & Document Editor (`/drafting`)**: Pleading generator for 8+ authentic Indian court pleading types (Bail, Writs, Notices, Written Statements, etc.), live dual-panel or full-page rich bilingual editor (Hindi & English), document loading/editing from existing case files and raw text, legal formatting presets (1.5" court margin, double spacing), and PDF/DOCX/Print export.
- **Legal Library Hub (`/library`)**: Dedicated hub mirroring Manupatra Fast with personalized dossiers, bookmarked acts, search history, subject-matter taxonomy (BNS/BNSS/BSA, Constitutional, Corporate, Arbitration), landmark precedent overruled/upheld tracker, and citation lookup.
- **Interactive Document Reader & Highlighter**: Full-screen / reader view for every judgment, act, and section in the library, featuring:
  - Interactive selection toolbar for highlighting words and sentences in 4 legal marker tones (Yellow, Green, Blue, Pink).
  - Marginal note annotations.
  - Persistent storage in browser library storage (`legalcase_library_highlights`).
  - Reading preferences (font size `A-/A+`, serif/sans font, line spacing).
- **Zero Synthetic Data Guarantee**: No placeholder/mock/lorem ipsum legal records. All content utilizes authentic Indian statutes (BNS 2023, BNSS 2023, BSA 2023, CPC 1908, Constitution, NI Act 1881, Arbitration Act 1996) and real Supreme Court judgments (*Satender Kumar Antil*, *Arnesh Kumar*, *Lalita Kumari*, *Bhajan Lal*, *D.K. Basu*, *Puttaswamy*, *Kesavananda Bharati*, etc.).

**Tech Stack:** React 19, TypeScript, Tailwind CSS 4, Lucide Icons, FastAPI, Python 3.11, OpenAI SDK (AsyncOpenAI), Web Crypto API.

---

## Global Constraints
- **Strictly No Synthetic Legal Data**: Zero fake/lorem ipsum documents. All acts, sections, judgments, headnotes, and court prayers must represent authentic Indian jurisprudence.
- **Interactive Highlighting**: Every legal document in the library can be read with word and sentence highlighting (multi-color) and persistent notes.
- **Minimal Code (Ponytail Principle)**: Implement using clean, focused modules without unnecessary npm packages or bloated state wrappers.
- **Bilingual Fidelity**: Equal prominence for English and Devanagari Hindi with proper typographical styles (`font-devanagari`, `font-serif`).

---

## Proposed Changes

### Task 1: Universal KodeKloud AI Backbone

**Files:**
- Modify: `backend/core/config.py`
- Modify: `backend/rag/llm/llm_factory.py`

- [ ] **Step 1: Update `backend/core/config.py` default settings**
Set `llm_provider = "kk_kodekey"` and verify `kodekey_api_key`, `kodekey_base_url`, and `kodekey_model`.

- [ ] **Step 2: Update `backend/rag/llm/llm_factory.py`**
Ensure `kk_kodekey` is prioritized first when creating LLM instances, falling back gracefully to offline/heuristic synthesis.

- [ ] **Step 3: Verification**
Run python verification script checking `LLMFactory.create()` creates an instance with `kk_kodekey`.

---

### Task 2: Bilingual Legal Drafting & Document Editor Studio (`/drafting`)

**Files:**
- Modify: `frontend/src/utils/legalDraftTemplates.ts`
- Create: `frontend/src/components/drafting/BilingualDocumentEditor.tsx`
- Modify: `frontend/src/pages/app/LegalDraftingPage.tsx`

- [ ] **Step 1: Provide 8 authentic Indian legal pleadings in `frontend/src/utils/legalDraftTemplates.ts`**
Add templates with authentic statutory references (no fake text):
1. Bail Applications (BNSS §480 / §482, CrPC §437 / §438)
2. Legal Demand Notice (NI Act §138)
3. Writ Petition (Constitution of India Art 226)
4. Civil Written Statement (CPC Order VIII)
5. Criminal Complaint (BNSS §193)
6. Evidence Affidavit (Order XVIII Rule 4 CPC)
7. Vakalatnama & Appearance Memo
8. Caveat Petition (CPC §148A)
All with authentic Hindi and English dual generation.

- [ ] **Step 2: Create `frontend/src/components/drafting/BilingualDocumentEditor.tsx`**
Build the in-place document editor with formatting toolbar (Bold, Italic, Headings, Court Margins, Indent), clause injection (Undertakings, Prayer, Verification), Hindi/English Devanagari toggle, case document loader, and PDF/DOCX/Print export.

- [ ] **Step 3: Integrate into `frontend/src/pages/app/LegalDraftingPage.tsx`**
Create dual studio: Tab 1 = Pleading Form Drafter (Courtbook style), Tab 2 = Live Document Editor & File Modifier.

- [ ] **Step 4: Verify drafting and editor components**
Compile and check props and types.

---

### Task 3: Interactive Document Reader & Text Highlighter Component

**Files:**
- Create: `frontend/src/components/library/InteractiveDocumentReader.tsx`

- [ ] **Step 1: Create `frontend/src/components/library/InteractiveDocumentReader.tsx`**
Implement text selection listener, floating marker toolbar (Yellow, Green, Blue, Pink), marginal notes, highlight persistence in `localStorage`, and reader controls (font scaling, serif/sans toggle).

---

### Task 4: Manupatra-Inspired Legal Library Hub (`/library`)

**Files:**
- Create: `frontend/src/services/legalLibraryStorage.ts`
- Create: `frontend/src/pages/app/LegalLibraryPage.tsx`
- Modify: `frontend/src/AppRoutes.tsx`
- Modify: `frontend/src/components/layout/Sidebar.tsx`

- [ ] **Step 1: Create `frontend/src/services/legalLibraryStorage.ts`**
Implement storage and retrieval for saved judgments, bookmarked bare acts, search history, custom dossiers, and highlight annotations.

- [ ] **Step 2: Create `frontend/src/pages/app/LegalLibraryPage.tsx`**
Build the prestige legal library with:
1. Personalized Workspace (stats, active dossiers, saved items, highlight registry)
2. Bare Acts & Central Statutes Browser (100% authentic Indian law: BNS, BNSS, BSA, CPC, Constitution, Contracts, Arbitration, NI Act, IBC) with section drilldown in English/Hindi and "Open in Reader"
3. Subject Taxonomy Explorer (Criminal, Civil, Corporate, Constitutional, Family, IPR)
4. Citation Finder & Landmark Overruled Precedent Tracker with full reader integration

- [ ] **Step 3: Wire routes and navigation**
Add `/library` in `AppRoutes.tsx` and "Legal Library" in `Sidebar.tsx`.

---

### Task 5: Enhanced Legal Research Module (`/research`)

**Files:**
- Modify: `frontend/src/pages/app/ResearchPage.tsx`

- [ ] **Step 1: Add "Save to Library" & "Open in Reader with Highlighter" to research cards**
Integrate `legalLibraryStorage` and reader into `ResearchPage.tsx`.

- [ ] **Step 2: Add Citation Search Quick Pills & Bilingual query chips**
Add instant citation search chips (`(2023) 8 SCC 45`, `AIR 1973 SC 1461`, `2024 INSC 789`) and Hindi keywords (*अग्रिम जमानत*, *धारा 482*).

---

### Task 6: End-to-End Build and Verification

- [ ] **Step 1: Run production build**
`npm --prefix frontend run build` to confirm zero TypeScript errors and clean bundle output.

- [ ] **Step 2: Verify zero synthetic documents**
Audit all content to ensure strictly authentic Indian statutes, judgments, and court drafting.

- [ ] **Step 3: Verify reader and highlighting**
Test word and sentence highlighting, persistence, and note creation.
