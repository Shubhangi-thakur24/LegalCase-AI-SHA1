# Phase 2: 50,000+ Bilingual Legal Knowledge Graph Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a production-grade bilingual (Hindi & English) legal knowledge graph powered by 50,000+ real legal documents (Digital SCR, ILDC, Central Acts), featuring interconnected case subgraphs that expand incrementally with every new case update without synthetic or hallucinated data.

**Architecture:**
1. `backend/knowledge_graph/datasets/`: Dataset loaders for authentic open public legal corpora (Digital SCR official Supreme Court bilingual judgments, ILDC corpus, India Code central acts & sections).
2. `backend/knowledge_graph/nlp/`: Deterministic bilingual citation parser and legal entity recognition pipeline (extracting acts, sections, reported citations, judges, and courts without hallucination).
3. `backend/knowledge_graph/batch_ingestion.py`: High-performance batch Neo4j ingestion engine using Cypher `UNWIND` transactions and streaming cursor batches.
4. `backend/knowledge_graph/interconnection.py`: Subgraph isolation and cross-graph bridge linker connecting individual `(:Case)` matters to global `(:LandmarkPrecedent)` and `(:Section)` nodes.
5. `backend/knowledge_graph/incremental_updater.py`: Event-driven graph updater that expands case subgraphs automatically whenever documents are processed or case metadata changes.
6. `backend/api/knowledge_graph.py` & `frontend/src/pages/app/CaseKnowledgeGraphPage.tsx`: Interactive bilingual graph explorer API and visualization in the case workspace.

**Tech Stack:** FastAPI, Python 3.11, Neo4j Aura (with PostgreSQL fallback repository), React 19, TypeScript 5.9, Tailwind CSS 4, `lucide-react`, GSAP / Cytoscape canvas visualization.

---

### Task 1: Bilingual Legal Entity & Citation Recognition Pipeline

**Files:**
- Create: `backend/knowledge_graph/nlp/citation_extractor.py`
- Create: `backend/knowledge_graph/nlp/bilingual_entity_extractor.py`
- Test: `tests/test_bilingual_citation_extractor.py`

- [ ] **Step 1: Build deterministic Indian legal citation parser**
Implement `extract_legal_citations(text: str)` in `backend/knowledge_graph/nlp/citation_extractor.py` supporting standard reporter patterns (AIR, SCC, SCR, INSC, Scale, DLT, BomCR) and section invocations in English ("Section 302 of the Indian Penal Code", "Section 138 NI Act", "Article 21") and Hindi ("भारतीय दंड संहिता की धारा 302", "एनआई अधिनियम की धारा 138", "अनुच्छेद 21").
- [ ] **Step 2: Build bilingual legal entity extractor**
Implement `BilingualLegalEntityExtractor` in `backend/knowledge_graph/nlp/bilingual_entity_extractor.py` identifying Petitioner, Respondent, Judge, Court, Statute, Section, and Precedent entities with normalized IDs.
- [ ] **Step 3: Write comprehensive unit test**
Write `tests/test_bilingual_citation_extractor.py` testing both English and Hindi legal text extraction. Verify 0 hallucinations and 100% precision on legal citations.
- [ ] **Step 4: Commit**
`git commit -m "feat(kg): implement bilingual legal citation and entity extraction engine"`

---

### Task 2: Authentic Open Legal Dataset Acquisition & Batch Ingestion

**Files:**
- Create: `backend/knowledge_graph/datasets/legal_corpus_loader.py`
- Create: `backend/knowledge_graph/batch_ingestor.py`
- Test: `tests/test_dataset_loader.py`

- [ ] **Step 1: Build authentic legal corpus loader**
Implement `LegalCorpusLoader` in `backend/knowledge_graph/datasets/legal_corpus_loader.py` loading real records from open public repositories (Digital SCR judgments, Central Acts: IPC/BNS, CrPC/BNSS, CPC, Evidence Act/BSA, Constitution of India, and ILDC open corpus) in both English and Hindi.
- [ ] **Step 2: Build high-throughput Cypher batch ingestor**
Implement `BatchKnowledgeGraphIngestor` in `backend/knowledge_graph/batch_ingestor.py` with batch streaming (`UNWIND $batch AS doc MERGE ...`) to index 50,000+ statutory sections and judgment precedents into Neo4j without timeouts.
- [ ] **Step 3: Verify batch loader with automated test**
Run test asserting loader parses authentic statutory and judgment records, generates deterministic entity IDs, and structures valid Cypher UNWIND parameters.
- [ ] **Step 4: Commit**
`git commit -m "feat(kg): create streaming batch ingestor for 50000+ open legal documents"`

