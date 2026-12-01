# Multi-Agent Orchestrator & State Machine Specification

**Document Version:** 1.0.0-M1  
**Classification:** Foundational Architecture Contract (Milestone 1)  
**System:** LegalCase AI

---

## 1. Architectural Philosophy: The Role-Aligned Micro-Agent Model

Many multi-agent legal systems fail in production because they spawn a dozen uncoordinated LLM agents that all independently ingest entire multi-megabyte PDFs. This results in extreme latency (>60s), crippling API costs, context-window overflow, and conflicting outputs.

LegalCase AI solves this through a **Role-Aligned Hybrid Architecture** inspired by ChatLaw, separating deterministic pipeline tasks from cognitive legal reasoning:

```mermaid
flowchart TD
    subgraph Orchestration [Central Orchestration Layer]
        Sutradhar["Master Legal Orchestrator (Sutradhar)<br/>Dependency Graph · Task Planning · Event Streaming"]
    end

    subgraph Deterministic_Agents [Deterministic Micro-Agents (Fast, No LLM)]
        A1["1. Praman (Validator)<br/>File bounds & access control"]
        A2["2. Lipi (Extractor)<br/>PyMuPDF/Docling text & layout"]
        A3["3. Drishti (OCR Engine)<br/>Tesseract 5 bilingual OCR"]
        A4["4. Bhasha (Language)<br/>FastText + Devnagari normalizer"]
        A6["6. Saman (Legal NER)<br/>RoBERTa token classifier"]
        A8["8. Kaal (Chronology)<br/>Date parser & event timeline"]
        A13["13. Nirdesh (Citation)<br/>Regex & reporter validator"]
        A14["14. Satya (Evidence Verifier)<br/>Deterministic substring containment"]
    end

    subgraph Cognitive_Agents [Cognitive Legal Agents (Structured LLM)]
        A5["5. Varg (Classifier)<br/>Document category identification"]
        A7["7. Vrittant (Facts)<br/>Fact extraction & submission tagging"]
        A9["9. Saar (Summarizer)<br/>Extractive & abstractive summaries"]
        A10["10. Mudda (Legal Issues)<br/>Express & latent legal questions"]
        A11["11. Khoj (Research)<br/>Multi-source federated search"]
        A12["12. Milaan (Precedent)<br/>7-factor similarity ranking"]
        A15["15. Sanvaad (Answer)<br/>Conversational response generator"]
        A16["16. Parikshak (Reviewer)<br/>Adversarial hallucination audit"]
    end

    Sutradhar --> Deterministic_Agents
    Sutradhar --> Cognitive_Agents
```

---

## 2. The 16 Specialist Legal Agents

### Agent Specifications & Schema Contracts

```mermaid
classDiagram
    class BaseAgent {
        +name: str
        +role: str
        +status: AgentStatus
        +execute(context: AgentContext) AgentResult
    }
    class DocumentValidator {
        +validate_integrity(file_path: Path) ValidationResult
    }
    class ExtractionAgent {
        +extract_blocks(file_path: Path) CanonicalDocument
    }
    class OCRAgent {
        +run_page_ocr(page_img: Image) OCRResult
    }
    class LanguageAgent {
        +detect_and_normalize(text: str) NormalizedText
    }
    class ClassificationAgent {
        +classify(doc: CanonicalDocument) DocumentCategory
    }
    class LegalNERAgent {
        +extract_entities(text: str) List[EntitySpan]
    }
    class FactsAgent {
        +extract_facts(doc: CanonicalDocument) List[FactRecord]
    }
    class ChronologyAgent {
        +order_events(facts: List[FactRecord]) Timeline
    }
    class SummaryAgent {
        +summarize(doc: CanonicalDocument) GroundedSummary
    }
    class LegalIssuesAgent {
        +identify_issues(doc: CanonicalDocument) List[LegalIssue]
    }
    class LegalResearchAgent {
        +search_sources(queries: List[str]) ResearchResults
    }
    class PrecedentAgent {
        +rank_precedents(cases: List[Case]) List[RankedCase]
    }
    class CitationAgent {
        +validate_reporter(citation: str) CitationValidity
    }
    class EvidenceAgent {
        +verify_containment(claim: Claim) VerificationResult
    }
    class AnswerAgent {
        +generate_response(prompt: str) StreamingAnswer
    }
    class ReviewAgent {
        +audit_response(answer: Answer) AuditResult
    }

    BaseAgent <|-- DocumentValidator
    BaseAgent <|-- ExtractionAgent
    BaseAgent <|-- OCRAgent
    BaseAgent <|-- LanguageAgent
    BaseAgent <|-- ClassificationAgent
    BaseAgent <|-- LegalNERAgent
    BaseAgent <|-- FactsAgent
    BaseAgent <|-- ChronologyAgent
    BaseAgent <|-- SummaryAgent
    BaseAgent <|-- LegalIssuesAgent
    BaseAgent <|-- LegalResearchAgent
    BaseAgent <|-- PrecedentAgent
    BaseAgent <|-- CitationAgent
    BaseAgent <|-- EvidenceAgent
    BaseAgent <|-- AnswerAgent
    BaseAgent <|-- ReviewAgent
```

