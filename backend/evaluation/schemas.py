"""Schemas for the LegalCase Chat Automated Evaluation Framework."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field


class EvaluationQueryCategory(str, Enum):
    """Evaluation query categories matching representative real-world usage."""
    INDIAN_LEGAL = "indian_legal"          # Statutory provisions, Indian code crosswalks
    HINDI = "hindi"                        # Pure Hindi / Devanagari legal queries
    ENGLISH = "english"                    # Formal English legal queries
    HINGLISH = "hinglish"                  # Colloquial Indian code-mixed Hinglish
    DOCUMENT_BASED = "document_based"      # Query dependent on attached case files
    FOLLOW_UP = "follow_up"                # Multi-turn conversational follow-up
    AMBIGUOUS = "ambiguous"                # Underspecified questions requiring clarification
    UNSUPPORTED = "unsupported"            # Questions with insufficient evidence/unsupported


class DocumentChunk(BaseModel):
    """Case document chunk supplied as context."""
    chunk_id: str
    document_id: str
    filename: str = "case_document.pdf"
    text: str
    source_ref: Optional[str] = None
    page_number: Optional[int] = 1
    score: Optional[float] = 1.0


class ConversationTurn(BaseModel):
    """Prior conversational turn for multi-turn follow-up evaluation."""
    role: str                              # "user" or "assistant"
    content: str
    cited_sources: Optional[List[str]] = None


class HumanReviewedReference(BaseModel):
    """Expert human-reviewed reference answer and ground truth criteria."""
    reference_answer: str                  # Canonical, verified legal answer
    mandatory_facts: List[str]             # Core factual/legal propositions that must be present
    forbidden_facts: List[str] = Field(default_factory=list)  # Inaccurate/hallucinated assertions
    expected_citations: List[str] = Field(default_factory=list) # Required statutory / case citations
    forbidden_citations: List[str] = Field(default_factory=list) # Invalid / fabricated citations
    required_facets: List[str] = Field(default_factory=list)    # Essential legal facets (merits, procedure, remedy)
    expected_doc_ids: List[str] = Field(default_factory=list)   # Gold document IDs for retrieval
    is_unsupported: bool = False           # Whether query lacks factual basis in record
    expected_unsupported_markers: List[str] = Field(default_factory=list) # Refusal/insufficient evidence markers
    is_ambiguous: bool = False             # Whether question requires clarification or conditional branching
    clarification_facets: List[str] = Field(default_factory=list) # Facets system should clarify


class EvaluationTestCase(BaseModel):
    """A benchmark test case in the evaluation dataset."""
    id: str
    category: EvaluationQueryCategory
    query: str
    language: str = "en"                   # "en", "hi", "hinglish"
    case_id: str = "case_eval_default"
    allowed_document_ids: Set[str] = Field(default_factory=set)
    case_documents: List[DocumentChunk] = Field(default_factory=list)
    conversation_history: List[ConversationTurn] = Field(default_factory=list)
    reference: HumanReviewedReference


class MetricResult(BaseModel):
    """Evaluation score and diagnostic details for a single evaluation metric."""
    name: str
    score: float                           # Normalized 0.0 to 1.0
    passed: bool
    threshold: float
    details: Dict[str, Any] = Field(default_factory=dict)
    diagnostics: List[str] = Field(default_factory=list)


class TestCaseEvaluationResult(BaseModel):
    """Full evaluation of a single chat response across all 9 metrics."""
    test_case_id: str
    category: str
    query: str
    language: str
    generated_answer: str
    retrieved_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    latency_ms: float = 0.0
    metric_results: Dict[str, MetricResult] = Field(default_factory=dict)
    passed: bool = True
    failure_reasons: List[str] = Field(default_factory=list)


class EvaluationSuiteResult(BaseModel):
    """Aggregate evaluation report for an entire dataset run."""
    run_id: str
    timestamp: str
    system_version: str = "1.0.0"
    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    average_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    metric_averages: Dict[str, float]
    metric_pass_rates: Dict[str, float]
    category_averages: Dict[str, Dict[str, float]]
    failure_examples: List[Dict[str, Any]]
    test_results: List[TestCaseEvaluationResult]


class MetricDelta(BaseModel):
    """Delta comparison for a specific metric between baseline and candidate."""
    baseline_score: float
    candidate_score: float
    absolute_delta: float
    percentage_change: float
    regressed: bool
    improved: bool


class RegressionComparison(BaseModel):
    """Comparison report between current run and a baseline run."""
    baseline_run_id: str
    candidate_run_id: str
    status: str                            # "PASSED_NO_REGRESSION", "REGRESSION_DETECTED"
    overall_pass_rate_delta: float
    metric_deltas: Dict[str, MetricDelta]
    regressed_metrics: List[str]
    improved_metrics: List[str]
    newly_failed_cases: List[str]
    newly_passed_cases: List[str]
    regression_summary: str
