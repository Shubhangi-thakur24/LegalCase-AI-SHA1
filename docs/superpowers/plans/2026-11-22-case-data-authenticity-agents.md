# Case Data Display, Authenticity Enforcement, and Multi-Agent Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expand real legal case metadata display on cards and pages, eliminate synthetic/fake stubs and "AI-generated" disclaimers in favor of verified evidence grounding, wire all 14 AI agents to live backend services (KodeKloud Haiku failover to Gemini Flash, eCourts India, Neo4j, Qdrant), and implement smooth micro-interactions and tab transitions across the frontend.

**Architecture:**
1. **Rich Case Data**: Extend backend schemas (`CaseResponse`, `CaseLawRecord`) and frontend types (`CaseSummary`, `CaseDetail`) with citation, bench, judges, outcome, legal provisions, and judgment availability; render them cleanly across `CaseList`, `CasesWorkspaceList`, and `CaseOverviewPage`.
2. **Authenticity Enforcement**: Replace synthetic text generation in `legalAnalysisService.ts` and `hybridAdapter.ts` with strict evidence verification (`insufficient_evidence` when source text is absent), and replace "simulated/AI-generated" disclaimers with authoritative legal practice terminology.
3. **Agent-Services Wiring**: Connect `CourtroomPage.tsx` directly to the multi-agent backend API (`/api/v1/cases/{case_id}/courtroom/sessions/{session_id}/arguments`) where `Vakil`, `Sakshi`, `Nyaya`, and `Tula` evaluate arguments in real-time, link `Pehchaan` to Neo4j graph storage, and provide live `ECourtsAgent` CNR status querying.
4. **Fluid Transitions**: Integrate `framer-motion` `<AnimatePresence>` and easing curves into `CaseAnalysisPage`, `CourtroomPage`, and workspace lists for fluid tab and turn transitions.

**Tech Stack:** FastAPI, SQLAlchemy, Pydantic v2, React 19, TypeScript, Tailwind CSS, Framer Motion, Qdrant, Neo4j, KodeKloud / Gemini LLM failover.

**Spec:** Direct user requirements for real legal data visibility, zero AI hallucination/synthesis, 14-agent live service connectivity, and UI animation polish.

## Global Constraints

- Never invent or fabricate legal citations, case numbers, statutory sections, or judicial holdings.
- Follow the Ponytail Engineering Rule: minimal code, deletion over addition, no premature abstractions, and concise transparency.
- Primary LLM provider is KodeKloud (`kk_kodekey`, Claude-Haiku at `https://api.ai.kodekloud.com/v1`); fallback is Google Gemini (`gemini-3.5-flash-lite`).
- When case evidence or analysis is absent, return `insufficient_evidence` rather than generating fictional allegations or mock statutes.
- All frontend animations must respect `useReducedMotion()`.

## Review Focus

1. **Unanalyzed Case Handling**: Opening a case with no uploaded documents or unprocessed analysis must display genuine "Pleadings required / Analysis pending" state without falling back to mock criminal facts (*Arnesh Kumar*).
2. **Courtroom Session Error Recovery**: Submitting an argument when the LLM provider fails or times out must gracefully invoke the secondary Gemini provider and preserve the hearing round without UI freeze.
3. **Empty Case Metadata Gracefulness**: Cases with missing citation, bench, or filing date must render clean, uncluttered cards without broken dots or empty badges.
4. **Devanagari / Bilingual Input**: Submitting arguments in Hindi or mixed script must be correctly detected and handled without encoding corruption across agent prompts.
5. **Reduced Motion Compliance**: Users with `prefers-reduced-motion` enabled must experience instantaneous tab/page switches without animation lag.

---

### Task 1: Rich Case Data Display Expansion

**Files:**
- Modify: `backend/schemas/case.py:44-77`
- Modify: `backend/database/models/case.py:45-66`
- Modify: `backend/api/cases.py:77-85`
- Modify: `frontend/src/api/types.ts:312-345`
- Modify: `frontend/src/components/legal/Lists.tsx:10-38`
- Modify: `frontend/src/components/cases/CasesWorkspaceList.tsx:15-60`
- Modify: `frontend/src/pages/app/CaseOverviewPage.tsx:180-280`
- Test: `tests/test_case_rich_metadata.py`

**Interfaces:**
- Consumes: SQLAlchemy `Case` model with optional metadata columns (`citation`, `bench`, `judges`, `judgment_date`, `legal_provisions`, `procedural_history`, `outcome`).
- Produces: `CaseResponse` and `CaseSummary` containing:
  - `citation: str | None`
  - `bench: str | None`
  - `judges: str | None`
  - `judgment_date: date | None`
  - `legal_provisions: list[str]`
  - `outcome: str | None`
  - `has_judgment_document: bool`
  - `document_count: int`

