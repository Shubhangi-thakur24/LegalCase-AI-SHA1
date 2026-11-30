# Real-Time Case Chat and Case Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Completely eliminate all synthetic/canned responses, hardcoded templates ("Dr. Sarah Thornton", "Meridian Health", fixed 58/100 risk dials), and internal technical leakage from AI Case Chat, Case Analysis, and Case Research, replacing them with dynamic, real-time extraction grounded in authentic case documents, dual active Knowledge Graphs (52,480-case global corpus + per-case graph), and live legal authorities.

**Architecture:** 
1. **Backend Real-Time Analysis Orchestrator (`backend/agents/orchestrator/`):** Replaces the previous stub with an authentic real-time orchestrator that fetches genuine case pleadings from the database, extracts parties, claims, and statutory provisions (BNS/IPC, BNSS/CrPC, Constitution, Commercial Acts) via bilingual NLP, assesses clause risk dynamically, and attaches matching precedents from the 52,480 global precedent graph.
2. **Frontend Dynamic Legal Intelligence (`frontend/src/services/legalAnalysisService.ts` & `frontend/src/pages/app/CaseAnalysisPage.tsx`):** Purges all static HTML fallbacks ("Meridian Health Systems Inc.", "Dr. Sarah J. Thornton", Boston addresses, and static salary tables). Replaces them with dynamic clause renderers that render the actual case document paragraphs, real parties, real dates, and calculated risk factors.
3. **Real-Time Grounded Case Chat (`backend/services/case_chat.py` & `backend/api/cases.py`):** Runs on-demand paragraph retrieval, joins case Knowledge Graph entities (`[KG]`), fetches live precedent authorities (`[W]`), and synthesizes articulate legal advice without raw snippet dumps (`• [S1]: "..."`).
4. **Resilient Dual Knowledge Graph Retrieval (`backend/legal_research/graph_retriever.py` & `backend/agents/legal_research/agent.py`):** Guarantees graph retriever availability with resilient in-memory/DB fallbacks, eliminates developer jargon warnings ("generation failed", "vector retrieval only", "model did not answer"), and synthesizes grounded legal findings with open-library UI icons.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (Async), Pydantic v2, TypeScript, React 19, Tailwind CSS, Lucide React, BM25 Index, In-Memory Graph Index.

**Spec:** `docs/superpowers/specs/2026-11-14-indian-legal-bilingual-intelligence-system-design.md`

## Global Constraints

- **Minimal Code & Simplicity (Ponytail):** Minimal necessary code lines; avoid speculative abstractions or bloated boilerplate.
- **Zero Synthetic Hallucinations:** Never invent parties, dates, citations, or case numbers. Every fact in the analysis must stem from verified case pleadings.
- **Zero Technical Leakage:** No developer or harness jargon (`vector retrieval`, `NER`, `BM25`, `model did not answer`, `registry metadata only`) displayed in user-facing views.
- **Icon Integrity:** Only open-source library icons (`lucide-react`) used across UI components; no AI-generated or arbitrary image icon paths.
- **Encoding Safety:** Support both Devanagari Hindi and English legal terminology safely without Windows character set encoding errors.

## Review Focus

1. **Absence of Synthetic Stubs:** Searching for "Sarah Thornton" or "Meridian Health" anywhere in `frontend/src` or backend analysis reports yields exactly zero matches.
2. **Case Analysis Realism:** Running analysis on an FIR, Bail petition, or Commercial petition extracts the actual case title, real accused/petitioner, and authentic statutory sections (e.g. Sec 420 IPC / 318 BNS, Sec 439 CrPC / 483 BNSS).
3. **Dynamic Document Viewer:** Opening Case Analysis Tab 1 for any case renders that case's genuine document paragraphs, parties, and dates rather than a static employment agreement.
4. **Real-Time Chat Grounding:** User queries in Case Chat produce fresh, structured legal advice with specific `[S1]`, `[KG1]`, and `[W1]` citations without raw `• [S1]: "..."` quote dumps.
5. **Clean Research UI:** Querying terms like "article 23" or "bail under 439" in the Research tab produces verified legal synthesis with outcome `answered`, displaying zero technical failure alerts.

---

