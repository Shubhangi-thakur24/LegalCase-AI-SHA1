"""The API of the official legal content explorer.

The explorer reads. It does not write to any case unless a reader asks
it to import a document, and when that happens the import is checked
against the case access rules first and is recorded in the case's
import ledger.

Every response says where the material came from. A record served by a
third-party provider is labelled as such, a record that is only linked
to an official portal says that the explorer holds no copy of it, and
a record whose legal status has not been checked against a dated
notification is not presented as verified.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import LegalSourceImport, User
from backend.database.session import get_db
from backend.legal_sources.acquisition.import_service import (
    ImportFailed,
    ImportNotPermitted,
    import_source_document,
    list_case_imports,
)
from backend.legal_sources.adapters import get_adapter
from backend.legal_sources.registry import get_source, list_sources
from backend.legal_sources.schemas import (
    ImportDocumentRequest,
    ImportState,
    SearchFilters,
    SourceSearchRequest,
)
from backend.legal_sources.settings import (
    enabled_source_ids,
    is_source_enabled,
    set_source_enabled,
)
from backend.schemas.legal_sources import (
    LegalSourceContentResponse,
    LegalSourceDocumentResponse,
    LegalSourceImportListResponse,
    LegalSourceImportResponse,
    LegalSourceListResponse,
    LegalSourceResponse,
    LegalSourceSearchResponse,
    LegalSourceSettingsResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/legal-sources",
    tags=["Legal Content Explorer"],
)

# The role values that may change a source's availability. The
# application's user table carries a role, so an operator promotes an
# account by setting it.
ADMIN_ROLES = {"SUPER_ADMIN"}


def _require_admin(user: User) -> None:
    """Refuse the request unless the user is the super-administrator."""

    if (user.role or "").strip().upper() not in ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Only the super-administrator may change which legal sources are "
                "available."
            ),
        )


def _filters_from_request(
    payload: SourceSearchRequest,
) -> SearchFilters:
    """Return the filters a search request asks for."""

    return SearchFilters(
        language=payload.language,
        document_type=payload.document_type,
        court=payload.court,
        year=payload.year,
        year_from=payload.year_from,
        year_to=payload.year_to,
        date_from=payload.date_from,
        date_to=payload.date_to,
    )


def _import_response(row: LegalSourceImport) -> LegalSourceImportResponse:
    """Return the API shape of one import ledger row."""

    return LegalSourceImportResponse(
        import_id=str(row.id),
        source_id=row.source_id,
        source_document_id=row.source_document_id,
        source_document_title=row.title or "",
        state=ImportState(row.state),
        case_id=str(row.case_id),
        document_id=str(row.document_id) if row.document_id else None,
        checksum=row.checksum,
        provenance=dict(row.provenance or {}),
        warnings=list(row.warnings or []),
        error=row.error,
        steps=list(row.steps or []),
    )


@router.get(
    "",
    response_model=LegalSourceListResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def list_legal_sources(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceListResponse:
    """Return every registered source and its present condition."""

    enabled = await enabled_source_ids(db)
    enabled_set = set(enabled)

    responses: list[LegalSourceResponse] = []

    for descriptor in list_sources():
        adapter = get_adapter(descriptor.source_id)

        health = None

        if adapter is not None:
            try:
                health = await adapter.health_check()
            except Exception as exc:  # noqa: BLE001 - the reason is reported
                logger.warning(
                    "A legal source health check failed.",
                    extra={"source_id": descriptor.source_id},
                    exc_info=True,
                )
                health = None

        responses.append(
            LegalSourceResponse(
                source_id=descriptor.source_id,
                display_name=descriptor.display_name,
                provider_class=descriptor.provider_class,
                upstream_authority=descriptor.upstream_authority,
                base_url=descriptor.base_url,
                source_types=descriptor.source_types,
                languages=descriptor.languages,
                discovery_methods=[
                    method.value for method in descriptor.discovery_methods
                ],
                content_access=descriptor.content_access,
                permits_full_text_reading=descriptor.permits_full_text_reading,
                permits_import=(
                    descriptor.permits_local_reproduction
                    and descriptor.permits_indexing
                ),
                permits_redistribution=descriptor.permits_redistribution,
                verified_endpoints=descriptor.verified_endpoints,
                official_search_url=descriptor.official_search_url_template,
                max_page_size=descriptor.max_page_size,
                attribution=descriptor.attribution,
                notes=descriptor.notes,
                enabled=descriptor.source_id in enabled_set,
                health=health,
            )
        )

    return LegalSourceListResponse(
        sources=responses,
        enabled_source_ids=enabled,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


@router.post(
    "/search",
    response_model=LegalSourceSearchResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute")
async def search_legal_sources(
    request: Request,
    payload: SourceSearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceSearchResponse:
    """Search the legal sources and return what each of them reports.

    A source that cannot answer does not stop the search. Its failure
    is reported next to the results, so a reader can see which sources
    were searched and which were not.
    """

    available = await enabled_source_ids(db)

    if payload.source_ids:
        requested = [
            source_id
            for source_id in payload.source_ids
            if source_id in available
        ]
    else:
        requested = list(available)

    filters = _filters_from_request(payload)

    results = []
    searched: list[str] = []
    skipped: dict[str, str] = {}
    warnings: list[str] = []
    applied: list[str] = []
    unsupported: list[str] = []
    requested_filters: list[str] = []

    for source_id in available:
        if source_id not in requested:
            skipped[source_id] = "Not selected for this search."

    for source_id in requested:
        adapter = get_adapter(source_id)

        if adapter is None:
            skipped[source_id] = "The source has no adapter."
            continue

        try:
            page = await adapter.search(
                payload.query,
                filters=filters,
                page=payload.page,
                page_size=payload.page_size,
            )
        except Exception as exc:  # noqa: BLE001 - the reason is reported
            skipped[source_id] = str(exc)[:300]
            warnings.append(
                f"The source '{source_id}' did not answer the search: {exc}"
            )
            continue

        searched.append(source_id)
        results.extend(page.results)
        warnings.extend(page.warnings)

        for entry in page.applied_filters:
            if entry not in applied:
                applied.append(entry)

        for entry in page.unsupported_filters:
            if entry not in unsupported:
                unsupported.append(entry)

        for entry in page.requested_filters:
            if entry not in requested_filters:
                requested_filters.append(entry)

    return LegalSourceSearchResponse(
        query=payload.query,
        page=payload.page,
        page_size=payload.page_size,
        results=results,
        sources_searched=searched,
        sources_skipped=skipped,
        applied_filters=applied,
        unsupported_filters=unsupported,
        requested_filters=requested_filters,
        warnings=warnings,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )


@router.post("/agent/research/stream", status_code=status.HTTP_200_OK)
@limiter.limit("10/minute")
async def stream_legal_agent_research(
    request: Request,
    payload: SourceSearchRequest,
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Stream public legal-source research and non-sensitive progress steps."""
    from backend.legal_sources.agent.react_agent import run_react_loop

    async def events():
        async for event in run_react_loop(payload.query):
            yield event

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/{source_id}/document",
    response_model=LegalSourceDocumentResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def read_legal_source_document(
    request: Request,
    source_id: str,
    document_id: str = Query(..., min_length=1, max_length=500),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceDocumentResponse:
    """Return the description of one document in a registered source."""

    descriptor = get_source(source_id)

    if descriptor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="That legal source is not registered.",
        )

    if not await is_source_enabled(source_id, db):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That legal source is switched off.",
        )

    adapter = get_adapter(source_id)

    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That legal source cannot be read from here.",
        )

    try:
        document = await adapter.get_document(document_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:  # noqa: BLE001 - the reason is reported
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The source could not be read: {exc}",
        ) from exc

    return LegalSourceDocumentResponse(
        document=document,
        provider_class=document.provider_class,
        official_search_url=descriptor.official_search_url_template,
        permits_import=adapter.permits_import,
        import_state=ImportState.METADATA_AVAILABLE.value,
    )


