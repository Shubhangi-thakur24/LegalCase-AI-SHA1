"""Real-time AI chat streaming API module.

Provides Server-Sent Events (SSE) streaming endpoints for interactive chat
with cases, legal documents, and research precedents.
"""

from __future__ import annotations

import json
import logging
import time
from typing import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import User
from backend.database.session import get_db
from backend.schemas.case_chat import CaseChatRequest

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Chat Stream"])


@router.get("/api/v1/chat/stream/status")
@router.get("/chat/stream/status")
async def stream_status() -> dict[str, str]:
    """Check SSE chat stream endpoint readiness."""
    return {"status": "ready", "protocol": "text/event-stream"}


@router.post(
    "/api/v1/chat/stream",
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/chat/stream",
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute")
async def stream_generic_chat(
    request: Request,
    payload: CaseChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream AI legal response tokens via SSE."""
    from backend.rag.llm.llm_factory import LLMFactory

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            llm = LLMFactory.create()
            yield f"event: citations\ndata: {json.dumps([])}\n\n"

            system_prompt = (
                "You are LegalCase AI, an expert bilingual (English/Hindi) legal intelligence assistant "
                "specialized in Indian law (BNS, BNSS, BSA, IPC, CrPC, IEA, Constitution of India, and Supreme Court jurisprudence). "
                "Answer the legal query thoroughly, citing relevant statutory sections and landmark precedents."
            )
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": payload.query},
            ]

            streamed = False
            if hasattr(llm, "stream_with_messages"):
                async for chunk in llm.stream_with_messages(messages):
                    if chunk:
                        streamed = True
                        yield f"event: token\ndata: {json.dumps({'delta': chunk})}\n\n"
            elif hasattr(llm, "stream_complete"):
                async for chunk in llm.stream_complete(payload.query):
                    delta = getattr(chunk, "delta", None) or str(chunk)
                    streamed = True
                    yield f"event: token\ndata: {json.dumps({'delta': delta})}\n\n"

            if not streamed:
                if hasattr(llm, "generate_with_messages"):
                    answer = await llm.generate_with_messages(messages)
                elif hasattr(llm, "complete"):
                    resp = await llm.complete(payload.query)
                    answer = getattr(resp, "content", None) or str(resp)
                else:
                    answer = await llm.generate(payload.query)
                for word in str(answer).split(" "):
                    yield f"event: token\ndata: {json.dumps({'delta': word + ' '})}\n\n"

            yield "event: done\ndata: [DONE]\n\n"
        except Exception as exc:
            logger.exception("Error during chat stream generation")
            yield f"event: error\ndata: {json.dumps({'error': str(exc)})}\n\n"
            yield "event: done\ndata: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
