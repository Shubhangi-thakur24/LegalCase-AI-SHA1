
"""Case management, AI case drafting, and evidence-grounded case chat."""

import logging
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Case, CaseAccess, Document, User
from backend.database.session import get_db
from backend.schemas.ai_case import (
    AICaseDraftRequest,
    AICaseDraftResponse,
)
from backend.schemas.case import CaseCreate, CaseResponse, CaseUpdate
from backend.schemas.case_chat import (
    CaseChatCitation,
    CaseChatRequest,
    CaseChatResponse,
)
from backend.services.ai_case_draft import (
    AICaseDraftError,
    generate_case_draft,
)
from backend.services.case_chat_factory import get_case_chat_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Cases"],
)


def normalize_optional_text(value: str | None) -> str | None:
    """Trim optional text and convert blank strings to None."""
    if value is None:
        return None

    value = value.strip()
    return value or None


def serialize_case(case: Case) -> CaseResponse:
    """Convert a SQLAlchemy case model into its API response."""
    return CaseResponse.model_validate(case)


def safe_positive_int(value: object, default: int = 1) -> int:
    """Return a positive integer without accepting booleans."""
    if isinstance(value, bool):
        return default

    if isinstance(value, int) and value > 0:
        return value

    if isinstance(value, str):
        try:
            parsed = int(value)
            return parsed if parsed > 0 else default
        except ValueError:
            pass

    return default


def safe_score(value: object) -> float:
    """Convert a retrieval score to a finite float."""
    import math

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0

    result = float(value)
    return result if math.isfinite(result) else 0.0


# ---------------------------------------------------------------------
# CREATE CASE
# ---------------------------------------------------------------------

@router.post(
    "",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def create_case(
    request: Request,
    payload: CaseCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    """Create a legal case owned by the authenticated user."""

    title = payload.title.strip()

    if not title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Case title cannot be empty.",
        )

    case = Case(
        owner_id=user.id,
        title=title,
        description=normalize_optional_text(payload.description),
        case_type=normalize_optional_text(payload.case_type),
        court_name=normalize_optional_text(payload.court_name),
        case_number=normalize_optional_text(payload.case_number),
        parties=normalize_optional_text(payload.parties),
        facts=normalize_optional_text(payload.facts),
        legal_issues=normalize_optional_text(payload.legal_issues),
        filing_date=payload.filing_date,
        incident_date=payload.incident_date,
    )

    try:
        db.add(case)
        await db.commit()
        await db.refresh(case)

    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to create case.")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create the case. Please try again.",
        ) from exc

    return serialize_case(case)


# ---------------------------------------------------------------------
# AI CASE DRAFT
# ---------------------------------------------------------------------