@router.get(
    "/{source_id}/content",
    response_model=LegalSourceContentResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def read_legal_source_content(
    request: Request,
    source_id: str,
    document_id: str = Query(..., min_length=1, max_length=500),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceContentResponse:
    """Return the readable body of one document."""

    descriptor = get_source(source_id)

    if descriptor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="That legal source is not registered.",
        )

    if not await is_source_enabled(source_id, db):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That legal source is switched off.",
        )

    adapter = get_adapter(source_id)

    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That legal source cannot be read from here.",
        )

    try:
        content = await adapter.get_content(document_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:  # noqa: BLE001 - the reason is reported
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The source could not be read: {exc}",
        ) from exc

    return LegalSourceContentResponse(
        content=content,
        provider_class=descriptor.provider_class,
        attribution=descriptor.attribution,
        official_search_url=descriptor.official_search_url_template,
        permits_import=adapter.permits_import,
    )


@router.post(
    "/import",
    response_model=LegalSourceImportResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def import_legal_source_document(
    request: Request,
    payload: ImportDocumentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceImportResponse:
    """Bring one source document into one case and index it."""

    try:
        case_id = UUID(payload.case_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The case reference is not a valid identifier.",
        ) from exc

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    try:
        status_result = await import_source_document(
            source_id=payload.source_id,
            source_document_id=payload.source_document_id,
            case_id=case_id,
            user=user,
            db=db,
            request=request,
            title=payload.title,
            document_type=payload.document_type,
            note=payload.note,
        )
    except ImportNotPermitted as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ImportFailed as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The document could not be imported: {exc}",
        ) from exc

    return LegalSourceImportResponse(
        import_id=status_result.import_id,
        source_id=status_result.source_id,
        source_document_id=status_result.source_document_id,
        source_document_title=status_result.source_document_title,
        state=status_result.state,
        case_id=status_result.case_id,
        document_id=status_result.document_id,
        checksum=status_result.checksum,
        provenance=status_result.provenance,
        warnings=status_result.warnings,
        error=status_result.error,
        steps=[step.model_dump() for step in status_result.steps],
    )


@router.get(
    "/imports",
    response_model=LegalSourceImportListResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def list_legal_source_imports(
    request: Request,
    case_id: str = Query(..., min_length=1, max_length=64),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceImportListResponse:
    """Return the import ledger of one case."""

    try:
        parsed_case_id = UUID(case_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The case reference is not a valid identifier.",
        ) from exc

    await get_authorized_case(
        case_id=parsed_case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    imports = await list_case_imports(case_id=parsed_case_id, db=db)

    return LegalSourceImportListResponse(
        case_id=str(parsed_case_id),
        imports=[
            LegalSourceImportResponse(
                import_id=item.import_id,
                source_id=item.source_id,
                source_document_id=item.source_document_id,
                source_document_title=item.source_document_title,
                state=item.state,
                case_id=item.case_id,
                document_id=item.document_id,
                checksum=item.checksum,
                provenance=item.provenance,
                warnings=item.warnings,
                error=item.error,
                steps=[step.model_dump() for step in item.steps],
            )
            for item in imports
        ],
    )


@router.put(
    "/{source_id}/settings",
    response_model=LegalSourceSettingsResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def update_legal_source_settings(
    request: Request,
    source_id: str,
    enabled: bool = Query(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LegalSourceSettingsResponse:
    """Turn a registered source on or off."""

    _require_admin(user)

    try:
        setting = await set_source_enabled(
            source_id,
            enabled=enabled,
            user=user,
            db=db,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    logger.info(
        "A legal source was switched",
        extra={
            "operation": "legal_source_settings",
            "source_id": source_id,
            "enabled": enabled,
            "user_id": str(user.id),
        },
    )

    return LegalSourceSettingsResponse(
        source_id=setting.source_id,
        enabled=bool(setting.enabled),
        updated_at=setting.updated_at.isoformat() if setting.updated_at else None,
    )


@router.post("/translate", status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def translate_legal_source_text(
    request: Request,
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Translate legal source text between English and Hindi while preserving citations."""
    text = str(payload.get("text") or "").strip()
    target_language = str(payload.get("target_language") or "hi").strip().lower()
    if not text:
        raise HTTPException(status_code=422, detail="Text to translate must not be empty.")
    if target_language not in {"en", "hi"}:
        raise HTTPException(status_code=422, detail="target_language must be 'en' or 'hi'.")

    try:
        from backend.rag.llm.llm_factory import LLMFactory

        llm = LLMFactory.create()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Translation model is currently unavailable.") from exc

    target_name = "Hindi (Devanagari script)" if target_language == "hi" else "English"
    translated = await llm.generate_with_messages(
        [
            {
                "role": "system",
                "content": (
                    f"Translate the following Indian legal text accurately into {target_name}. "
                    "Preserve section numbers, article numbers, case citations, and party names accurately. "
                    "Return only the translated text."
                ),
            },
            {"role": "user", "content": text[:12000]},
        ]
    )
    return {"translated_text": (translated or "").strip(), "target_language": target_language}


@router.post("/summarize", status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def summarize_legal_source_text(
    request: Request,
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Summarize a legal source document or metadata excerpt using Gemini / configured LLM."""
    text = str(payload.get("text") or "").strip()
    title = str(payload.get("title") or "").strip()
    if not text and not title:
        raise HTTPException(status_code=422, detail="Text or title to summarize must not be empty.")

    try:
        from backend.rag.llm.llm_factory import LLMFactory

        llm = LLMFactory.create()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Gemini / LLM provider is currently unavailable.") from exc

    prompt_body = f"Title: {title}\n\n{text[:15000]}" if title else text[:15000]
    summary = await llm.generate_with_messages(
        [
            {
                "role": "system",
                "content": (
                    "Summarize the following Indian legal document clearly and concisely in structured form: "
                    "1) Core Principle / Holding, 2) Key Provisions Cited, 3) Practical Takeaway. "
                    "Only state facts present in the provided text; do not invent citations."
                ),
            },
            {"role": "user", "content": prompt_body},
        ]
    )
    return {"summary": (summary or "").strip()}


__all__ = ["router"]