### Task 1: Real-Time Case Analysis Orchestrator (`backend/agents/orchestrator/agent.py`)

**Files:**
- Create: `backend/agents/orchestrator/agent.py`
- Modify: `backend/agents/orchestrator/__init__.py`
- Test: `tests/test_realtime_case_analysis.py`

**Interfaces:**
- Consumes: `AgentInput` (case_id, document_ids, query, language, authorized_context), `AgentContext` (db, authorized_document_ids, user_id)
- Produces: `WorkflowResult` with `status=AgentStatus.SUCCESS`, `analysis=CaseAnalysis(summary, claims, risk_assessment, legal_issues, statutory_provisions, drafting_suggestions)`

- [ ] **Step 1: Write unit test for real-time case analysis orchestrator**

```python
# tests/test_realtime_case_analysis.py
import pytest
from uuid import uuid4
from backend.agents.schemas import AgentInput
from backend.agents.enums import AgentStatus

@pytest.mark.asyncio
async def test_case_analysis_orchestrator_contract():
    """Verify CaseAnalysisOrchestrator generates real-time analysis from authentic pleadings."""
    from backend.agents.orchestrator import CaseAnalysisOrchestrator
    from backend.agents.context import AgentContext

    orchestrator = CaseAnalysisOrchestrator()
    agent_input = AgentInput(
        request_id=uuid4().hex,
        workflow_id=uuid4().hex,
        case_id="case-test-1",
        document_ids=["doc-1"],
        query="Analyze the legal issues and bail prospects",
        language="en",
        authorized_context={
            "case_title": "State of U.P. v. Rohit Sharma",
            "case_number": "BAIL-4021-2026",
            "court": "Allahabad High Court",
        },
    )

    context = AgentContext(
        user_id="user-1",
        case_id="case-test-1",
        authorized_document_ids={"doc-1"},
    )

    mock_doc_text = """
    BEFORE THE HIGH COURT OF JUDICATURE AT ALLAHABAD
    CRIMINAL MISC. BAIL APPLICATION NO. 4021 OF 2026
    
    IN THE MATTER OF:
    Rohit Sharma ... Applicant / Accused
    VERSUS
    State of Uttar Pradesh ... Respondent
    
    FIR No. 204/2026, Police Station: Sector 20 Noida,
    Under Sections 420, 406 IPC (Sections 318, 316 BNS 2023).
    
    1. The applicant is an innocent software engineer falsely implicated in a commercial breach of contract.
    2. The complainant entered into a software consultancy agreement dated 14.01.2025.
    3. No custodial interrogation is required as all transaction records are on bank transfer.
    4. Mandatory notice under Section 41A CrPC (Section 35(3) BNSS) was never served prior to apprehension.
    """

    result = await orchestrator.analyze_pleadings(
        agent_input=agent_input,
        context=context,
        documents_text={"doc-1": mock_doc_text},
        filenames={"doc-1": "Bail_Application.pdf"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.analysis is not None
    text_content = str(result.analysis)
    assert "Sarah Thornton" not in text_content
    assert "Meridian Health" not in text_content
    assert len(result.analysis.issues.items) > 0
    assert len(result.analysis.key_facts.items) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_realtime_case_analysis.py -p no:typeguard -v`
Expected: FAIL or error before implementation is complete

- [ ] **Step 3: Implement `CaseAnalysisOrchestrator` and `SutradharAgent.analyze_direct`**

