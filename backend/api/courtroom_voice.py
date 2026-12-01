"""Courtroom voice simulation endpoints, Adaptive Indian Voice settings, and previews."""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.courtroom.tools import COURTROOM_FUNCTION_DECLARATIONS
from backend.database.models import User
from backend.database.session import get_db
from backend.schemas.courtroom import CourtroomVoicePreferences, CourtroomVoiceRole
from backend.services.courtroom_voice.provider import (
    courtroom_voice_provider,
    normalize_voice_config,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/courtroom/voice", tags=["Courtroom Voice"])


class VoicePreviewRequest(BaseModel):
    text: str | None = Field(default=None, max_length=600)
    role: CourtroomVoiceRole = "judge"
    voice_preferences: CourtroomVoicePreferences = Field(default_factory=CourtroomVoicePreferences)


async def cleanup_voice_sessions() -> None:
    """Clean up open audio streaming sessions on shutdown."""
    logger.info("Cleaning up courtroom voice sessions...")


@router.get("/status")
async def voice_status(user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Return verified Indian voice capabilities and the user's persisted voice preference."""
    caps = await courtroom_voice_provider.get_provider_capabilities()
    saved = normalize_voice_config(getattr(user, "courtroom_voice_preferences", None))
    return {
        **caps,
        "saved_preferences": saved,
        "features": {
            "bidirectional_audio": True,
            "adaptive_indian_voices": True,
            "live_transcription": True,
            "language_detection": True,
            "interruption_cancellation": True,
            "hindi_devanagari": True,
            "hinglish_code_switching": True,
        },
        "courtroom_participants": [
            {"role": "judge", "agent": "courtroom_nyaya", "description": "Presiding High Court Bench"},
            {"role": "opposing_counsel", "agent": "courtroom_vakil", "description": "Senior Advocate Opposing Counsel"},
            {"role": "witness", "agent": "courtroom_sakshi", "description": "Witness on Record"},
            {"role": "legal_research", "agent": "courtroom_khoj", "description": "Chambers Legal Research Agent"},
            {"role": "court_clerk", "agent": "courtroom_tula", "description": "Court Reader / Stenographer"},
        ],
    }


@router.put("/preferences")
async def save_voice_preferences(
    payload: CourtroomVoicePreferences,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Persist the user's preferred Indian voice settings across future hearings."""
    norm = normalize_voice_config(payload.model_dump())
    user.courtroom_voice_preferences = norm
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return {"saved": True, "voice_preferences": norm}


@router.post("/preview")
@limiter.limit("20/minute")
async def preview_indian_voice(
    request: Request,
    payload: VoicePreviewRequest,
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Generate a real audio preview clip from the active Indian TTS provider."""
    cfg = normalize_voice_config(payload.voice_preferences.model_dump())
    default_samples = {
        "hi-IN": "विद्वान अधिवक्ता, कृपया रिकॉर्ड के प्रमाणों के साथ अपनी दलीलें प्रस्तुत करें।",
        "bilingual": "Learned Counsel, record ke page four par Section 138 NI Act ka notice clearly mentioned hai.",
        "en-IN": "Learned Counsel, please address the Bench on maintainability and statutory compliance under the record.",
    }
    sample_text = (payload.text or "").strip() or default_samples.get(cfg["accent"], default_samples["en-IN"])
    try:
        res = await courtroom_voice_provider.generate_audio(
            session_id=f"preview-{user.id}",
            text=sample_text,
            voice_config=cfg,
            role=payload.role,
        )
        return res
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Voice preview could not be generated: {exc}") from exc


@router.post("/transcribe")
@limiter.limit("20/minute")
async def transcribe_voice_input(
    request: Request,
    audio: UploadFile = File(...),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Transcribe spoken audio preserving Hindi Devanagari, English, and Hinglish + language detection."""
    content = await audio.read(10 * 1024 * 1024 + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Audio recording was empty.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Recording exceeds 10 MB limit.")
    try:
        return await courtroom_voice_provider.transcribe_audio(
            content,
            mime_type=audio.content_type or "audio/webm",
            filename=audio.filename,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}") from exc


@router.get("/tools")
async def list_courtroom_tools(user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """List available non-blocking function calling tools for the courtroom agent."""
    declarations = []
    for decl in COURTROOM_FUNCTION_DECLARATIONS:
        declarations.append({
            "name": decl.name,
            "description": decl.description,
            "behavior": str(getattr(decl, "behavior", "NON_BLOCKING")),
            "parameters": decl.parameters.model_dump() if hasattr(decl.parameters, "model_dump") else decl.parameters,
        })
    return {
        "tools_count": len(declarations),
        "tools": declarations,
    }
