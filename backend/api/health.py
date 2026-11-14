from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.session import get_db
from backend.rag.llm.llm_provider import OpenAICompatibleLLM

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health():
    return {"status": "healthy"}


@router.get("/db")
async def database_health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {"status": "healthy", "database": "connected"}


@router.get("/llm")
async def llm_health():
    try:
        llm = OpenAICompatibleLLM()
        ok = await llm.health_check()
    except Exception as exc:  # noqa: BLE001
        return {"status": "unhealthy", "error": str(exc)}
    return {"status": "healthy" if ok else "unhealthy", "provider": "localai"}