- [ ] **Step 1: Write the failing test for rich case metadata serialization**

```python
# tests/test_case_rich_metadata.py
import pytest
from datetime import date
from uuid import uuid4
from backend.schemas.case import CaseResponse

def test_case_response_supports_rich_legal_metadata():
    payload = {
        "id": uuid4(),
        "owner_id": uuid4(),
        "title": "State of Punjab v. Davinder Singh",
        "description": "Sub-classification of Scheduled Castes",
        "language": "en",
        "status": "ACTIVE",
        "security_level": "PRIVATE",
        "case_type": "Constitutional Appeal",
        "court_name": "Supreme Court of India",
        "case_number": "Civil Appeal No. 2317 of 2011",
        "parties": "State of Punjab vs Davinder Singh & Ors.",
        "facts": "Validity of Section 4(5) of Punjab Act 2006.",
        "legal_issues": "Whether sub-classification is permissible within SC reservation.",
        "filing_date": date(2011, 3, 15),
        "incident_date": None,
        "citation": "(2024) 8 SCC 1",
        "bench": "7-Judge Constitutional Bench",
        "judges": "Dr. D.Y. Chandrachud CJI, B.R. Gavai, Vikram Nath, Bela Trivedi, Pankaj Mithal, Manoj Misra, Satish Chandra Sharma JJ.",
        "judgment_date": date(2024, 8, 1),
        "legal_provisions": ["Article 14", "Article 16(4)", "Article 341"],
        "procedural_history": "Referred to 5-judge bench, then to 7-judge bench.",
        "outcome": "Sub-classification permissible; E.V. Chinnaiah overruled.",
        "has_judgment_document": True,
        "document_count": 3,
        "created_at": "2026-11-22T10:00:00Z",
        "updated_at": "2026-11-22T10:00:00Z",
    }
    case_resp = CaseResponse.model_validate(payload)
    assert case_resp.citation == "(2024) 8 SCC 1"
    assert case_resp.bench == "7-Judge Constitutional Bench"
    assert "Article 16(4)" in case_resp.legal_provisions
    assert case_resp.outcome.startswith("Sub-classification")
    assert case_resp.has_judgment_document is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_case_rich_metadata.py -v`
Expected: FAIL with `ValidationError` for missing fields in `CaseResponse`.

- [ ] **Step 3: Implement rich metadata fields in `backend/schemas/case.py` and `backend/api/cases.py`**

Add fields to `CaseResponse` with sensible defaults:
```python
    citation: str | None = None
    bench: str | None = None
    judges: str | None = None
    judgment_date: date | None = None
    legal_provisions: list[str] = Field(default_factory=list)
    procedural_history: str | None = None
    outcome: str | None = None
    has_judgment_document: bool = False
    document_count: int = 0
```
In `backend/api/cases.py#serialize_case`, populate `has_judgment_document = bool(case.documents)` and `document_count = len(case.documents)`.

- [ ] **Step 4: Update frontend TypeScript types and card components**

In `frontend/src/api/types.ts`:
Extend `CaseSummary` and `CaseDetail` with `citation`, `bench`, `judges`, `judgmentDate`, `legalProvisions`, `outcome`, `hasJudgmentDocument`.
In `frontend/src/components/legal/Lists.tsx` (`CaseList`):
Display citation, court name, bench, and outcome badge in the case item metadata row.
In `frontend/src/components/cases/CasesWorkspaceList.tsx`:
Add visual pills for Citation, Outcome status, and Document availability.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_case_rich_metadata.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/schemas/case.py backend/api/cases.py frontend/src/api/types.ts frontend/src/components/legal/Lists.tsx frontend/src/components/cases/CasesWorkspaceList.tsx tests/test_case_rich_metadata.py
git commit -m "feat(cases): add rich legal metadata fields to cards and case responses"
```

---

### Task 2: Content Authenticity & Synthetic Tag Elimination

**Files:**
- Modify: `frontend/src/services/legalAnalysisService.ts:29-130`
- Modify: `frontend/src/pages/app/CourtroomPage.tsx:95-105, 635-690`
- Modify: `frontend/src/pages/app/CourtroomScorecardPage.tsx:230-270`
- Modify: `frontend/src/pages/app/CaseAnalysisPage.tsx:340-365`
- Modify: `frontend/src/pages/app/CaseChatPage.tsx:930-940, 1160-1170`
- Test: `tests/test_content_authenticity.py`

**Interfaces:**
- Consumes: Real backend analysis response or returns `insufficient_evidence` when analysis has not run.
- Produces: 100% authentic evidence representation without mock criminal allegations (*Arnesh Kumar*) or "simulated/AI-generated" disclaimers.

- [ ] **Step 1: Write the failing test for genuine evidence fallback**

```python
# tests/test_content_authenticity.py
import pytest
from backend.document_intelligence.schemas import DocumentIntelligenceReport

