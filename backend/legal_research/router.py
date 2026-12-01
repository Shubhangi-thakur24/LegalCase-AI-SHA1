"""API router for legal research."""

from fastapi import APIRouter, HTTPException

from .service import LegalResearchService
from .schemas import ResearchQuery, ResearchResult

router = APIRouter(prefix="/legal-research", tags=["legal-research"])

service = LegalResearchService()


@router.post("/search", response_model=ResearchResult)
async def search(request: ResearchQuery):
    try:
        result = await service.search(
            request.query,
            case_id=request.case_id,
            allowed_document_ids=request.allowed_document_ids,
            language=request.language,
            top_k=request.top_k,
            include_graph=request.include_graph,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/answer", response_model=ResearchResult)
async def answer(request: ResearchQuery):
    try:
        result = await service.answer(
            request.query,
            case_id=request.case_id,
            allowed_document_ids=request.allowed_document_ids,
            language=request.language,
            top_k=request.top_k,
            include_graph=request.include_graph,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health():
    return {"status": "ok", "module": "legal_research"}
