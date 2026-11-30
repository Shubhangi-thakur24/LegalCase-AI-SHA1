from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class DimensionScore(BaseModel):
    model_config = ConfigDict(extra="ignore")
    dimension: str
    score: int
    max_score: int = 5
    justification: str
    assessable: bool = True
    deficiencies: list[str] = Field(default_factory=list)


class TulaResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    case_id: Optional[str] = None
    user_role: str = "petitioner"
    evaluation_status: str = "complete"
    dimension_scores: list[DimensionScore] = Field(default_factory=list)
    overall_score: Optional[int] = None
    overall_score_explanation: str = ""
    round_by_round_analysis: list[dict[str, Any]] = Field(default_factory=list)
    judgment_clarity_additions: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    unaddressed_issues: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    unverified_authorities: list[str] = Field(default_factory=list)
    unresolved_contradictions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommended_improvements: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    language: str = "en"
    simulation_disclaimer: str = "Evaluation of a simulated hearing, not an authoritative legal judgment."