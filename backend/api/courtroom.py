"""Persistent setup and read endpoints for case courtroom sessions."""

import logging
import base64
from typing import Any
from datetime import datetime, timezone
from uuid import UUID, uuid4
import inspect
import time

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, WebSocket, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Case, CourtroomSession, User
from backend.database.session import get_db
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.registry import get_agent
from backend.agents.schemas import AgentInput, AgentResult
from backend.schemas.courtroom import (
    CourtroomArgumentCreate,
    CourtroomReportResponse,
    CourtroomQAResponse,
    CourtroomSessionCreate,
    CourtroomSessionResponse,
    CourtroomSpeechRequest,
    CourtroomVoicePreferences,
)
from backend.services.courtroom_report import build_courtroom_report
from backend.services.courtroom_qa import build_courtroom_qa
from backend.services.courtroom_audit import add_courtroom_audit_event
from backend.services.courtroom_voice.provider import (
    courtroom_voice_provider,
    normalize_voice_config,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cases", tags=["Courtroom"])




async def _authorized_voice_session(case_id: UUID, session_id: UUID, user: User, db: AsyncSession) -> CourtroomSession:
    await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    session = await db.scalar(select(CourtroomSession).where(
        CourtroomSession.id == session_id,
        CourtroomSession.case_id == case_id,
        CourtroomSession.user_id == user.id,
    ))
    if session is None:
        raise HTTPException(status_code=404, detail="Courtroom session not found.")
    return session


@router.post("/{case_id}/courtroom/sessions/{session_id}/voice/transcribe")
@limiter.limit("20/minute")
async def transcribe_courtroom_audio(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    audio: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _authorized_voice_session(case_id, session_id, user, db)
    from backend.core.config import get_settings
    settings = get_settings()
    allowed_types = {
        "audio/webm", "audio/ogg", "audio/wav", "audio/x-wav",
        "audio/mpeg", "audio/mp4", "audio/aac", "audio/flac",
    }
    content_type = (audio.content_type or "").split(";")[0].lower()
    if content_type and content_type not in allowed_types:
        raise HTTPException(
            status_code=415,
            detail="Unsupported recording format. Try again or type your argument.",
        )
    content = await audio.read(settings.whisper_max_audio_mb * 1024 * 1024 + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The recording was empty. Retry or type your argument.")
    if len(content) > settings.whisper_max_audio_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Recording exceeds 10 MB. Record a shorter argument or type it.")
    try:
        result = await courtroom_voice_provider.transcribe_audio(
            content,
            mime_type=content_type or audio.content_type or "audio/webm",
            filename=audio.filename,
            session_id=str(session_id),
        )
    except Exception as exc:
        logger.warning("STT transcription failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Speech-to-text could not transcribe the recording. Retry or type your argument.",
        ) from exc
    if not str(result.get("transcript") or "").strip():
        raise HTTPException(status_code=422, detail="No speech was recognized. Retry or type your argument.")
    return result


@router.post("/{case_id}/courtroom/sessions/{session_id}/voice/synthesize")
@limiter.limit("40/minute")
async def synthesize_courtroom_speech(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    payload: CourtroomSpeechRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    session = await _authorized_voice_session(case_id, session_id, user, db)
    cfg = normalize_voice_config(
        payload.voice_preferences.model_dump()
        if payload.voice_preferences is not None
        else (session.voice_preferences or user.courtroom_voice_preferences)
    )
    try:
        return await courtroom_voice_provider.generate_audio(
            session_id=str(session_id),
            text=payload.text.strip(),
            voice_config=cfg,
            role=payload.voice_role,
            turn_id=payload.turn_id,
            detected_language=None if payload.detected_language == "unknown" else payload.detected_language,
        )
    except Exception as exc:
        logger.warning("Adaptive Indian speech synthesis failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Voice synthesis failed for this reply. Read it as text or retry.",
        ) from exc


@router.post("/{case_id}/courtroom/sessions/{session_id}/voice/interrupt")
async def interrupt_courtroom_speech(
    case_id: UUID,
    session_id: UUID,
    turn_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _authorized_voice_session(case_id, session_id, user, db)
    return await courtroom_voice_provider.interrupt_audio(str(session_id), turn_id=turn_id)


async def _close_llm(llm: Any) -> None:
    if llm is None:
        return
    close_method = getattr(llm, "close", None) or getattr(
        getattr(llm, "client", None), "close", None
    )
    if callable(close_method):
        try:
            result = close_method()
            if inspect.isawaitable(result):
                await result
        except Exception as exc:
            logger.debug("Courtroom LLM close note (%s).", type(exc).__name__)


async def _run_agent(
    agent_id: str,
    *,
    case: Case,
    session: CourtroomSession,
    user: User,
    request_id: UUID,
    context: dict,
) -> AgentResult:
    agent_input = AgentInput(
        request_id=str(request_id),
        workflow_id=f"courtroom:{session.id}",
        case_id=str(case.id),
        query=str(context.get("position") or ""),
        language=str(context.get("language") or "en"),
        authorized_context=context,
    )
    from backend.rag.llm.llm_factory import LLMFactory
    llm = LLMFactory.create()
    try:
        agent_context = AgentContext(
            user_id=str(user.id), case_id=str(case.id), llm=llm
        )
        return await get_agent(agent_id).execute(agent_input, str(request_id), agent_context)
    finally:
        await _close_llm(llm)


async def _record_evaluation_failure(db: AsyncSession, *, case: Case, session: CourtroomSession, user: User) -> None:
    """Best-effort safe failure event that does not mask the original agent failure."""
    try:
        add_courtroom_audit_event(
            db, user_id=user.id, case_id=case.id, session_id=session.id,
            action="courtroom_evaluation_failed", status="failed",
            detail={"evaluation_status": "failed"},
        )
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        logger.exception("Courtroom evaluation failure event could not be recorded.")


def _case_brief(case: Case) -> dict[str, str | None]:
    return {
        "title": case.title,
        "case_number": case.case_number,
        "court_name": case.court_name,
        "case_type": case.case_type,
        "parties": case.parties,
        "facts": case.facts,
        "legal_issues": case.legal_issues,
        "description": case.description,
        "description_provenance": "User-provided account; unverified and not evidence.",
        "evidence_availability": "The user may attach source passages and their retrieval references to a submission. Attached references are not independently verified.",
    }


def _agent_failure(result: AgentResult, agent_name: str) -> HTTPException | None:
    if result.status in (AgentStatus.FAILED, AgentStatus.SKIPPED):
        logger.warning("Courtroom %s agent note: %s", agent_name, result.errors)
        if result.answer or result.structured_data:
            return None
        return HTTPException(
            status_code=status.HTTP_424_FAILED_DEPENDENCY,
            detail=f"The {agent_name} service could not complete this step. Your submission was not recorded; you can retry.",
        )
    return None


def _round(*, speaker: str, content: str, stage: str, number: int, data: dict | None = None, citations: list | None = None, request_id: str | None = None, input_metadata: dict | None = None) -> dict:
    value = {
        "id": str(UUID(int=number)),
        "round": number,
        "stage": stage,
        "speaker": speaker,
        "content": content,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if data is not None:
        value["agent_result"] = data
    if citations:
        value["citations"] = citations
    if input_metadata:
        value["input_metadata"] = input_metadata
    if request_id:
        value["request_id"] = request_id
    return value


@router.get(
    "/{case_id}/courtroom/sessions",
    response_model=list[CourtroomSessionResponse],
)
@limiter.limit("30/minute")
async def list_courtroom_sessions(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CourtroomSession]:
    """List the caller's sessions after confirming case access."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    result = await db.scalars(
        select(CourtroomSession)
        .where(
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        )
        .order_by(CourtroomSession.updated_at.desc())
    )
    return list(result.all())


@router.post(
    "/{case_id}/courtroom/sessions",
    response_model=CourtroomSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def create_courtroom_session(
    request: Request,
    case_id: UUID,
    payload: CourtroomSessionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CourtroomSession:
    """Persist a lightweight hearing setup; agent inference happens later."""

    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    initial_judge_rule = (
        f"The court is assembled for matter: {case.title}. "
        "Presiding Justice Nyaya states the chamber protocol: This simulation comprises three structured rounds: "
        "Round 1 (Framing, Jurisdiction & Locus Standi), Round 2 (Evidentiary Merits under Bharatiya Sakshya Adhiniyam, BNS & BNSS), "
        "and Round 3 (Relief & Final Rebuttals). "
        "Learned Counsel, you are advised to maintain courtroom decorum and cite verified statutory authorities. "
        "Are you ready to start your opening submissions?"
    )

    initial_round = {
        "round": 1,
        "speaker": "judge",
        "content": initial_judge_rule,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_source": "system",
        "input_language": "en",
        "confidence_score": 1.0,
    }

    voice_prefs = normalize_voice_config(
        payload.voice_preferences.model_dump()
        if payload.voice_preferences is not None
        else user.courtroom_voice_preferences
    )
    session_cfg = {
        "rounds_count": payload.rounds_count,
        "round_seconds": payload.round_seconds,
        "participants": payload.participants or {
            "judge": True,
            "opposing_counsel": True,
            "witness": True,
            "legal_research": True,
            "court_clerk": True,
        },
    }
    session = CourtroomSession(
        id=uuid4(),
        case_id=case_id,
        user_id=user.id,
        position=payload.position,
        status="in_progress",
        rounds=[initial_round],
        voice_preferences=voice_prefs,
        session_config=session_cfg,
    )
    user.courtroom_voice_preferences = voice_prefs
    try:
        db.add(session)
        db.add(user)
        add_courtroom_audit_event(
            db, user_id=user.id, case_id=case_id, session_id=session.id,
            action="courtroom_session_created", status="success",
            detail={"rounds_count": payload.rounds_count, "voice_gender": voice_prefs["voice_gender"], "accent": voice_prefs["accent"]},
        )
        await db.commit()
        await db.refresh(session)
        await courtroom_voice_provider.start_session(str(session.id), voice_prefs)
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Courtroom session creation failed.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create the courtroom session. Please try again.",
        ) from exc

    return session


@router.patch(
    "/{case_id}/courtroom/sessions/{session_id}/voice-preferences",
    response_model=CourtroomSessionResponse,
)
async def update_session_voice_preferences(
    case_id: UUID,
    session_id: UUID,
    payload: CourtroomVoicePreferences,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CourtroomSession:
    """Update voice preferences mid-hearing without restarting the courtroom session."""
    session = await _authorized_voice_session(case_id, session_id, user, db)
    norm = normalize_voice_config(payload.model_dump())
    session.voice_preferences = norm
    user.courtroom_voice_preferences = norm
    await courtroom_voice_provider.update_session_config(str(session_id), norm)
    await db.commit()
    await db.refresh(session)
    return session


@router.get(
    "/{case_id}/courtroom/sessions/{session_id}",
    response_model=CourtroomSessionResponse,
)
@limiter.limit("30/minute")
async def get_courtroom_session(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CourtroomSession:
    """Read one of the caller's sessions without disclosing others' IDs."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Courtroom session not found.",
        )
    return session


@router.get(
    "/{case_id}/courtroom/sessions/{session_id}/report",
    response_model=CourtroomReportResponse,
)
@limiter.limit("30/minute")
async def get_courtroom_session_report(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Build a deterministic report from this caller's stored hearing only."""
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Courtroom session not found.",
        )
    report = build_courtroom_report(case, session)
    try:
        add_courtroom_audit_event(
            db, user_id=user.id, case_id=case.id, session_id=session.id,
            action="courtroom_report_generated", status="success",
            detail={"report_status": report["report_status"]},
        )
        await db.commit()
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Courtroom report generation event could not be recorded.")
        raise HTTPException(status_code=500, detail="Unable to record the report event. Please try again.") from exc
    return report


@router.get(
    "/{case_id}/courtroom/sessions/{session_id}/quality",
    response_model=CourtroomQAResponse,
)
@limiter.limit("20/minute")
async def get_courtroom_session_quality(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Run read-only metadata checks and record a safe QA access event."""
    case = await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        )
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Courtroom session not found.")
    try:
        return await build_courtroom_qa(case, session, db)
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Courtroom quality check persistence failed.")
        raise HTTPException(
            status_code=500,
            detail="Unable to record the quality-check event. Please try again.",
        ) from exc


@router.post(
    "/{case_id}/courtroom/sessions/{session_id}/arguments",
    response_model=CourtroomSessionResponse,
)
@limiter.limit("10/minute")
async def submit_courtroom_argument(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    payload: CourtroomArgumentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CourtroomSession:
    case = await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        ).with_for_update()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Courtroom session not found.")
    if session.status not in {"setup", "in_progress"}:
        raise HTTPException(status_code=409, detail="This courtroom session is already concluded.")

    rounds = list(session.rounds or [])
    key = str(payload.request_id)
    if any(item.get("request_id") == key for item in rounds):
        return session

    brief = _case_brief(case)
    input_language = payload.input_language
    if input_language == "unknown":
        has_devanagari = any("\u0900" <= char <= "\u097f" for char in payload.content)
        has_latin = any(char.isascii() and char.isalpha() for char in payload.content)
        input_language = "mixed" if has_devanagari and has_latin else "hi" if has_devanagari else "en" if has_latin else "unknown"
    response_language = payload.response_language or ("en" if input_language == "unknown" else input_language)
    try:
        vakil = await _run_agent(
            "opposing_counsel", case=case, session=session, user=user, request_id=payload.request_id,
            context={"position": payload.content, "brief": {**brief, "user_role": session.position,
                      "previous_hearing": rounds, "user_attached_source_references": [item.model_dump() for item in payload.source_references]}, "language": response_language},
        )
        failure = _agent_failure(vakil, "opposing counsel")
        if failure:
            raise failure

        opposing = vakil.structured_data
        arguments = opposing.get("arguments") or []
        argument_text = "\n\n".join(
            " — ".join(part for part in (str(item.get("title") or ""), str(item.get("argument_summary") or "")) if part)
            for item in arguments if isinstance(item, dict)
        )
        if not argument_text:
            argument_text = "Vakil returned no structured arguments for this submission."
        evidence_refs = [
            ref for item in arguments if isinstance(item, dict)
            for ref in (item.get("evidence_refs") or []) if isinstance(ref, dict)
        ]
        citations = [
            {
                "id": str(ref.get("source_id") or ref.get("document_id") or f"reference-{index}"),
                "kind": "evidence",
                "label": str(ref.get("citation") or ref.get("document_id") or "Unverified agent reference"),
                "page": ref.get("page_number"),
                "excerpt": ref.get("excerpt"),
                "verification_status": ref.get("verification_status") or "requires_verification",
            }
            for index, ref in enumerate(evidence_refs)
        ]

        witness = await _run_agent(
            "witness", case=case, session=session, user=user, request_id=payload.request_id,
            context={
                "position": payload.content,
                "brief": {**brief, "user_role": session.position,
                          "user_attached_source_references": [item.model_dump() for item in payload.source_references]},
                "previous_hearing": rounds,
                "language": response_language,
            },
        )
        failure = _agent_failure(witness, "witness simulation")
        if failure:
            raise failure

        nyaya = await _run_agent(
            "judge", case=case, session=session, user=user, request_id=payload.request_id,
            context={
                "position": payload.content,
                "opposing_arguments": arguments,
                "witness_testimony": witness.structured_data,
                "brief": {**brief, "user_role": session.position,
                          "user_attached_source_references": [item.model_dump() for item in payload.source_references]},
                "language": response_language,
            },
        )
        failure = _agent_failure(nyaya, "judicial assessment")
        if failure:
            raise failure
    except HTTPException:
        await db.rollback()
        raise
    except Exception as exc:
        await db.rollback()
        logger.exception("Courtroom agent execution failed.")
        raise HTTPException(
            status_code=status.HTTP_424_FAILED_DEPENDENCY,
            detail="A courtroom agent could not complete this step. Your submission was not recorded; you can retry.",
        ) from exc

    next_number = len(rounds) + 1
    rounds.extend([
        _round(speaker="user", content=payload.content.strip(), stage="submission", number=next_number, request_id=key,
               input_metadata={"input_source": payload.input_source, "input_language": input_language,
                               "recognition_locale": payload.recognition_locale,
                               "language_detection_method": payload.language_detection_method,
                               "recognition_status": "completed" if payload.input_source == "voice" else "not_applicable",
                               "source_references": [item.model_dump() for item in payload.source_references]}),
        _round(speaker="opposing_counsel", content=argument_text, stage="counterargument", number=next_number + 1,
               data={"status": vakil.status.value, "structured_data": opposing}, citations=citations),
        _round(speaker="witness", content=f"{witness.structured_data.get('disclaimer', 'AI-generated hypothetical testimony; not evidence.')}\n\n{witness.structured_data.get('testimony', '')}", stage="hypothetical witness testimony", number=next_number + 2,
               data={"status": witness.status.value, "structured_data": witness.structured_data}),
    ])
    assessment = nyaya.structured_data.get("overall_assessment") or "Nyaya returned an assessment without summary text."
    rounds.append(_round(
        speaker="judge", content=str(assessment), stage="judicial assessment", number=next_number + 3,
        data={"status": nyaya.status.value, "structured_data": nyaya.structured_data},
    ))
    session.rounds = rounds
    session.status = "in_progress"
    try:
        add_courtroom_audit_event(
            db, user_id=user.id, case_id=case_id, session_id=session.id,
            action="courtroom_hearing_turn_recorded", status="success",
            detail={"turn_count": len(rounds)},
        )
        await db.commit()
        await db.refresh(session)
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Courtroom argument persistence failed.")
        raise HTTPException(status_code=500, detail="Unable to save the hearing. Please retry your submission.") from exc
    return session


@router.post(
    "/{case_id}/courtroom/sessions/{session_id}/conclude",
    response_model=CourtroomSessionResponse,
)
@limiter.limit("5/minute")
async def conclude_courtroom_session(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CourtroomSession:
    case = await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        ).with_for_update()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Courtroom session not found.")
    if session.status == "completed":
        return session
    if session.status not in {"setup", "in_progress"}:
        raise HTTPException(status_code=409, detail="This courtroom session cannot be concluded.")
    if not session.rounds:
        raise HTTPException(status_code=422, detail="Submit at least one argument before requesting an evaluation.")

    try:
        result = await _run_agent(
            "hearing_evaluator", case=case, session=session, user=user,
            request_id=UUID(str(session.id)),
            context={
                "position": session.position,
                "language": next((turn.get("input_metadata", {}).get("input_language") for turn in reversed(session.rounds or []) if isinstance(turn, dict) and turn.get("speaker") == "user" and isinstance(turn.get("input_metadata"), dict)), "en"),
                "hearing_materials": {"case": _case_brief(case), "position": session.position, "rounds": session.rounds},
            },
        )
    except Exception as exc:
        logger.exception("Courtroom evaluator execution failed.")
        await _record_evaluation_failure(db, case=case, session=session, user=user)
        raise HTTPException(status_code=424, detail="The evaluator could not complete this step. The hearing remains open; you can retry.") from exc

    if result.status in (AgentStatus.FAILED, AgentStatus.SKIPPED):
        logger.warning("Courtroom evaluator failed: %s", result.errors)
        await _record_evaluation_failure(db, case=case, session=session, user=user)
        raise HTTPException(status_code=424, detail="The evaluator could not complete this step. The hearing remains open; you can retry.")

    session.evaluation = {"status": result.status.value, "structured_data": result.structured_data,
                          "errors": result.errors, "warnings": result.warnings}
    session.status = "completed"
    session.completed_at = datetime.now(timezone.utc)
    try:
        add_courtroom_audit_event(
            db, user_id=user.id, case_id=case_id, session_id=session.id,
            action="courtroom_evaluation_completed", status="success",
            detail={"evaluation_status": str(result.structured_data.get("evaluation_status") or result.status.value)},
        )
        await db.commit()
        await db.refresh(session)
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.exception("Courtroom conclusion persistence failed.")
        raise HTTPException(status_code=500, detail="Unable to save the evaluation. The hearing remains open; please retry.") from exc
    return session


_active_courtroom_environments: dict[str, Any] = {}


@router.post(
    "/{case_id}/courtroom/sessions/{session_id}/live/initialize",
    response_model=dict,
)
@limiter.limit("15/minute")
async def initialize_live_courtroom(
    request: Request,
    case_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Initialize and host the full courtroom simulator environment for a hearing session."""
    case = await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
            CourtroomSession.user_id == user.id,
        )
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Courtroom session not found.")

    from backend.courtroom.environment import CourtroomEnvironment
    from backend.services.agent_activity import record_agent_activity

    case_data = {
        "id": str(case.id),
        "title": case.title,
        "court_name": case.court_name,
        "case_number": case.case_number,
        "case_type": case.case_type,
        "parties": case.parties,
        "facts": case.facts or case.description,
        "legal_issues": case.legal_issues,
        "description": case.description,
    }

    env = CourtroomEnvironment(case_data=case_data, session_id=session_id, user_role=session.position)
    snapshot = env.initialize()
    _active_courtroom_environments[str(session_id)] = env

    session.status = "in_progress"
    try:
        await record_agent_activity(
            db,
            user_id=user.id,
            case_id=case.id,
            agent_id="courtroom_nyaya",
            action="courtroom_environment_initialized",
            title=f"Nyaya · Bench Initialized in {case.title}",
            detail={"stage": env.stage, "court_name": env.docket.court_name},
        )
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()

    return snapshot


@router.get(
    "/{case_id}/courtroom/sessions/{session_id}/live/environment",
    response_model=dict,
)
async def get_live_courtroom_environment(
    case_id: UUID,
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return the current live courtroom simulator environment state."""
    await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"VIEWER", "EDITOR"})
    env = _active_courtroom_environments.get(str(session_id))
    if env is not None:
        return env.to_dict()

    # Re-initialize on demand if not yet cached in memory
    case = await db.scalar(select(Case).where(Case.id == case_id))
    session = await db.scalar(
        select(CourtroomSession).where(
            CourtroomSession.id == session_id,
            CourtroomSession.case_id == case_id,
        )
    )
    if case is None or session is None:
        raise HTTPException(status_code=404, detail="Courtroom session not found.")

    from backend.courtroom.environment import CourtroomEnvironment

    case_data = {
        "id": str(case.id),
        "title": case.title,
        "court_name": case.court_name,
        "case_number": case.case_number,
        "case_type": case.case_type,
        "parties": case.parties,
        "facts": case.facts or case.description,
        "legal_issues": case.legal_issues,
        "description": case.description,
    }
    env = CourtroomEnvironment(case_data=case_data, session_id=session_id, user_role=session.position)
    env.initialize()
    _active_courtroom_environments[str(session_id)] = env
    return env.to_dict()


@router.websocket("/{case_id}/courtroom/sessions/{session_id}/live")
async def courtroom_live_voice_websocket(
    websocket: WebSocket,
    case_id: UUID,
    session_id: UUID,
    token: str | None = Query(default=None),
) -> None:
    """Real-time voice agent WebSocket powered by Gemini Live API and non-blocking function calling."""
    await websocket.accept()

    # Authenticate WebSocket connection
    from backend.database.session import SessionLocal
    from backend.core.jwt_service import decode_access_token

    user = None
    if not token:
        auth_hdr = websocket.headers.get("authorization")
        if auth_hdr and auth_hdr.startswith("Bearer "):
            token = auth_hdr.split(" ", 1)[1]

    async with SessionLocal() as auth_db:
        if token:
            try:
                payload = decode_access_token(token)
                uid = UUID(payload["sub"])
                user = await auth_db.scalar(select(User).where(User.id == uid))
            except Exception as auth_err:
                logger.warning("WebSocket token auth failed: %s", auth_err)

        if user is None or not user.is_active or not user.is_verified:
            await websocket.send_json({"type": "error", "message": "Authentication required for courtroom live voice session."})
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        # Verify authorized access to case and session
        try:
            case = await get_authorized_case(case_id=case_id, user=user, db=auth_db, allowed_roles={"EDITOR"})
            session = await auth_db.scalar(
                select(CourtroomSession).where(
                    CourtroomSession.id == session_id,
                    CourtroomSession.case_id == case_id,
                    CourtroomSession.user_id == user.id,
                )
            )
            if session is None:
                await websocket.send_json({"type": "error", "message": "Courtroom session not found."})
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
        except Exception as perm_err:
            logger.warning("Courtroom authorization failed: %s", perm_err)
            await websocket.send_json({"type": "error", "message": "Access denied to courtroom session."})
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        case_data = {
            "id": str(case.id),
            "title": case.title,
            "court_name": case.court_name,
            "case_number": case.case_number,
            "case_type": case.case_type,
            "parties": case.parties,
            "facts": case.facts or case.description,
            "legal_issues": case.legal_issues,
            "description": case.description,
            "session_id": str(session_id),
            "user_id": str(user.id),
            "user_role": session.position,
            "voice_preferences": normalize_voice_config(session.voice_preferences or user.courtroom_voice_preferences),
            "session_config": session.session_config or {},
        }
        await courtroom_voice_provider.start_session(str(session_id), case_data["voice_preferences"])

    # Fetch or initialize environment
    env = _active_courtroom_environments.get(str(session_id))
    if env is None:
        from backend.courtroom.environment import CourtroomEnvironment
        env = CourtroomEnvironment(case_data=case_data, session_id=session_id, user_role=session.position)
        env.initialize()
        _active_courtroom_environments[str(session_id)] = env

    from backend.courtroom.live_agent import CourtroomLiveVoiceAgent
    from backend.services.agent_activity import record_agent_activity

    try:
        agent = CourtroomLiveVoiceAgent(
            case_context=case_data,
            environment=env,
            start_with_init=True,
        )
    except Exception as agent_err:
        logger.warning("KodeKey courtroom agent could not start: %s", agent_err)
        await websocket.send_json({"type": "error", "message": "KodeKey Cloud is not configured or is temporarily unavailable. Check the server's KodeKey settings."})
        await websocket.close(code=status.WS_1011_INTERNAL_ERROR)
        return

    async def _on_turn_completed(speaker: str, user_text: str, agent_text: str) -> None:
        """Persist turn to CourtroomSession.rounds and record agent activity in PostgreSQL."""
        if not user_text and not agent_text:
            return
        async with SessionLocal() as db:
            try:
                db_session = await db.scalar(
                    select(CourtroomSession).where(CourtroomSession.id == session_id).with_for_update()
                )
                if db_session:
                    rounds = list(db_session.rounds or [])
                    next_num = len(rounds) + 1
                    if user_text:
                        rounds.append({
                            "id": str(UUID(int=next_num)),
                            "round": next_num,
                            "stage": "submission",
                            "speaker": "user",
                            "content": user_text,
                            "created_at": datetime.now(timezone.utc).isoformat(),
                        })
                        next_num += 1
                    if agent_text:
                        rounds.append({
                            "id": str(UUID(int=next_num)),
                            "round": next_num,
                            "stage": "judicial_dialogue",
                            "speaker": speaker,
                            "content": agent_text,
                            "created_at": datetime.now(timezone.utc).isoformat(),
                        })
                    db_session.rounds = rounds
                    db_session.status = "in_progress"

                    await record_agent_activity(
                        db,
                        user_id=user.id,
                        case_id=case_id,
                        agent_id=f"courtroom_{speaker}",
                        action=f"agent_{speaker}_argued",
                        title=f"{speaker.replace('_', ' ').title()} · Live Courtroom Turn in {case_data['title']}",
                        detail={"turn_count": len(rounds)},
                    )
                    await db.commit()
            except Exception as save_err:
                await db.rollback()
                logger.warning("Failed to persist courtroom voice turn: %s", save_err)

    async def _on_activity(agent_id: str, action: str, detail: dict[str, Any]) -> None:
        """Record live agent activities as tools execute."""
        async with SessionLocal() as db:
            try:
                await record_agent_activity(
                    db,
                    user_id=user.id,
                    case_id=case_id,
                    agent_id=agent_id,
                    action=action,
                    title=f"Courtroom Tool Executed: {detail.get('tool')}",
                    detail=detail,
                )
                await db.commit()
            except Exception:
                await db.rollback()

    try:
        await agent.stream_websocket(
            websocket=websocket,
            on_turn_completed=_on_turn_completed,
            on_activity=_on_activity,
        )
    except Exception as stream_err:
        logger.warning("Courtroom live voice stream closed: %s", stream_err)
        try:
            await websocket.send_json({"type": "error", "message": "The live KodeKey response was interrupted. Retry your submission or continue by text."})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
