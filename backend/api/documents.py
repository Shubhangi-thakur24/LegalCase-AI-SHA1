
"""API endpoints for legal document management and intelligence."""

import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.classification import (
    ClassificationAPIResponse,
    get_classification_service,
)
from backend.api.precedents import (
    PrecedentAPIResponse,
    PrecedentAPIResult,
    get_precedent_service,
)
from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Document, User
from backend.database.session import get_db
from backend.documents.processing_service import process_stored_document
from backend.documents.storage import store_upload
from backend.legal_entity.factory import get_pehchaan_service
from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError as ClassificationModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError as ClassificationRemoteInferenceError,
    RemoteInferenceTimeoutError as ClassificationRemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import ClassificationRequest
from backend.ml.classification.src.service import ClassificationService
from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError as PrecedentModelNotAvailableError,
    RemoteInferenceError as PrecedentRemoteInferenceError,
    RemoteInferenceTimeoutError as PrecedentRemoteInferenceTimeoutError,
)
from backend.ml.precedents.src.schemas import PrecedentRequest
from backend.ml.precedents.src.service import PrecedentService
from backend.schemas.document import DocumentResponse
from backend.services.case_chat_factory import get_case_chat_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Documents"],
)




class DocumentPrecedentRequest(BaseModel):
    """Optional settings for retrieving precedents related to a document."""

    model_config = ConfigDict(extra="forbid")

    query: str | None = Field(
        default=None,
        min_length=1,
        max_length=10_000,
    )
    language: str | None = Field(
        default=None,
        max_length=20,
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Research query must not be empty.")
        return value

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Language must not be empty when provided.")
        return value




def _classification_service() -> Any:
    """Return the classification service, or nothing when it is not usable."""

    try:
        return get_classification_service()
    except Exception:  # noqa: BLE001 - the document is still processed
        logger.warning("The classification agent is not available.")
        return None


def _entity_service() -> Any:
    """Return the entity service, or nothing when it is not usable."""

    try:
        return get_pehchaan_service()
    except Exception:  # noqa: BLE001 - the document is still processed
        logger.warning("The entity agent is not available.")
        return None

@router.post(
    "/{case_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def upload_document(
    request: Request,
    case_id: UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Upload a document to a case owned by or shared with the user."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    stored = await store_upload(file)

    document = Document(
        case_id=case_id,
        uploaded_by=user.id,
        filename=stored.original_filename[:255],
        mime_type=stored.content_type[:100],
        file_size=stored.size_bytes,
        storage_path=str(stored.storage_path),
        status="UPLOADED",
    )

    try:
        db.add(document)
        await db.commit()
        await db.refresh(document)

    except Exception:
        await db.rollback()
        Path(stored.storage_path).unlink(missing_ok=True)
        raise

    return DocumentResponse.from_orm(document)



@router.post(
    "/{case_id}/documents/{document_id}/process",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def process_document_endpoint(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Extract and normalize text from an uploaded legal document."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    try:
        # Initialize or reuse the shared case-chat retrieval pipeline.
        get_case_chat_service(request)

        # Obtain the same instances used by case-chat retrieval.
        app_state = request.app.state

        embedding_service = app_state.embedding_service
        qdrant_store = app_state.qdrant_store
        keyword_search = app_state.keyword_search

        # The classification and the entity agent are optional.
        # When one of them is not available the document is still
        # processed and the missing answer is reported.
        classification_service = _classification_service()
        entity_service = _entity_service()

        processed_document = await process_stored_document(
            document_id=document_id,
            db=db,
            embedding_service=embedding_service,
            qdrant_store=qdrant_store,
            keyword_search=keyword_search,
            classification_service=classification_service,
            entity_service=entity_service,
        )
    except HTTPException:
        # Preserve intentional HTTP errors raised by the service factory.
        raise

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The stored document file is missing.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "The document could not be processed. "
                "Check its format and contents."
            ),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document processing failed.",
        ) from exc

    return DocumentResponse.from_orm(processed_document)



@router.post(
    "/{case_id}/documents/{document_id}/classify",
    response_model=ClassificationAPIResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def classify_stored_document(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: ClassificationService = Depends(get_classification_service),
) -> ClassificationAPIResponse:
    """Classify an extracted legal document using remote inference."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    if document.status not in {"PROCESSED", "REVIEW_REQUIRED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before classification.",
        )

    text = document.normalized_text

    if not text or not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The document has no extracted text to classify.",
        )

    classification_request = ClassificationRequest(
        text=text,
        filename=document.filename,
        language=document.language,
    )

    try:
        result = service.classify(classification_request)

    except ClassificationModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Classification inference is currently unavailable.",
        ) from exc

    except ClassificationRemoteInferenceTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote classification provider timed out.",
        ) from exc

    except ClassificationRemoteInferenceError as exc:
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




@router.post(
    "/{case_id}/documents/{document_id}/precedents",
    response_model=PrecedentAPIResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def retrieve_document_precedents(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    payload: DocumentPrecedentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: PrecedentService = Depends(get_precedent_service),
) -> PrecedentAPIResponse:
    """Retrieve legal precedents related to a processed legal document."""

    # Permit users who own the case or have an authorized viewing/editing role.
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    # Restrict document lookup to the specified case.
    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    # Precedent retrieval requires a successfully processed document.
    if document.status not in {"PROCESSED", "REVIEW_REQUIRED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before retrieving precedents.",
        )

    text = document.normalized_text

    if not text or not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The document has no extracted text for precedent retrieval.",
        )

    # Use the supplied research query, or fall back to document text.
    query = (
        payload.query
        if payload.query is not None
        else text.strip()[:10_000]
    )

    language = payload.language or document.language

    precedent_request = PrecedentRequest(
        query=query,
        language=language,
        top_k=payload.top_k,
    )

    try:
        result = service.retrieve(precedent_request)

    except PrecedentModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Precedent retrieval is currently unavailable.",
        ) from exc

    except PrecedentRemoteInferenceTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote precedent provider timed out.",
        ) from exc

    except PrecedentRemoteInferenceError as exc:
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