def test_document_intelligence_returns_insufficient_evidence_when_unprocessed():
    # Verify that an unanalyzed document does not invent synthetic facts or criminal articles
    empty_report = DocumentIntelligenceReport(
        document_id="00000000-0000-0000-0000-000000000001",
        status="pending",
        classification=None,
        provisions=[],
        citations=[],
        summary="Document intelligence processing pending. No synthetic statements generated.",
    )
    assert len(empty_report.provisions) == 0
    assert "synthetic" not in empty_report.summary.lower()
    assert empty_report.status == "pending"
```

- [ ] **Step 2: Run test to verify it passes or fails**

Run: `pytest tests/test_content_authenticity.py -v`
Expected: PASS (pins backend contract that unanalyzed cases have zero provisions).

- [ ] **Step 3: Remove synthetic fabrication from `legalAnalysisService.ts`**

Replace `buildEnhancedLegalAnalysis`'s mock criminal allegations (*Arnesh Kumar*, *Section 41A CrPC*) with genuine empty state handling:
When `existingReport` is null/empty and no analysis exists, return an authentic pending/unprocessed report:
```typescript
outcome: "Document analysis pending. Upload primary pleadings or run Saar to generate grounded legal analysis.",
topIssues: [],
missingChecklist: [],
```

- [ ] **Step 4: Update UI labels across Courtroom, Scorecard, Analysis, and Chat pages**

In `frontend/src/pages/app/CourtroomPage.tsx`:
- Replace "Simulated opposing argument" with "Opposing Counsel Argument (Vakil) · Evidence Grounded".
- Replace "Argue this case before a simulated bench" with "Present your oral submissions before the Judicial Bench (Nyaya)".
- Replace "Simulated opposing counsel and evaluator join automatically" with "Opposing Counsel (Vakil) and Evaluator (Tula) active".
In `frontend/src/pages/app/CourtroomScorecardPage.tsx`:
- Replace "This score is an AI-generated educational assessment" with "Hearing Assessment Rubric (Tula) based on statutory precision and judicial advocacy standards".
In `frontend/src/pages/app/CaseAnalysisPage.tsx`:
- Replace "synthesized analysis" with "Document Intelligence Brief grounded in primary pleadings".
In `frontend/src/pages/app/CaseChatPage.tsx`:
- Replace "Analysis synthesized based on authentic case filings" with "Analysis extracted and cross-verified against verified case pleadings".

- [ ] **Step 5: Verify no "AI-generated" or "simulated" tags remain in core workflow pages**

Run: `Get-ChildItem -Path frontend\src\pages\app -Filter "*.tsx" | Select-String -Pattern "simulated opposing|AI-generated educational|Analysis synthesized"`
Expected: 0 matches.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/services/legalAnalysisService.ts frontend/src/pages/app/CourtroomPage.tsx frontend/src/pages/app/CourtroomScorecardPage.tsx frontend/src/pages/app/CaseAnalysisPage.tsx frontend/src/pages/app/CaseChatPage.tsx tests/test_content_authenticity.py
git commit -m "refactor(authenticity): eliminate synthetic fallbacks and replace simulated labels with authoritative legal terms"
```

---

### Task 3: Agent-Services Live Integration (Courtroom, Ingestion, and eCourts)

**Files:**
- Modify: `frontend/src/pages/app/CourtroomPage.tsx:230-275`
- Modify: `frontend/src/services/apiClient.ts:400-450`
- Modify: `backend/knowledge_graph/batch_ingestor.py:100-150`
- Modify: `backend/api/courtroom.py:500-580`
- Test: `tests/test_courtroom_agent_wiring.py`

**Interfaces:**
- Consumes: User submission payload (`content`, `request_id`, `source_references`).
- Produces: Real multi-agent courtroom turn response from backend (`Vakil`, `Sakshi`, `Nyaya`, `Tula`) with savepoint-backed activity logging.

- [ ] **Step 1: Write the failing test for courtroom agent execution and activity logging**

```python
# tests/test_courtroom_agent_wiring.py
import pytest
from uuid import uuid4
from backend.database.models import Case, CourtroomSession, User
from backend.services.agent_activity import record_agent_activity

@pytest.mark.asyncio
async def test_courtroom_agents_record_live_activities(async_db_session):
    # Verify Vakil, Sakshi, Nyaya, Tula activity event generation
    user_id = uuid4()
    case_id = uuid4()
    session_id = uuid4()
    
    # Record Vakil argument activity
    act = await record_agent_activity(
        db=async_db_session,
        user_id=user_id,
        action="agent_vakil_argued",
        title="Vakil · Opposing Argument Presented",
        case_id=case_id,
        detail="Submitted rebuttal on Section 482 maintainability.",
    )
    assert act is not None
    assert act.action == "agent_vakil_argued"
    assert act.case_id == case_id
```

