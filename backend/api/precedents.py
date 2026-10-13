"""Authenticated API routes for legal precedent retrieval."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    PrecedentPredictor,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.precedents.inference.remote_predictor import (
    RemotePrecedentPredictor,
)
from backend.ml.precedents.src.schemas import PrecedentRequest
from backend.ml.precedents.src.service import PrecedentService


router = APIRouter(
    prefix="/api/v1/precedents",
    tags=["Legal Precedents"],
)


class PrecedentAPIRequest(BaseModel):
    """Validated HTTP request for legal precedent retrieval."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=10_000)
    language: str | None = Field(default=None, max_length=20)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Legal query must not be empty.")
        return value

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Language must not be empty when provided.")
        return value


class PrecedentAPIResult(BaseModel):
    """A retrieved legal precedent."""

    case_id: str
    title: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    citation: str | None = None
    source_url: str | None = None
    supporting_text: str | None = None


class PrecedentAPIResponse(BaseModel):
    """Ranked precedents and retrieval model metadata."""

    results: list[PrecedentAPIResult]
    model_name: str
    model_version: str


def get_precedent_service() -> PrecedentService:
    """Create a service backed by remote inference."""

    predictor: PrecedentPredictor = RemotePrecedentPredictor()
    return PrecedentService(predictor)


@router.post(
    "/search",
    response_model=PrecedentAPIResponse,
    status_code=status.HTTP_200_OK,
)
def search_precedents(
    payload: PrecedentAPIRequest,
    user: User = Depends(get_current_user),
    service: PrecedentService = Depends(get_precedent_service),
) -> PrecedentAPIResponse:
    """Retrieve ranked precedents for a legal query."""

    request = PrecedentRequest(
        query=payload.query,
        language=payload.language,
        top_k=payload.top_k,
    )

    try:
        result = service.retrieve(request)

    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Precedent retrieval is currently unavailable.",
        ) from exc

    except RemoteInferenceTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote precedent provider timed out.",
        ) from exc

    except RemoteInferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The remote precedent provider failed.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Legal precedent retrieval failed.",
        ) from exc

    return PrecedentAPIResponse(
        results=[
            PrecedentAPIResult(
                case_id=item.case_id,
                title=item.title,
                relevance_score=item.relevance_score,
                citation=item.citation,
                source_url=item.source_url,
                supporting_text=item.supporting_text,
            )
            for item in result.results
        ],
        model_name=result.model_name,
        model_version=result.model_version,
    )