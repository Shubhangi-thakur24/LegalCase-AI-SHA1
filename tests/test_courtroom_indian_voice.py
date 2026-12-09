"""Comprehensive tests for Adaptive Indian Voice System & Courtroom integration."""

import base64
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from backend.core.config import get_settings
from backend.core.jwt_service import create_access_token
from backend.core.security import hash_password
from backend.database.models import User
from backend.database.session import get_db
from backend.main import app
from backend.services.courtroom_voice.provider import (
    courtroom_voice_provider,
    detect_indian_language,
    VERIFIED_INDIAN_VOICES,
)


@pytest.fixture
async def local_db():
    url = get_settings().database_url
    is_local = "@localhost" in url or "@127.0.0.1" in url or "://localhost" in url or "://127.0.0.1" in url
    eng = create_async_engine(
        url,
        connect_args={} if is_local else {"ssl": "require"},
        poolclass=NullPool,
    )
    maker = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


@pytest.fixture
def local_client():
    url = get_settings().database_url
    is_local = "@localhost" in url or "@127.0.0.1" in url or "://localhost" in url or "://127.0.0.1" in url
    eng = create_async_engine(
        url,
        connect_args={} if is_local else {"ssl": "require"},
        poolclass=NullPool,
    )
    maker = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)

    async def _override():
        async with maker() as s:
            yield s

    prev = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = _override
    try:
        with TestClient(app) as tc:
            yield tc, maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)


@pytest.mark.asyncio
async def test_verified_indian_voice_capabilities():
    caps = await courtroom_voice_provider.get_provider_capabilities()
    voices = caps["voices"]
    assert len(voices) >= 6
    assert caps["tts_provider"] in ("gemini_tts", "gtts_fallback")
    assert "elevenlabs" in caps["unsupported_or_restricted"]
    assert "local_os_sapi" in caps["unsupported_or_restricted"]
    genders = {v["gender"] for v in voices}
    assert {"female", "male"}.issubset(genders)
    assert {"female", "male", "neutral"}.issubset(set(caps["supported_genders"]))


def test_adaptive_language_detection_english_hindi_hinglish():
    lang_en, _ = detect_indian_language("May it please Your Lordship under Section 138.")
    assert lang_en == "en"

    lang_hi, _ = detect_indian_language("विद्वान अधिवक्ता, कृपया धारा 138 पर अपनी दलीलें प्रस्तुत करें।")
    assert lang_hi == "hi"

    lang_mix, _ = detect_indian_language("My Lord, Section 138 NI Act ke tahat notice valid hai ya nahi?")
    assert lang_mix == "mixed"


def test_role_voice_differentiation_across_genders_and_languages():
    judge_f = courtroom_voice_provider.select_voice_for_role(
        {"voice_gender": "female", "accent": "en-IN", "agent_voice_variation": True},
        "judge",
        "en",
    )
    opp_f = courtroom_voice_provider.select_voice_for_role(
        {"voice_gender": "female", "accent": "en-IN", "agent_voice_variation": True},
        "opposing_counsel",
        "en",
    )
    wit_f = courtroom_voice_provider.select_voice_for_role(
        {"voice_gender": "female", "accent": "en-IN", "agent_voice_variation": True},
        "witness",
        "en",
    )
    res_f = courtroom_voice_provider.select_voice_for_role(
        {"voice_gender": "female", "accent": "en-IN", "agent_voice_variation": True},
        "legal_research",
        "en",
    )
    assert len({judge_f["voice_id"], opp_f["voice_id"], wit_f["voice_id"], res_f["voice_id"]}) == 4

    judge_m = courtroom_voice_provider.select_voice_for_role(
        {"voice_gender": "male", "accent": "hi-IN", "agent_voice_variation": True},
        "judge",
        "hi",
    )
    assert judge_m["gender"] == "male"
    assert judge_m["voice_id"] != judge_f["voice_id"]


@pytest.mark.asyncio
async def test_turn_interruption_cancels_tts_before_generation():
    sid = f"test-{uuid.uuid4().hex}"
    await courtroom_voice_provider.start_session(sid, {"accent": "en-IN", "voice_gender": "female"})
    await courtroom_voice_provider.interrupt_audio(sid, turn_id="77")
    assert courtroom_voice_provider.is_turn_cancelled(sid, "77") is True

    res = await courtroom_voice_provider.generate_audio(
        sid,
        "This should immediately cancel.",
        role="judge",
        turn_id="77",
    )
    assert res["cancelled"] is True
    await courtroom_voice_provider.close_session(sid)


@pytest.mark.asyncio
async def test_live_indian_tts_generation_english_and_hindi():
    sid = f"live-{uuid.uuid4().hex}"
    res_en = await courtroom_voice_provider.generate_audio(
        sid,
        "Learned Counsel, proceed with your first submission.",
        voice_config={"voice_gender": "female", "accent": "en-IN", "voice_style": "formal"},
        role="judge",
        detected_language="en",
    )
    assert res_en["cancelled"] is False
    assert len(base64.b64decode(res_en["audio_base64"])) > 1000
    assert res_en["mime_type"] in ("audio/wav", "audio/mpeg")

    res_hi = await courtroom_voice_provider.generate_audio(
        sid,
        "कृपया रिकॉर्ड से प्रमाण दिखाएँ।",
        voice_config={"voice_gender": "male", "accent": "hi-IN", "voice_style": "measured"},
        role="opposing_counsel",
        detected_language="hi",
    )
    assert res_hi["cancelled"] is False
    assert len(base64.b64decode(res_hi["audio_base64"])) > 1000
    assert res_hi["language"] == "hi"