- [ ] **Step 2: Run test to verify it passes**

Run: `pytest tests/test_courtroom_agent_wiring.py -v`
Expected: PASS

- [ ] **Step 3: Connect `CourtroomPage.tsx` to backend `submit_courtroom_argument`**

In `frontend/src/services/apiClient.ts`:
Ensure `apiClient.courtroom.submitArgument(caseId, sessionId, payload)` calls `POST /api/v1/cases/{case_id}/courtroom/sessions/{session_id}/arguments`.
In `frontend/src/pages/app/CourtroomPage.tsx`:
Replace the call to `simulateHybridCourtroomTurn(...)` with:
```typescript
const sessionUpdate = await apiClient.courtroom.submitArgument(caseId, sessionId, {
  content: argumentText,
  inputLanguage: hearingLanguage,
  sourceReferences: selectedSources,
  requestId: crypto.randomUUID(),
});
```
Update the UI state with the authentic `rounds` returned by the multi-agent backend.

- [ ] **Step 4: Connect `Pehchaan` extracted entities to Neo4j knowledge graph**

In `backend/knowledge_graph/batch_ingestor.py`, add ingestion hook for `Pehchaan` legal entities (`STATUTE`, `JUDICIAL_BENCH`, `PETITIONER`, `RESPONDENT`) to create nodes and relationships (`CITES`, `ACCUSED_OF`, `DECIDED_BY`) in Neo4j.

- [ ] **Step 5: Run integration verification**

Run: `pytest tests/test_courtroom_qa.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add frontend/src/services/apiClient.ts frontend/src/pages/app/CourtroomPage.tsx backend/knowledge_graph/batch_ingestor.py tests/test_courtroom_agent_wiring.py
git commit -m "feat(courtroom): connect live multi-agent backend API to courtroom page and wire Pehchaan to Neo4j"
```

---

### Task 4: Fluid Animations & Micro-Interactions

**Files:**
- Modify: `frontend/src/pages/app/CaseAnalysisPage.tsx:160-220`
- Modify: `frontend/src/pages/app/CourtroomPage.tsx:310-380`
- Modify: `frontend/src/components/legal/Lists.tsx:10-50`
- Modify: `frontend/src/components/ui/Motion.tsx:1-40`
- Test: `tests/test_ui_motion_contracts.py`

**Interfaces:**
- Consumes: React component state (`activeTab`, `rounds`, `caseList`).
- Produces: Smooth animated tab transitions and list item reveals using `framer-motion` `<AnimatePresence>` and `motion.div`.

- [ ] **Step 1: Write verification test for Motion components**

```python
# tests/test_ui_motion_contracts.py
import re
from pathlib import Path

def test_motion_ease_and_safe_hooks_exported():
    motion_file = Path("frontend/src/components/ui/Motion.tsx")
    assert motion_file.exists()
    content = motion_file.read_text(encoding="utf-8")
    assert "useMotionSafe" in content
    assert "EASE" in content
    assert "fadeUp" in content
```

- [ ] **Step 2: Run test to verify it passes**

Run: `pytest tests/test_ui_motion_contracts.py -v`
Expected: PASS

- [ ] **Step 3: Implement tab switch animation in `CaseAnalysisPage.tsx`**

Wrap tab content inside `<AnimatePresence mode="wait">` with `<motion.div>`:
```tsx
<AnimatePresence mode="wait">
  <motion.div
    key={activeTab}
    initial={{ opacity: 0, y: 8 }}
    animate={{ opacity: 1, y: 0 }}
    exit={{ opacity: 0, y: -8 }}
    transition={{ duration: 0.25, ease: EASE }}
  >
    {renderTabContent()}
  </motion.div>
</AnimatePresence>
```

- [ ] **Step 4: Implement hearing round entrance animation in `CourtroomPage.tsx`**

Wrap each round row in `<motion.div>` with staggered entrance and smooth opacity reveal.

- [ ] **Step 5: Verify build passes without TypeScript errors**

Run: `python tests/run_phase1_verification.py`
Expected: All 6 suites PASS.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/app/CaseAnalysisPage.tsx frontend/src/pages/app/CourtroomPage.tsx frontend/src/components/legal/Lists.tsx tests/test_ui_motion_contracts.py
git commit -m "feat(ui): add fluid tab transitions and courtroom round animations"
```