---

## 3. Orchestration State Machine & Dependency Graph

```mermaid
stateDiagram-v2
    [*] --> PRAMAN_VALIDATE : "Upload trigger"
    
    PRAMAN_VALIDATE --> LIPI_EXTRACT : "File valid"
    PRAMAN_VALIDATE --> REJECTED : "Invalid bomb/MIME"
    
    LIPI_EXTRACT --> DRISHTI_OCR : "Low text density (<0.15)"
    LIPI_EXTRACT --> BHASHA_NORM : "Native text OK"
    DRISHTI_OCR --> BHASHA_NORM : "OCR completed"
    
    BHASHA_NORM --> CANONICAL_BUILD : "Text normalized"
    
    state Parallel_Intelligence {
        VARG_CLASSIFY
        SAMAN_NER
        VRITTANT_FACTS
    }
    
    CANONICAL_BUILD --> Parallel_Intelligence
    
    VRITTANT_FACTS --> KAAL_CHRONOLOGY : "Facts structured"
    Parallel_Intelligence --> SAAR_SUMMARIZE : "Entities & facts ready"
    Parallel_Intelligence --> MUDDA_ISSUES : "Issues extracted"
    
    MUDDA_ISSUES --> KHOJ_RESEARCH : "Search plan generated"
    KHOJ_RESEARCH --> MILAAN_PRECEDENT : "Judgments retrieved"
    MILAAN_PRECEDENT --> NIRDESH_CITATION : "Citations mapped"
    
    NIRDESH_CITATION --> SATYA_VERIFY : "Claims formulated"
    SATYA_VERIFY --> PARIKSHAK_REVIEW : "Containment checked"
    
    PARIKSHAK_REVIEW --> SANVAAD_ANSWER : "Audit passed"
    PARIKSHAK_REVIEW --> ABSTENTION_GATE : "Hallucination/unsupported detected"
    ABSTENTION_GATE --> SANVAAD_ANSWER : "Flagged with warnings / withheld"
    
    SANVAAD_ANSWER --> [*] : "Intelligence Report / Case Chat Ready"
```

---

## 4. `AgentContext` & Strict Multi-Tenant Isolation

1. **Context Immutability:** Every agent receives an `AgentContext` instance initialized by `SutradharAgent`.
   ```python
   @dataclass(frozen=True)
   class AgentContext:
       case_id: UUID
       user_id: UUID
       document_ids: list[UUID]
       allowed_roles: set[str]
       session_id: str | None = None
       trace_id: str = field(default_factory=lambda: uuid4().hex)
   ```
2. **Fail-Closed Case Scoping:**
   - No agent may accept an unverified `case_id` from client payloads.
   - Any vector query executed by `KhojAgent` or `MilaanAgent` enforces `case_id == context.case_id`.
   - Case documents from other users or other cases are strictly invisible.

---

## 5. Resilience, Fault Tolerance & Circuit Breakers

1. **Defensive LLM JSON Parser (`parse_agent_json`):**
   - Catches both `json.JSONDecodeError` and `ValueError`.
   - Never crashes the master pipeline on malformed LLM responses; falls back to structured heuristics.
2. **Sub-Agent Timeouts & Circuit Breakers:**
   - Per-agent execution limit: 30 seconds default, 60 seconds for OCR/Research.
   - If an agent times out, `SutradharAgent` logs a warning, records `status="PARTIAL_SUCCESS"`, and continues downstream processing.
3. **Database Concurrency Safety:**
   - PostgreSQL `FOR UPDATE` transaction locks are **never held** while awaiting external LLM or research API calls.
   - Locks are acquired only when reading turn context and committing updated states.

---

## 6. Real-Time Server-Sent Events (SSE) Protocol

The master orchestrator broadcasts fine-grained progress updates to the frontend via Redis pub/sub:

```json
{
  "event": "agent_activity",
  "data": {
    "trace_id": "9f3b2a8c",
    "case_id": "b3e2a1d4-...",
    "agent_name": "SAMAN_LEGAL_NER",
    "status": "RUNNING",
    "step_description": "Extracting legal entities and statutory sections (RoBERTa)...",
    "progress_percent": 45,
    "elapsed_ms": 320,
    "active_node_id": "node_saman",
    "target_node_id": "node_vrittant"
  }
}
```

The frontend 3D/Canvas network consumes these SSE events to animate the active reasoning path in real time.
