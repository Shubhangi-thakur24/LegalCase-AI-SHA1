"""Shared enumerations across the multi-agent legal runtime."""

from __future__ import annotations

from enum import Enum


class AgentStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    PENDING = "pending"
    SKIPPED = "skipped"


class SourceType(str, Enum):
    CASE_DOCUMENT = "case_document"
    UPLOADED_DOCUMENT = "uploaded_document"
    EXTRACTED_PASSAGE = "extracted_passage"
    LEGAL_PROVISION = "legal_provision"
    RETRIEVED_JUDGMENT = "retrieved_judgment"
    RETRIEVED_CASE_RECORD = "retrieved_case_record"
    KNOWLEDGE_GRAPH_ENTITY = "knowledge_graph_entity"
    WEB_SEARCH = "web_search"
    STATUTE = "statute"
    BARE_ACT = "bare_act"
    CONSTITUTION = "constitution"
    JUDGMENT = "judgment"
    PRECEDENT = "precedent"
    ECOURTS = "ecourts"
    RESEARCH_PAPER = "research_paper"
    LEGAL_BOOK = "legal_book"
    WEB = "web"
    KNOWLEDGE_GRAPH = "knowledge_graph"
    USER_NOTE = "user_note"


class SupportStatus(str, Enum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"
    INSUFFICIENT = "insufficient"
    NOT_EVALUATED = "not_evaluated"


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    NOT_FOUND = "not_found"
    MISMATCH = "mismatch"
    PENDING = "pending"
    NOT_APPLICABLE = "not_applicable"
    REJECTED = "rejected"


class AgentRole(str, Enum):
    ORCHESTRATOR = "orchestrator"
    RESEARCHER = "researcher"
    RETRIEVER = "retriever"
    VERIFIER = "verifier"
    SUMMARIZER = "summarizer"
    EXTRACTOR = "extractor"
    CLASSIFIER = "classifier"
    HIGHLIGHTER = "highlighter"
    PREDICTOR = "predictor"
    JUDGE = "judge"
    OPPOSING_COUNSEL = "opposing_counsel"
    WITNESS = "witness"
    EVALUATOR = "evaluator"


class AgentName(str, Enum):
    ORCHESTRATOR = "orchestrator"
    DOCUMENT_INTELLIGENCE = "document_intelligence"
    DOCUMENT_CLASSIFICATION = "document_classification"
    LEGAL_ENTITY = "legal_entity"
    FACT_HIGHLIGHTER = "fact_highlighter"
    CODE_PREDICTOR = "code_predictor"
    CASE_RETRIEVAL = "case_retrieval"
    LEGAL_RESEARCH = "legal_research"
    CITATION_VERIFICATION = "citation_verification"
    SIMILAR_CASE = "similar_case"
    SUMMARIZATION = "summarization"
    JUDGE = "judge"
    OPPOSING_COUNSEL = "opposing_counsel"
    WITNESS = "witness"
    HEARING_EVALUATOR = "hearing_evaluator"


class WorkflowIntent(str, Enum):
    INGEST_DOCUMENT = "ingest_document"
    CASE_RAG_CHAT = "case_rag_chat"
    UPLOADED_DOCUMENT = "uploaded_document"
    EXTRACT_NER_AND_GRAPH = "extract_ner_and_graph"
    HIGHLIGHT_FACTS = "highlight_facts"
    PREDICT_CODES_AND_PRECEDENTS = "predict_codes_and_precedents"
    WEB_LEGAL_RESEARCH = "web_legal_research"
    DRAFT_OR_EDIT = "draft_or_edit"
    COURTROOM_SIMULATION = "courtroom_simulation"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNVERIFIED = "unverified"


__all__ = [
    "AgentName",
    "AgentRole",
    "AgentStatus",
    "ConfidenceLevel",
    "SourceType",
    "SupportStatus",
    "VerificationStatus",
    "WorkflowIntent",
]