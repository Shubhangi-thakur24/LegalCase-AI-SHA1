from typing import List, Literal, Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator


class CaseChatMessageItem(BaseModel):

    model_config = ConfigDict(extra="ignore")

    role: Literal["user", "assistant", "system"]
    content: str = Field(..., max_length=20000)


class CaseChatRequest(BaseModel):

    model_config = ConfigDict(extra="ignore")

    query: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="Question asked about the case",
    )

    language: Literal["en", "hi", "hinglish", "mixed"] = Field(
        default="en",
        description="Preferred response language: en, hi, hinglish, or mixed",
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of evidence chunks to retrieve",
    )

    mode: Optional[Literal["all", "rag", "graph", "web"]] = Field(
        default="all",
        description="Retrieval mode: all (hybrid), rag (docs), graph (entities), web (precedents)",
    )

    role_persona: Optional[str] = Field(
        default=None,
        description="Active AI legal persona: Senior Advocate, Empathetic Counselor, Strict Judge, Legal Drafter, etc.",
    )

    history: Optional[List[CaseChatMessageItem]] = Field(
        default=None,
        description="Optional conversation history for multi-turn context retention",
    )
    messages: Optional[List[CaseChatMessageItem]] = Field(
        default=None,
        description="Optional conversation messages for multi-turn context retention (alias for history)",
    )

    def get_conversation_history(self) -> List[CaseChatMessageItem]:
        return self.history or self.messages or []

    @field_validator("query")
    @classmethod
    def _validate_non_empty_query(cls, query: str) -> str:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty or whitespace only.")
        return query.strip()


class CaseChatCitation(BaseModel):

    model_config = ConfigDict(extra="ignore")

    source_ref: Optional[str] = None
    document_id: Optional[str] = None
    filename: Optional[str] = None

    page_number: Optional[int] = None
    paragraph_index: Optional[int] = None

    quote: str = ""
    score: Optional[float] = None

    start_char: Optional[int] = None
    end_char: Optional[int] = None

    line_start: Optional[int] = None
    line_end: Optional[int] = None

    kind: Optional[str] = "evidence"
    source_url: Optional[str] = None
    label: Optional[str] = None

    case_name: Optional[str] = None
    court: Optional[str] = None
    judgment_date: Optional[str] = None
    legal_provision: Optional[str] = None
    paragraph_reference: Optional[str] = None
    verified: bool = True
    verification_status: Optional[str] = "verified"
    support_explanation: Optional[str] = None


class CaseChatLatencyMetrics(BaseModel):

    model_config = ConfigDict(extra="ignore")

    ttft_ms: Optional[float] = Field(default=None, description="Time to first token in milliseconds")
    total_latency_ms: Optional[float] = Field(default=None, description="Total response duration in milliseconds")
    retrieval_ms: Optional[float] = Field(default=None, description="Retrieval and ranking duration in milliseconds")
    token_count: Optional[int] = Field(default=None, description="Total tokens/words output in response")
    tokens_per_second: Optional[float] = Field(default=None, description="Output token throughput per second")

class RecommendedArticle(BaseModel):
    title: str
    statute: str | None = None
    provision: str | None = None
    excerpt: str | None = None
    source: str = "eCourts Statute Book"
    url: str | None = None
    full_text: str = ""
    official_reference_url: str | None = None
    authority_type: Literal["statute", "supreme_court", "high_court", "gazette", "ecourts_order"] = "statute"
    old_law_mapping: str | None = None


class CaseChatResponse(BaseModel):
    query: str
    answer: str
    citations: list[CaseChatCitation] = Field(default_factory=list)
    recommended_articles: list[RecommendedArticle] = Field(default_factory=list)
    suggested_queries: list[str] = Field(default_factory=list)
    evidence_found: bool = False
    warnings: list[str] = Field(default_factory=list)
    latency_metrics: CaseChatLatencyMetrics | None = None