
"""Authenticated API routes for legal document classification."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.ml.classification.inference.predictor import (
    ClassificationPredictor,
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteClassificationPredictor,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)
from backend.ml.classification.src.service import ClassificationService


router = APIRouter(
    prefix="/api/v1/classification",
    tags=["Classification"],
)


class ClassificationAPIRequest(BaseModel):
    """Validated HTTP request for document classification."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1_000_000)
    filename: Optional[str] = Field(default=None, max_length=255)
    language: Optional[str] = Field(default=None, max_length=20)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Document text must not be empty.")
        return value


class ClassificationAPIResponse(BaseModel):
    """Classification result returned by the API."""

    label: str
    confidence: float = Field(ge=0.0, le=1.0)
    model_version: str
    needs_review: bool
    explanation: Optional[str] = None


def get_classification_service() -> ClassificationService:
    """Create the remote inference service without loading model weights."""

    predictor: ClassificationPredictor = RemoteClassificationPredictor()
    return ClassificationService(predictor)


@router.post(
    "/predict",
    response_model=ClassificationAPIResponse,
    status_code=status.HTTP_200_OK,
)
def predict_document_category(
    payload: ClassificationAPIRequest,
    user: User = Depends(get_current_user),
    service: ClassificationService = Depends(get_classification_service),
) -> ClassificationAPIResponse:
    """Classify normalized legal document text."""

    classification_request = ClassificationRequest(
        text=payload.text,
        filename=payload.filename,
        language=payload.language,
    )

    try:
        result = service.classify(classification_request)

    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Classification inference is currently unavailable.",
        ) from exc

    except RemoteInferenceTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote classification provider timed out.",
        ) from exc

    except RemoteInferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The remote classification provider failed.",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document classification failed.",
        ) from exc

    return ClassificationAPIResponse(
        label=result.label,
        confidence=result.confidence,
        model_version=result.model_version,
        needs_review=result.needs_review,
        explanation=result.explanation,
    )
