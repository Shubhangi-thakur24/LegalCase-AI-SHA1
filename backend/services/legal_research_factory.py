"""Factory for the shared legal research service.

The research service is built once and reused. It shares the embedding
model, the lexical index and the Qdrant client with the case-chat
pipeline so a second copy of the model is never loaded.
"""

import asyncio
from fastapi import HTTPException, Request, status

from backend.legal_research.service import LegalResearchService
from backend.services.case_chat_factory import get_case_chat_service

_research_lock = asyncio.Lock()


async def get_legal_research_service(request: Request) -> LegalResearchService:
    """Return the cached legal research service or initialize it once."""

    app = request.app
    app_state = app.state

    service = getattr(app_state, "legal_research_service", None)

    if service is not None:
        return service

    async with _research_lock:
        service = getattr(app_state, "legal_research_service", None)
        if service is not None:
            return service

        if not getattr(app_state, "qdrant_available", False):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Legal document retrieval is currently unavailable.",
            )

        qdrant_client = getattr(app_state, "qdrant_client", None)

        if qdrant_client is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Legal document retrieval is not initialized.",
            )

        try:
            # The chat pipeline owns the shared embedding model and the
            # lexical index. Building it first keeps a single copy of each.
            await get_case_chat_service(request)

            service = LegalResearchService(
                qdrant_client=qdrant_client,
                embedding_service=getattr(app_state, "embedding_service", None),
                keyword_search=getattr(app_state, "keyword_search", None),
            )

            app_state.legal_research_service = service

            return service

        except HTTPException:
            raise

        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Legal document retrieval could not be initialized.",
            ) from exc