def test_courtroom_voice_endpoints_and_persistence(local_client):
    import asyncio

    client, maker = local_client

    async def _create_user():
        async with maker() as s:
            u = User(
                email=f"indian_voice_{uuid.uuid4().hex}@example.com",
                password_hash=hash_password("Password123!"),
                full_name="Indian Voice Counsel",
                role="USER",
                is_verified=True,
                is_active=True,
            )
            s.add(u)
            await s.commit()
            await s.refresh(u)
            return u

    user = asyncio.run(_create_user())
    token = create_access_token(user.id, user.role)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Verified capabilities & initial status
    r_status = client.get("/api/v1/courtroom/voice/status", headers=headers)
    assert r_status.status_code == 200
    data = r_status.json()
    assert data["features"]["adaptive_indian_voices"] is True
    assert data["features"]["hindi_devanagari"] is True
    assert len(data["voices"]) >= 6

    # 2. Save user-level voice preferences
    prefs = {
        "language_preference": "bilingual",
        "accent": "bilingual",
        "voice_gender": "male",
        "voice_style": "measured",
        "speaking_rate": 0.9,
        "agent_voice_variation": True,
        "camera_enabled": False,
    }
    r_put = client.put("/api/v1/courtroom/voice/preferences", headers=headers, json=prefs)
    assert r_put.status_code == 200
    assert r_put.json()["saved"] is True
    assert r_put.json()["voice_preferences"]["voice_gender"] == "male"
    assert r_put.json()["voice_preferences"]["accent"] == "bilingual"

    # Reload confirms persistence
    r_status2 = client.get("/api/v1/courtroom/voice/status", headers=headers)
    assert r_status2.status_code == 200
    assert r_status2.json()["saved_preferences"]["voice_gender"] == "male"
    assert r_status2.json()["saved_preferences"]["accent"] == "bilingual"

    # 3. Preview audio clip returns valid real base64 audio
    r_prev = client.post(
        "/api/v1/courtroom/voice/preview",
        headers=headers,
        json={"role": "judge", "voice_preferences": prefs},
    )
    assert r_prev.status_code == 200
    p_json = r_prev.json()
    assert len(base64.b64decode(p_json["audio_base64"])) > 1000
    assert p_json["voice_id"] in {v["id"] for v in VERIFIED_INDIAN_VOICES} or str(p_json["voice_id"]).startswith("gtts-")

    # 4. Create real case + courtroom session with voice_preferences & session config
    r_case = client.post(
        "/api/v1/cases",
        headers=headers,
        json={
            "title": "Kiran Mehta v. State NCT Delhi",
            "case_number": "W.P.(CRL) 901/2026",
            "court_name": "High Court of Delhi",
            "case_type": "Writ Petition",
            "description": "Challenge under Article 226 regarding Section 138 NI Act cognizance.",
            "facts": "Cheque dishonour notice issued on 10 Jan 2026.",
            "legal_issues": "Whether statutory notice period under S.138 NI Act was complied with.",
            "parties": "Petitioner: Kiran Mehta\nRespondent: State NCT Delhi",
        },
    )
    assert r_case.status_code in (200, 201)
    case_id = r_case.json()["id"]

    r_sess = client.post(
        f"/api/v1/cases/{case_id}/courtroom/sessions",
        headers=headers,
        json={
            "position": "petitioner",
            "rounds_count": 4,
            "round_seconds": 150,
            "participants": {
                "judge": True,
                "opposing_counsel": True,
                "witness": False,
                "legal_research": True,
                "court_clerk": True,
            },
            "voice_preferences": prefs,
        },
    )
    assert r_sess.status_code in (200, 201)
    sess = r_sess.json()
    session_id = sess["id"]
    assert sess["voice_preferences"]["voice_gender"] == "male"
    assert sess["session_config"]["rounds_count"] == 4
    assert sess["session_config"]["participants"]["witness"] is False

    # 5. Mid-hearing update + speech interrupt
    r_patch = client.patch(
        f"/api/v1/cases/{case_id}/courtroom/sessions/{session_id}/voice-preferences",
        headers=headers,
        json={"voice_gender": "female", "accent": "hi-IN", "language_preference": "hi-IN"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["voice_preferences"]["voice_gender"] == "female"

    r_int = client.post(
        f"/api/v1/cases/{case_id}/courtroom/sessions/{session_id}/voice/interrupt",
        headers=headers,
        json={"turn_id": "99"},
    )
    assert r_int.status_code == 200
    assert r_int.json()["interrupted"] is True

    # 6. Live WebSocket handshake, readiness gate, voice pref sync, and interrupt
    with client.websocket_connect(
        f"/api/v1/cases/{case_id}/courtroom/sessions/{session_id}/live?token={token}"
    ) as ws:
        types_seen = []
        for _ in range(10):
            ev = ws.receive_json()
            types_seen.append(ev.get("type"))
            if ev.get("type") == "input_ready":
                break
        assert "turn_complete" in types_seen

        ws.send_json({"type": "confirm_ready"})
        ready_types = []
        for _ in range(10):
            ev = ws.receive_json()
            ready_types.append(ev.get("type"))
            if ev.get("type") == "input_ready":
                break
        assert "speaker.turn_started" in ready_types
        assert "output_transcription.delta" in ready_types

        ws.send_json({"type": "interrupt", "turn_id": 2})
        int_types = []
        for _ in range(10):
            ev = ws.receive_json()
            int_types.append(ev.get("type"))
            if ev.get("type") == "turn_interrupted":
                break
        assert "turn_interrupted" in int_types