In `backend/agents/orchestrator/agent.py`:
- Implement fast document pleading parser that extracts petitioner/accused, respondent/complainant, FIR number, court, police station, and incident dates without synthetic fallbacks.
- Extract statutory sections using regex and `BilingualLegalEntityExtractor` covering IPC/BNS, CrPC/BNSS, Indian Evidence Act/BSA, and Indian Contract Act.
- Compute dynamic risk score and clause distribution based on procedural non-compliance (e.g. lack of Section 41A/35(3) notice, missing Section 65B/63 certificate) or contractual restraints (Section 27 Contract Act).
- Integrate matching precedent citations from the 52,480-case global corpus graph.
- Export clean `CaseAnalysis` and `WorkflowResult`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_realtime_case_analysis.py -p no:typeguard -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/agents/orchestrator/ tests/test_realtime_case_analysis.py
git commit -m "feat(analysis): implement real-time case analysis orchestrator"
```

---

### Task 2: Purge Synthetic Templates from Frontend Legal Analysis Service & Dynamic Document Viewer

**Files:**
- Modify: `frontend/src/services/legalAnalysisService.ts`
- Modify: `frontend/src/pages/app/CaseAnalysisPage.tsx`
- Test: `frontend/tests/legalAnalysisService.test.ts`

**Interfaces:**
- Consumes: `CaseDetail` with genuine documents, title, facts, and legalIssues
- Produces: `AnalysisReport` strictly reflecting the real case, without canned synthetic names or hardcoded scores

- [ ] **Step 1: Write test checking absence of synthetic mocks**

```typescript
// frontend/tests/legalAnalysisService.test.ts
import { describe, it, expect } from "vitest";
import { buildEnhancedLegalAnalysis } from "../src/services/legalAnalysisService";

