
"""Authenticated API routes for legal named entity recognition."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.ml.ner.inference.predictor import (
    ModelNotAvailableError,
    RemoteNERError,
    RemoteNERTimeoutError,
)
from backend.ml.ner.inference.remote_predictor import RemoteNERPredictor
from backend.ml.ner.src.schemas import NERRequest, NERResult
from backend.ml.ner.src.service import NERService
import os

from backend.ml.ner.configs.dependencies import get_ner_config

router = APIRouter(
    prefix="/api/v1/ner",
    tags=["Legal Named Entity Recognition"],
)


class NERAPIRequest(BaseModel):
    """Validated HTTP request for legal entity extraction."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1_000_000)
    language: str | None = Field(default=None, max_length=20)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Document text must not be empty.")
        return value

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Language must not be empty.")
        return value


class NEREntityResponse(BaseModel):
    """A legal entity extracted from the input text."""

    text: str
    label: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class NERAPIResponse(BaseModel):
    """NER result returned by the API."""

    entities: list[NEREntityResponse]
    model_version: str
    needs_review: bool


def get_ner_service() -> NERService:
    config = get_ner_config()

    inference_url = os.getenv(
        config.inference.environment_variable,
        "",
    )

    predictor = RemoteNERPredictor(
        inference_url=inference_url,
        timeout_seconds=config.inference.timeout_seconds,
    )

    return NERService(predictor)

@router.post(
    "/extract",
    response_model=NERAPIResponse,
    status_code=status.HTTP_200_OK,
)
def extract_legal_entities(
    payload: NERAPIRequest,
    user: User = Depends(get_current_user),
    service: NERService = Depends(get_ner_service),
) -> NERAPIResponse:
    """Extract legal entities from Hindi, English, or Hinglish text."""

    ner_request = NERRequest(
        text=payload.text,
        language=payload.language,
    )

    try:
        result: NERResult = service.extract_entities(ner_request)

    except ModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="NER inference is currently unavailable.",
        ) from exc

    except RemoteNERTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote NER provider timed out.",
        ) from exc

    except RemoteNERError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The remote NER provider failed.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Legal entity extraction failed.",
        ) from exc

    return NERAPIResponse(
        entities=[
            NEREntityResponse(
                text=entity.text,
                label=entity.label,
                start=entity.start,
                end=entity.end,
                confidence=entity.confidence,
            )
            for entity in result.entities
        ],
        model_version=result.model_version,
        needs_review=result.needs_review,
    )

