from datetime import datetime
import re
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


CourtroomPosition = Literal["petitioner", "respondent"]
CourtroomStatus = Literal["setup", "in_progress", "completed", "abandoned"]
CourtroomVoiceRole = Literal[
    "lawyer",
    "judge",
    "opposing_counsel",
    "witness",
    "legal_research",
    "court_clerk",
    "evaluator",
]


class CourtroomVoicePreferences(BaseModel):
    language_preference: Literal["auto", "en-IN", "hi-IN", "bilingual"] = "auto"
    accent: Literal["en-IN", "hi-IN", "bilingual"] = "en-IN"
    voice_gender: Literal["female", "male", "neutral"] = "female"
    voice_style: Literal["natural", "formal", "measured", "slower_legal"] = "formal"
    speaking_rate: float = Field(default=1.0, ge=0.7, le=1.25)
    agent_voice_variation: bool = True
    camera_enabled: bool = False

    model_config = ConfigDict(extra="ignore")


class CourtroomSessionCreate(BaseModel):
    position: CourtroomPosition
    rounds_count: int = Field(default=3, ge=1, le=5)
    round_seconds: int = Field(default=180, ge=30, le=600)
    participants: dict[str, bool] | None = None
    voice_preferences: CourtroomVoicePreferences | None = None

    model_config = ConfigDict(extra="forbid")


class CourtroomSourceReference(BaseModel):
    id: str = Field(min_length=1, max_length=200)
    label: str = Field(min_length=1, max_length=500)
    kind: str = Field(default="unknown", max_length=80)
    document_id: str | None = Field(default=None, max_length=100)
    chunk_id: str | None = Field(default=None, max_length=100)
    page: int | None = Field(default=None, ge=1)
    citation: str | None = Field(default=None, max_length=500)
    url: str | None = Field(default=None, max_length=2000)
    retrieval_method: str | None = Field(default=None, max_length=100)
    status: str = Field(default="unverified", max_length=80)
    support_status: str = Field(default="unverified", max_length=80)

    model_config = ConfigDict(extra="forbid")

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not re.match(r"^https?://[^\s/$.?#].[^\s]*$", cleaned, re.IGNORECASE):
            raise ValueError("URL must start with http:// or https:// and be a valid web address.")
        return cleaned


class CourtroomArgumentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=12000)
    request_id: UUID
    input_source: Literal["typed", "voice"] = "typed"
    input_language: Literal["en", "hi", "mixed", "unknown"] = "unknown"
    response_language: Literal["en", "hi"] | None = None
    recognition_locale: str | None = Field(default=None, max_length=20)
    language_detection_method: Literal["script_heuristic", "recognizer_locale", "provider", "unknown"] = "unknown"
    source_references: list[CourtroomSourceReference] = Field(default_factory=list, max_length=20)

    model_config = ConfigDict(extra="forbid")

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Argument content must not be blank.")
        return value


class CourtroomSpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    voice_role: CourtroomVoiceRole
    voice_preferences: CourtroomVoicePreferences | None = None
    turn_id: str | None = None
    detected_language: Literal["en", "hi", "mixed", "unknown"] | None = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Speech text must not be blank.")
        return value


class CourtroomSessionResponse(BaseModel):
    id: UUID
    case_id: UUID
    status: CourtroomStatus
    position: CourtroomPosition
    rounds: list[dict[str, Any]] = Field(default_factory=list)
    voice_preferences: dict[str, Any] | None = None
    session_config: dict[str, Any] | None = None
    evaluation: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class CourtroomReportResponse(BaseModel):
    application_name: str
    title: str
    report_status: Literal["complete", "incomplete"]
    generated_at: datetime
    evaluation_at: datetime | None = None
    case: dict[str, Any]
    session: dict[str, Any]
    executive_summary: list[str] = Field(default_factory=list)
    hearing_summary: dict[str, Any] = Field(default_factory=dict)
    hearing_turns: list[dict[str, Any]] = Field(default_factory=list)
    agents: dict[str, Any] = Field(default_factory=dict)
    evidence_register: list[dict[str, Any]] = Field(default_factory=list)
    findings: dict[str, list[str]] = Field(default_factory=dict)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[dict[str, Any]] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str


class CourtroomQACheck(BaseModel):
    key: str
    name: str
    result: Literal["passed", "warning", "failed", "not_checked", "unable_to_determine"]
    explanation: str
    related_reference: str | None = None
    checked_at: datetime | None = None
    corrective_action: str | None = None


class CourtroomAuditEvent(BaseModel):
    id: UUID
    action: str
    created_at: datetime
    actor_id: UUID | None = None
    status: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


class CourtroomQAResponse(BaseModel):
    case_id: UUID
    session_id: UUID
    session_status: CourtroomStatus
    evaluation_id: str | None = None
    evaluation_status: str | None = None
    evaluation_at: datetime | None = None
    checks: list[CourtroomQACheck] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    audit_events: list[CourtroomAuditEvent] = Field(default_factory=list)
    disclaimer: str