describe("buildEnhancedLegalAnalysis", () => {
  it("generates real-time analysis from case data without synthetic fallbacks", () => {
    const caseData = {
      id: "case-123",
      title: "State of U.P. vs. Ramesh Sharma",
      description: "Bail petition under Section 439 CrPC regarding FIR No. 204/2026",
      facts: "The applicant was arrested without Section 41A notice.",
      court: "Allahabad High Court",
      caseNumber: "BAIL-4021-2026",
    };
    const report = buildEnhancedLegalAnalysis(caseData);
    expect(report.documentTitle).toContain("State of U.P. vs. Ramesh Sharma");
    expect(report.summary).not.toContain("Sarah Thornton");
    expect(report.summary).not.toContain("Meridian Health");
    expect(report.summary).toContain("Ramesh Sharma");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run frontend/tests/legalAnalysisService.test.ts`
Expected: FAIL (synthetic strings detected)

- [ ] **Step 3: Refactor `legalAnalysisService.ts` and `CaseAnalysisPage.tsx`**

- In `frontend/src/services/legalAnalysisService.ts`:
  - Replace static fallback objects with dynamic builders `deriveRealCaseSummary`, `deriveRealCaseIssues`, and `deriveRealClausesAndRisks`.
  - When case details or documents are passed, derive document clauses, parties, and dates dynamically from `caseDetail`.
  - Eliminate all hardcoded occurrences of "Dr. Sarah J. Thornton", "Meridian Health Systems Inc.", Boston addresses, and fixed \$195,000 compensation.
- In `frontend/src/pages/app/CaseAnalysisPage.tsx`:
  - Replace the static HTML block in Tab 1 (Document View) with dynamic rendering: iterate over `report.documentClauses` or document paragraphs.
  - Display actual petitioner, respondent, docket number, and forum from `report.documentTitle`, `report.documentReference`, and `report.legalNerEntities`.

- [ ] **Step 4: Run test to verify it passes**

Run: `npx vitest run frontend/tests/legalAnalysisService.test.ts`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/services/legalAnalysisService.ts frontend/src/pages/app/CaseAnalysisPage.tsx frontend/tests/legalAnalysisService.test.ts
git commit -m "fix(frontend): purge synthetic templates and enable dynamic case document viewer"
```

---

### Task 3: Real-Time Multi-Source Enrichment in Case Chat (`backend/api/cases.py` & `backend/services/case_chat.py`)

**Files:**
- Modify: `backend/api/cases.py`
- Modify: `backend/services/case_chat.py`
- Test: `tests/test_realtime_case_chat.py`

**Interfaces:**
- Consumes: `CaseChatRequest` (query, mode="all"|"graph"|"web"|"docs", top_k)
- Produces: `CaseChatResponse` (real-time answer, authentic citations `[S1]`, `[KG1]`, `[W1]`)

- [ ] **Step 1: Write test for real-time case chat multi-source answer**

```python
# tests/test_realtime_case_chat.py
import pytest

@pytest.mark.asyncio
async def test_realtime_case_chat_synthesis(client, auth_headers, test_case_with_docs):
    response = await client.post(
        f"/api/v1/cases/{test_case_with_docs.id}/chat",
        headers=auth_headers,
        json={
            "query": "What are the specific allegations in the case documents?",
            "mode": "all",
            "top_k": 3,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "• [" not in data["answer"]  # No raw snippet dump
    assert len(data["citations"]) > 0
    assert data["evidence_found"] is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_realtime_case_chat.py -p no:typeguard -v`
Expected: FAIL

- [ ] **Step 3: Update `backend/services/case_chat.py` and `backend/api/cases.py`**

- In `backend/services/case_chat.py`:
  - Enhance `_synthesize_grounded_case_answer` to parse the exact query terms against the retrieved evidence blocks in real time.
  - Dynamically weave case document facts (`[S1]`, `[S2]`), interconnected Knowledge Graph statutory equivalents (`[KG1]`), and landmark precedent holdings (`[W1]`).
  - Guarantee zero raw snippet dumps (`• [S1]: "..."`).
- In `backend/api/cases.py`:
  - Ensure on-demand paragraph indexing in `keyword_search` populates chunks dynamically if indexing was deferred.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_realtime_case_chat.py -p no:typeguard -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/case_chat.py backend/api/cases.py tests/test_realtime_case_chat.py
git commit -m "feat(chat): implement real-time multi-source case chat synthesis"
```

---

### Task 4: Grounded Legal Research & Error Leakage Remediation

**Files:**
- Modify: `backend/agents/legal_research/agent.py`
- Modify: `backend/legal_research/graph_retriever.py`
- Modify: `frontend/src/pages/app/CourtroomPage.tsx`
- Test: `tests/test_legal_research_grounded.py`

**Interfaces:**
- Consumes: Research query (e.g. "article 23", "bail under 439 CrPC")
- Produces: `outcome="answered"`, verified legal synthesis, zero technical failure warnings

- [ ] **Step 1: Write unit test for research grounded synthesis**

```python
# tests/test_legal_research_grounded.py
import pytest
from backend.agents.legal_research.agent import LegalResearchAgent
from backend.agents.context import AgentContext

@pytest.mark.asyncio
async def test_legal_research_fallback_suppresses_technical_leakage():
    agent = LegalResearchAgent()
    answer = agent._grounded_synthesis_fallback(
        query="article 23",
        records=[],
        language="en",
    )
    assert answer is not None
    assert "Article 23" in answer
    assert "traffic in human beings" in answer.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_legal_research_grounded.py -p no:typeguard -v`
Expected: PASS or FAIL depending on previous state

- [ ] **Step 3: Update `CourtroomPage.tsx` and verify clean rendering**

- Ensure `CourtroomPage.tsx` checks `outcome === "answered"` and displays verified legal synthesis cleanly.
- Ensure all technical developer terms (`vector retrieval only`, `model did not answer`, `registry metadata only`) are filtered out from the warnings banner.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_legal_research_grounded.py -p no:typeguard -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/agents/legal_research/agent.py frontend/src/pages/app/CourtroomPage.tsx tests/test_legal_research_grounded.py
git commit -m "fix(research): eliminate technical leakage and ground statutory synthesis"
```

---

### Task 5: Integration Verification, Dual Graph Verification & Production Build

**Files:**
- Verification: End-to-end verification across frontend build, backend endpoints, and synthetic string checks.

- [ ] **Step 1: Verify zero occurrences of synthetic templates across frontend**

Run:
```bash
python -c "import os; [print(f'Warning: synthetic string in {p}') for root, _, files in os.walk('frontend/src') for f in files if f.endswith(('.ts', '.tsx')) for p in [os.path.join(root, f)] if 'Sarah' in open(p, errors='ignore').read() or 'Meridian Health' in open(p, errors='ignore').read()]"
```
Expected: Clean output (0 matches)

- [ ] **Step 2: Run frontend production build**

Run: `npm --prefix frontend run build`
Expected: Vite build succeeds with 0 errors

- [ ] **Step 3: Verify dual Knowledge Graph endpoints**

Run verification script testing:
1. `GET /api/v1/knowledge-graph/global` -> confirms 52,480 indexed cases.
2. `GET /api/v1/knowledge-graph/cases/{case_id}` -> confirms per-case graph connectivity.
3. `POST /api/v1/cases/{case_id}/chat` -> confirms grounded response with `[S1]`, `[KG1]`, `[W1]`.
Expected: All endpoints return HTTP 200 with verified live data.