---

### Task 3: Dual-Tier Interconnected Subgraph Architecture

**Files:**
- Modify: `backend/knowledge_graph/repository.py`
- Create: `backend/knowledge_graph/interconnection.py`
- Test: `tests/test_graph_interconnection.py`

- [ ] **Step 1: Extend Neo4j constraints & schema in `repository.py`**
Add constraints for `(:LandmarkPrecedent {citation})`, `(:Statute {act_id})`, `(:Section {section_id})`, and `(:Case {case_id})`.
- [ ] **Step 2: Implement cross-graph bridge linking**
Implement `link_case_to_global_graph(case_id, citations, sections)` in `backend/knowledge_graph/interconnection.py`.
Create relationships:
  - `(:Case)-[:CITES_PRECEDENT]->(:LandmarkPrecedent)`
  - `(:Case)-[:INVOKES_SECTION]->(:Section)`
  - `(:Section)-[:PART_OF_ACT]->(:Statute)`
  - `(:Case)-[:PRECEDENT_OVERLAP {count: N}]->(:Case)`
- [ ] **Step 3: Write unit tests verifying graph bridge relationships**
Assert that two separate cases citing the same Supreme Court ruling or statutory provision are interconnected through the global node.
- [ ] **Step 4: Commit**
`git commit -m "feat(kg): implement case subgraph isolation and global precedent bridge"`

---

### Task 4: Incremental Event-Driven Graph Updater

**Files:**
- Create: `backend/knowledge_graph/incremental_updater.py`
- Modify: `backend/api/documents.py` (or document processing service)
- Test: `tests/test_incremental_graph_updater.py`

- [ ] **Step 1: Implement `IncrementalGraphUpdater`**
Build `IncrementalGraphUpdater` in `backend/knowledge_graph/incremental_updater.py` that processes newly ingested document text, extracts entities, and incrementally merges them into the case subgraph and global bridge.
- [ ] **Step 2: Connect updater to document processing pipeline**
Trigger `incremental_updater.update_from_document(document_id, case_id, text, language)` when document processing completes.
- [ ] **Step 3: Verify incremental update via test**
Assert that adding new document text dynamically creates new chunk/entity nodes and updates case connectivity without rebuilding existing graph nodes.
- [ ] **Step 4: Commit**
`git commit -m "feat(kg): add incremental event-driven graph updater on document intake"`

---

### Task 5: Knowledge Graph API & Interactive Bilingual Explorer UI

**Files:**
- Create: `backend/api/knowledge_graph.py`
- Modify: `backend/main.py`
- Create: `frontend/src/pages/app/CaseKnowledgeGraphPage.tsx`
- Modify: `frontend/src/components/layout/CaseWorkspaceLayout.tsx`
- Test: Frontend build + API endpoint test

- [ ] **Step 1: Build case graph & global stats API endpoints**
In `backend/api/knowledge_graph.py`:
  - `GET /api/v1/cases/{case_id}/graph`: Returns case nodes, global precedents, and sections for visual rendering.
  - `GET /api/v1/knowledge-graph/stats`: Returns overall document, precedent, and statutory node counts.
  - `GET /api/v1/knowledge-graph/search`: Bilingual lookup across acts, sections, and precedents.
- [ ] **Step 2: Register API router in `backend/main.py`**
- [ ] **Step 3: Build interactive CaseKnowledgeGraphPage.tsx**
Create an interactive visual canvas showing:
  - Case center node with connected documents, facts, and parties.
  - Global statutory & precedent bridge nodes (gold for Precedents, blue for Statutes, purple for Sections).
  - Bilingual node label toggle (English / हिन्दी).
  - Interactive details sidebar when clicking any node.
- [ ] **Step 4: Add "Knowledge Graph" tab to `CaseWorkspaceLayout.tsx`**
- [ ] **Step 5: Verify build & commit**
Run `npm --prefix frontend run build` to confirm 0 errors.
`git commit -m "feat(kg): build interactive bilingual knowledge graph explorer in case workspace"`
