from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class IssueAssessment(BaseModel):
    model_config = ConfigDict(extra="ignore")
    issue: str
    primary_position: str
    opposing_position: str
    assessment: str
    unresolved: list[str] = Field(default_factory=list)


class NyayaResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    case_id: Optional[str] = None
    round_number: int = 1
    order_status: str = "PROCEED_TO_ROUND_2"
    issues_assessed: list[IssueAssessment] = Field(default_factory=list)
    overall_assessment: str = ""
    bench_questions: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    language: str = "en"
    simulation_disclaimer: str = "Simulated educational assessment, not a real judicial decision."