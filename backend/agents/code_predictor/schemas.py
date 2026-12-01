from __future__ import annotations

from pydantic import BaseModel, Field


class PredictedStatuteCode(BaseModel):
    primary_code: str
    counterpart_code: str = ""
    governing_regime: str
    offense_title: str
    satisfied_ingredients: list[str] = Field(default_factory=list)
    missing_ingredients: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    applicability_context: str = "Applicability depends on the offense date and statutory transition rules."


class PredictedPrecedent(BaseModel):
    case_title: str
    citation: str = "Citation pending verification"
    court: str = "Unknown"
    stance: str = "SUPPORTING"
    ratio_decidendi: str = ""
    distinguishing_or_applying_note: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    verification_status: str = "UNVERIFIED"


class CodeAndPrecedentPredictionOutput(BaseModel):
    document_id: str | None = None
    offense_date_detected: str | None = None
    governing_statutory_regime: str
    predicted_codes: list[PredictedStatuteCode] = Field(default_factory=list)
    predicted_precedents: list[PredictedPrecedent] = Field(default_factory=list)