@router.post(
    "/ai-draft",
    response_model=AICaseDraftResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("5/minute")
async def create_case_ai_draft(
    request: Request,
    payload: AICaseDraftRequest,
    user: User = Depends(get_current_user),
) -> AICaseDraftResponse:
    """Generate an editable case draft without saving it."""

    try:
        return await generate_case_draft(payload)

    except AICaseDraftError as exc:
        logger.warning("AI case-draft generation is unavailable.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI case drafting is temporarily unavailable.",
        ) from exc


# ---------------------------------------------------------------------
# LIST CASES
# ---------------------------------------------------------------------

@router.get(
    "",
    response_model=list[CaseResponse],
)
@limiter.limit("30/minute")
async def list_cases(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CaseResponse]:
    """List cases owned by or shared with the authenticated user."""

    shared_case_ids = select(CaseAccess.case_id).where(
        CaseAccess.user_id == user.id,
        CaseAccess.revoked_at.is_(None),
    )

    result = await db.scalars(
        select(Case)
        .where(
            or_(
                Case.owner_id == user.id,
                Case.id.in_(shared_case_ids),
            )
        )
        .order_by(Case.updated_at.desc())
    )

    return [serialize_case(case) for case in result.all()]


# ---------------------------------------------------------------------
# GET CASE
# ---------------------------------------------------------------------

@router.get(
    "/{case_id}",
    response_model=CaseResponse,
)
@limiter.limit("30/minute")
async def get_case(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    """Retrieve a case after checking access permissions."""

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    return serialize_case(case)


# ---------------------------------------------------------------------
# AI CASE CHAT
# ---------------------------------------------------------------------

@router.post(
    "/{case_id}/chat",
    response_model=CaseChatResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def chat_with_case(
    request: Request,
    case_id: UUID,
    payload: CaseChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseChatResponse:
    """
    Answer a question using evidence from processed documents in an
    authorized case. Return verifiable citations when possible.
    """

    # 1. Authorize access before retrieving any private case information.
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    # 2. Retrieve documents belonging exclusively to this case.
    document_result = await db.scalars(
        select(Document).where(Document.case_id == case_id)
    )

    documents = list(document_result.all())

    processed_documents = {
        str(document.id): document
        for document in documents
        if document.status in {"PROCESSED", "REVIEW_REQUIRED"}
        and isinstance(document.normalized_text, str)
        and document.normalized_text.strip()
    }

    # 3. Do not generate legal answers without processed evidence.
    if not processed_documents:
        return CaseChatResponse(
            query=payload.query,
            answer=(
                "No processed documents with extracted text are available "
                "in this case. Process a document before asking questions."
            ),
            citations=[],
            evidence_found=False,
            warnings=["NO_PROCESSED_DOCUMENTS"],
        )

    allowed_document_ids = set(processed_documents.keys())

    # 4. Resolve the shared chat service and execute asynchronous RAG.
    try:
        service = get_case_chat_service(request)

        answer, results = await service.answer(
            query=payload.query,
            case_id=str(case_id),
            allowed_document_ids=allowed_document_ids,
            language=payload.language,
            top_k=payload.top_k,
        )

    except HTTPException:
        raise

    except (RuntimeError, ValueError) as exc:
        logger.warning(
            "Case-chat service unavailable for case %s.",
            case_id,
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Case chat is temporarily unavailable.",
        ) from exc

    except Exception as exc:
        logger.exception("Case-chat request failed.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve evidence or generate a case answer.",
        ) from exc

    # Validate the service response before building citations.
    if not isinstance(answer, str):
        logger.error("Case-chat service returned an invalid answer type.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service returned an invalid response.",
        )

    if not isinstance(results, (list, tuple)):
        logger.error("Case-chat service returned invalid retrieval results.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service returned invalid evidence.",
        )

    # 5. Build citations only from documents belonging to this case.
    citations: list[CaseChatCitation] = []
    warnings: list[str] = []

    for item in results:
        if not isinstance(item, dict):
            continue

        document_id = str(item.get("document_id") or "")
        document = processed_documents.get(document_id)

        # Never return evidence outside the authorized case's document set.
        if document is None:
            continue

        quote = item.get("text")

        if not isinstance(quote, str):
            continue

        quote = quote.strip()

        if not quote:
            continue

        source_text = document.normalized_text or ""
        start_char = source_text.find(quote)

        if start_char >= 0:
            end_char = start_char + len(quote)
            line_start = source_text.count(
                "\n", 0, start_char
            ) + 1
            line_end = source_text.count(
                "\n", 0, end_char
            ) + 1
        else:
            start_char = None
            end_char = None
            line_start = None
            line_end = None

        page_number = safe_positive_int(item.get("page_number"), default=1)

        paragraph_index = item.get("paragraph_index")
        if (
            isinstance(paragraph_index, bool)
            or not isinstance(paragraph_index, int)
            or paragraph_index < 0
        ):
            paragraph_index = None

        citations.append(
            CaseChatCitation(
                source_ref=item.get("source_ref") or f"S{len(citations) + 1}",
                document_id=document_id,
                filename=document.filename,
                page_number=page_number,
                paragraph_index=paragraph_index,
                quote=quote[:4000],
                score=safe_score(item.get("score")),
                start_char=start_char,
                end_char=end_char,
                line_start=line_start,
                line_end=line_end,
            )
        )

        if len(citations) >= payload.top_k:
            break

    # 6. Be explicit when evidence or exact citation offsets are missing.
    if not results:
        warnings.append("INSUFFICIENT_EVIDENCE")

    if results and not citations:
        warnings.append("NO_VERIFIABLE_SOURCE_REFERENCES")

    if any(
        citation.start_char is None
        for citation in citations
    ):
        warnings.append("SOME_CITATION_OFFSETS_UNAVAILABLE")

    return CaseChatResponse(
        query=payload.query,
        answer=answer,
        citations=citations,
        evidence_found=bool(citations),
        warnings=warnings,
    )


# ---------------------------------------------------------------------
# UPDATE CASE
# ---------------------------------------------------------------------

@router.patch(
    "/{case_id}",
    response_model=CaseResponse,
)
@limiter.limit("20/minute")
async def update_case(
    request: Request,
    case_id: UUID,
    payload: CaseUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    """Update a case when the user has editor permissions."""

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update.",
        )

    if "title" in changes:
        title = changes["title"]

        if not isinstance(title, str) or not title.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Case title cannot be empty.",
            )

        changes["title"] = title.strip()

    optional_text_fields = {
        "description",
        "case_type",
        "court_name",
        "case_number",
        "parties",
        "facts",
        "legal_issues",
    }

    for field in optional_text_fields.intersection(changes):
        changes[field] = normalize_optional_text(changes[field])

    try:
        for field, value in changes.items():
            setattr(case, field, value)

        await db.commit()
        await db.refresh(case)

    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to update case %s.", case_id)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update the case. Please try again.",
        ) from exc

    return serialize_case(case)


# ---------------------------------------------------------------------
# DELETE CASE
# ---------------------------------------------------------------------

@router.delete(
    "/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("10/minute")
async def delete_case(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a case owned by the authenticated user."""

    case = await db.scalar(
        select(Case).where(
            Case.id == case_id,
            Case.owner_id == user.id,
        )
    )

    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found.",
        )

    try:
        await db.delete(case)
        await db.commit()

    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Failed to delete case %s.", case_id)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete the case. Please try again.",
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)