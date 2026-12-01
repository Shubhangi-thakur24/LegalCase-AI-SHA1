"""Courtroom voice simulation endpoints and session management."""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends

from backend.core.config import get_settings
from backend.core.dependencies import get_current_user
from backend.courtroom.tools import COURTROOM_FUNCTION_DECLARATIONS
from backend.database.models import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/courtroom/voice", tags=["Courtroom Voice"])


async def cleanup_voice_sessions() -> None:
    """Clean up open audio streaming sessions on shutdown."""
    logger.info("Cleaning up courtroom voice sessions...")


@router.get("/status")
async def voice_status(user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Check voice processing provider availability and Gemini Live API engine capabilities."""
    settings = get_settings()
    has_api_key = bool(settings.gemini_api_key)
    live_model = getattr(settings, "gemini_live_model", "gemini-3.8-live")
    live_voice = getattr(settings, "gemini_live_voice", "Puck")

    return {
        "status": "available" if has_api_key else "configuration_required",
        "engine": "gemini_live_api",
        "model": live_model,
        "voice": live_voice,
        "features": {
            "bidirectional_audio": True,
            "non_blocking_tools": True,
            "live_transcription": True,
            "hybrid_vad": True,
            "audio_input_format": "audio/pcm;rate=16000",
            "audio_output_format": "audio/pcm;rate=24000",
        },
        "courtroom_participants": [
            {"role": "judge", "agent": "courtroom_nyaya", "description": "Presiding High Court Bench"},
            {"role": "opposing_counsel", "agent": "courtroom_vakil", "description": "Senior Advocate Opposing Counsel"},
            {"role": "witness", "agent": "courtroom_sakshi", "description": "Investigating Officer / Witness on Record"},
            {"role": "clerk", "agent": "courtroom_tula", "description": "Court Reader / Stenographer"},
            {"role": "counsel", "agent": "user", "description": "Advocate for Petitioner / Respondent"},
        ],
    }


@router.get("/tools")
async def list_courtroom_tools(user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """List available non-blocking function calling tools for the Gemini Live courtroom agent."""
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
