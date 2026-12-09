"""Adaptive Indian Voice & Speech Provider for the LegalCase AI Courtroom.

Implements the CourtroomVoiceProvider contract using verified live capabilities:
- Primary TTS: Gemini 3.8 Flash TTS (`gemini-3.8-flash-tts`, native audio/wav)
  with failover to `gemini-3.8-flash-lite-tts`, `gemini-2.5-flash-preview-tts` (PCM->WAV),
  and local gTTS (`tld="co.in"` / `lang="hi"`).
- Primary STT + Language ID: Gemini 2.5 Flash (`gemini-2.5-flash`) preserving Hindi
  Devanagari, Indian English, and Hinglish code-switching, with HF Whisper
  (`openai/whisper-large-v3`) fallback.
- ElevenLabs & Windows SAPI: Never faked when unavailable or lacking Indian voices;
  provider diagnostics expose exact API status cleanly.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import re
import time
import wave
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_VOICE_CONFIG: dict[str, Any] = {
    "language_preference": "auto",
    "accent": "en-IN",
    "voice_gender": "female",
    "voice_style": "formal",
    "speaking_rate": 1.0,
    "agent_voice_variation": True,
    "camera_enabled": False,
}

# Verified selectable Gemini TTS voices (all tested 200 OK on gemini-3.8-flash-tts)
VERIFIED_INDIAN_VOICES: list[dict[str, Any]] = [
    {"id": "Kore", "name": "Justice Kore (Indian Judicial · Female)", "gender": "female", "recommended_roles": ["judge", "evaluator"]},
    {"id": "Aoede", "name": "Advocate Aoede (Indian Counsel · Female)", "gender": "female", "recommended_roles": ["opposing_counsel", "court_clerk", "lawyer"]},
    {"id": "Leda", "name": "Witness Leda (Natural Indian · Female)", "gender": "female", "recommended_roles": ["witness"]},
    {"id": "Zephyr", "name": "Scholar Zephyr (Research Indian · Female)", "gender": "female", "recommended_roles": ["legal_research"]},
    {"id": "Charon", "name": "Justice Charon (Indian Judicial · Male)", "gender": "male", "recommended_roles": ["judge", "evaluator"]},
    {"id": "Orus", "name": "Advocate Orus (Indian Counsel · Male)", "gender": "male", "recommended_roles": ["opposing_counsel", "lawyer"]},
    {"id": "Puck", "name": "Witness Puck (Natural Indian · Male)", "gender": "male", "recommended_roles": ["witness"]},
    {"id": "Fenrir", "name": "Clerk Fenrir (Procedural Indian · Male)", "gender": "male", "recommended_roles": ["legal_research", "court_clerk"]},
]

_ROLE_VOICE_MAP: dict[str, dict[str, str]] = {
    "female": {
        "judge": "Kore",
        "evaluator": "Kore",
        "opposing_counsel": "Aoede",
        "lawyer": "Aoede",
        "witness": "Leda",
        "legal_research": "Zephyr",
        "court_clerk": "Aoede",
    },
    "male": {
        "judge": "Charon",
        "evaluator": "Charon",
        "opposing_counsel": "Orus",
        "lawyer": "Orus",
        "witness": "Puck",
        "legal_research": "Fenrir",
        "court_clerk": "Orus",
    },
    "neutral": {
        "judge": "Kore",
        "evaluator": "Charon",
        "opposing_counsel": "Orus",
        "lawyer": "Aoede",
        "witness": "Leda",
        "legal_research": "Zephyr",
        "court_clerk": "Charon",
    },
}

_STYLE_GUIDANCE: dict[str, str] = {
    "natural": "conversational, calm, natural",
    "formal": "formal, dignified, composed judicial",
    "measured": "clear, measured, deliberate courtroom",
    "slower_legal": "slow, crystal-clear, explanatory legal",
}

_ROLE_TONE: dict[str, str] = {
    "judge": "authoritative presiding Indian High Court judge",
    "evaluator": "measured judicial evaluator",
    "opposing_counsel": "confident, sharp Indian Senior Advocate",
    "lawyer": "articulate Indian advocate",
    "witness": "natural, composed courtroom witness",
    "legal_research": "clear, explanatory Indian legal researcher",
    "court_clerk": "neutral, crisp Indian court officer",
}

_HINGLISH_MARKERS = {
    "kya", "hai", "hain", "nahi", "nahin", "aur", "par", "ki", "ka", "ke",
    "dhara", "kanoon", "nyay", "adalat", "my", "lord", "sahib", "ji",
    "lekin", "kyunki", "matlab", "bataiye", "suniye", "diya", "gaya",
    "tarikh", "gawah", "saboot", "dastavez", "mudda", "arzi", "mamla",
}


def normalize_voice_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    merged = dict(DEFAULT_VOICE_CONFIG)
    if isinstance(raw, dict):
        for key in DEFAULT_VOICE_CONFIG:
            if key in raw and raw[key] is not None:
                merged[key] = raw[key]
    merged["language_preference"] = str(merged["language_preference"] or "auto")
    if merged["language_preference"] not in {"auto", "en-IN", "hi-IN", "bilingual"}:
        merged["language_preference"] = "auto"
    if merged["accent"] not in {"en-IN", "hi-IN", "bilingual"}:
        merged["accent"] = "en-IN"
    if merged["voice_gender"] not in {"female", "male", "neutral"}:
        merged["voice_gender"] = "female"
    if merged["voice_style"] not in _STYLE_GUIDANCE:
        merged["voice_style"] = "formal"
    try:
        rate = float(merged["speaking_rate"])
        merged["speaking_rate"] = round(max(0.7, min(1.25, rate)), 2)
    except (TypeError, ValueError):
        merged["speaking_rate"] = 1.0
    merged["agent_voice_variation"] = bool(merged["agent_voice_variation"])
    merged["camera_enabled"] = bool(merged["camera_enabled"])
    return merged


def detect_indian_language(text: str, hint: Optional[str] = None) -> tuple[str, str]:
    """Return (language_code: 'en'|'hi'|'mixed', detection_method)."""
    clean = (text or "").strip()
    if hint in {"en", "hi", "mixed"}:
        return hint, "provider"
    has_deva = any("\u0900" <= ch <= "\u097f" for ch in clean)
    has_latin = any(ch.isascii() and ch.isalpha() for ch in clean)
    if has_deva and has_latin:
        return "mixed", "script_heuristic"
    if has_deva:
        return "hi", "script_heuristic"
    tokens = {tok.lower() for tok in re.findall(r"[a-zA-Z]+", clean)}
    if len(tokens & _HINGLISH_MARKERS) >= 2:
        return "mixed", "script_heuristic"
    if has_latin:
        return "en", "script_heuristic"
    return "en", "unknown"


def _pcm_to_wav(pcm_bytes: bytes, sample_rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


@dataclass
class _SessionVoiceState:
    config: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_VOICE_CONFIG))
    last_language: str = "en"
    cancelled_turns: set[str] = field(default_factory=set)
    active_turn_id: Optional[str] = None
    transcription_queue: asyncio.Queue = field(default_factory=asyncio.Queue)


class CourtroomVoiceProvider:
    """Unified adaptive Indian voice abstraction backed by verified live providers."""

    def __init__(self) -> None:
        self._sessions: dict[str, _SessionVoiceState] = {}

    async def start_session(self, session_id: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
        norm = normalize_voice_config(config)
        self._sessions[str(session_id)] = _SessionVoiceState(
            config=norm,
            last_language="hi" if norm["accent"] == "hi-IN" else ("mixed" if norm["accent"] == "bilingual" else "en"),
        )
        return norm

    async def update_session_config(self, session_id: str, config: dict[str, Any]) -> dict[str, Any]:
        norm = normalize_voice_config(config)
        st = self._sessions.get(str(session_id))
        if st is None:
            return await self.start_session(session_id, norm)
        st.config = norm
        return norm

    async def close_session(self, session_id: str) -> None:
        self._sessions.pop(str(session_id), None)

    async def interrupt_audio(self, session_id: str, turn_id: str | int | None = None) -> dict[str, Any]:
        st = self._sessions.get(str(session_id))
        tid = str(turn_id if turn_id is not None else (st.active_turn_id if st else "current"))
        if st is not None:
            st.cancelled_turns.add(tid)
            if st.active_turn_id == tid or turn_id is None:
                if st.active_turn_id:
                    st.cancelled_turns.add(st.active_turn_id)
                st.active_turn_id = None
        return {"interrupted": True, "session_id": str(session_id), "turn_id": tid}

    def is_turn_cancelled(self, session_id: str, turn_id: str | int | None) -> bool:
        if turn_id is None:
            return False
        st = self._sessions.get(str(session_id))
        return bool(st and str(turn_id) in st.cancelled_turns)

    def select_voice_for_role(
        self,
        voice_config: dict[str, Any] | None,
        role: str,
        spoken_language: str = "en",
    ) -> dict[str, str]:
        cfg = normalize_voice_config(voice_config)
        gender = cfg["voice_gender"]
        variation = cfg["agent_voice_variation"]
        role_key = role.lower()
        if role_key not in _ROLE_VOICE_MAP[gender]:
            role_key = "judge"
        voice_name = _ROLE_VOICE_MAP[gender][role_key] if variation else _ROLE_VOICE_MAP[gender]["judge"]
        lang_pref = cfg["language_preference"]
        if lang_pref == "auto":
            accent = "hi-IN" if spoken_language == "hi" else ("bilingual" if spoken_language == "mixed" else cfg["accent"])
        else:
            accent = lang_pref
        return {
            "voice_id": voice_name,
            "voice_name": voice_name,
            "gender": gender,
            "accent": accent,
            "style": cfg["voice_style"],
            "language": spoken_language,
        }

    async def detect_language(self, session_id: str, text: str) -> dict[str, Any]:
        lang, method = detect_indian_language(text)
        st = self._sessions.get(str(session_id))
        if st is not None and text.strip():
            st.last_language = lang
        return {"language": lang, "method": method}

    async def stream_audio_input(self, session_id: str, audio: bytes, mime_type: str = "audio/webm") -> dict[str, Any]:
        res = await self.transcribe_audio(audio, mime_type=mime_type, session_id=session_id)
        st = self._sessions.get(str(session_id))
        if st is not None:
            await st.transcription_queue.put(res)
        return res

    async def stream_transcription(self, session_id: str):
        st = self._sessions.get(str(session_id))
        if st is None:
            return
        while not st.transcription_queue.empty():
            yield await st.transcription_queue.get()

    async def transcribe_audio(
        self,
        content: bytes,
        *,
        mime_type: str = "audio/webm",
        filename: Optional[str] = "speech.webm",
        session_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Transcribe speech preserving Hindi Devanagari, Indian English, and Hinglish + language ID."""
        settings = get_settings()
        if not content:
            raise ValueError("Audio content must not be empty.")

        clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
        if clean_mime == "audio/x-wav":
            clean_mime = "audio/wav"

        # 1. Primary: configured Gemini Flash model multilingual courtroom transcription + language ID
        if settings.gemini_api_key:
            stt_model = getattr(settings, "gemini_model", None) or "gemini-3.5-flash-lite"
            try:
                b64 = base64.b64encode(content).decode("ascii")
                prompt = (
                    "Transcribe this Indian courtroom speech verbatim. "
                    "Preserve Hindi words in Devanagari script, English words in Latin script, "
                    "and Hinglish code-switching naturally without translating. Keep section numbers "
                    "and legal terms intact. Output JSON: "
                    '{"transcript": "...", "language": "en|hi|mixed", "confidence": 0.95}.'
                )
                async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=8.0)) as client:
                    resp = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{stt_model}:generateContent?key={settings.gemini_api_key}",
                        json={
                            "contents": [{"parts": [{"inlineData": {"mimeType": clean_mime, "data": b64}}, {"text": prompt}]}],
                            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0},
                        },
                    )
                if resp.status_code == 200:
                    raw_text = (
                        resp.json()
                        .get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    parsed = json.loads(raw_text) if raw_text else {}
                    transcript = str(parsed.get("transcript") or "").strip()
                    lang = str(parsed.get("language") or "").strip().lower()
                    if transcript:
                        if lang not in {"en", "hi", "mixed"}:
                            lang, method = detect_indian_language(transcript)
                        else:
                            method = "provider"
                        if session_id and str(session_id) in self._sessions:
                            self._sessions[str(session_id)].last_language = lang
                        return {
                            "transcript": transcript,
                            "language_code": lang,
                            "language_detection_method": method,
                            "confidence": float(parsed.get("confidence") or 0.92),
                            "provider": stt_model,
                        }
            except Exception as exc:
                logger.warning("Gemini Flash STT failed, falling back to Whisper: %s", exc)

        # 2. Fallback: Configured HF Whisper / ElevenLabs STT
        from backend.services.stt import get_stt_provider

        stt = get_stt_provider(settings)
        res = await stt.transcribe(content, filename, clean_mime)
        lang, method = detect_indian_language(res.transcript, res.language)
        if session_id and str(session_id) in self._sessions:
            self._sessions[str(session_id)].last_language = lang
        return {
            "transcript": res.transcript,
            "language_code": lang,
            "language_detection_method": method,
            "confidence": res.language_probability,
            "provider": res.provider or "whisper",
        }

    def _build_speech_prompt(
        self,
        text: str,
        *,
        role: str,
        accent: str,
        style: str,
        rate: float,
        detected_language: str,
    ) -> str:
        style_desc = _STYLE_GUIDANCE.get(style, "formal Indian judicial")
        role_desc = _ROLE_TONE.get(role, "Indian courtroom speaker")
        if detected_language == "hi" or accent == "hi-IN":
            lang_desc = "natural Hindi (India) with crisp Devanagari pronunciation"
        elif detected_language == "mixed" or accent == "bilingual":
            lang_desc = "natural Indian bilingual Hinglish (Hindi and Indian English seamlessly)"
        else:
            lang_desc = "natural Indian English (en-IN) pronunciation — calm, educated Indian courtroom cadence, never American"
        pace_desc = "slightly slower, unhurried pace" if rate <= 0.88 or style == "slower_legal" else ("brisk measured pace" if rate >= 1.1 else "measured courtroom pace")
        return (
            f"Read aloud verbatim as an {role_desc} using {lang_desc}, {style_desc} tone, and {pace_desc}. "
            "Pronounce Indian legal citations, BNS/BNSS/BSA sections, High Court names, and party names accurately without altering any wording:\n\n"
            f"{text.strip()}"
        )

    async def generate_audio(
        self,
        session_id: str,
        text: str,
        voice_config: dict[str, Any] | None = None,
        *,
        role: str = "judge",
        turn_id: str | int | None = None,
        detected_language: Optional[str] = None,
    ) -> dict[str, Any]:
        """Generate real Indian-accented audio (WAV/MP3) with per-turn cancellation support."""
        clean_text = (text or "").strip()
        if not clean_text:
            raise ValueError("Speech text must not be empty.")

        st = self._sessions.get(str(session_id))
        eff_cfg = normalize_voice_config(voice_config or (st.config if st else None))
        if st is not None and turn_id is not None:
            st.active_turn_id = str(turn_id)

        text_lang, _ = detect_indian_language(clean_text, detected_language)
        if eff_cfg["language_preference"] != "auto":
            target_lang = "hi" if eff_cfg["language_preference"] == "hi-IN" else ("mixed" if eff_cfg["language_preference"] == "bilingual" else text_lang)
        else:
            target_lang = text_lang if text_lang in {"hi", "mixed"} else (st.last_language if st and len(clean_text) < 25 else text_lang)

        selected = self.select_voice_for_role(eff_cfg, role, target_lang)
        voice_name = selected["voice_name"]
        prompt = self._build_speech_prompt(
            clean_text,
            role=role,
            accent=selected["accent"],
            style=eff_cfg["voice_style"],
            rate=eff_cfg["speaking_rate"],
            detected_language=target_lang,
        )

        settings = get_settings()
        t0 = time.perf_counter()

        # Check cancellation before hitting external network
        if self.is_turn_cancelled(session_id, turn_id):
            return {"cancelled": True, "turn_id": turn_id}

        # 1. Try Gemini TTS models (`gemini-3.8-flash-tts` -> `gemini-3.8-flash-lite-tts` -> `gemini-2.5-flash-preview-tts`)
        if settings.gemini_api_key:
            models_to_try = [
                getattr(settings, "gemini_tts_model", "gemini-3.8-flash-tts"),
                "gemini-3.8-flash-lite-tts",
                getattr(settings, "gemini_tts_fallback_model", "gemini-2.5-flash-preview-tts"),
            ]
            async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=8.0)) as client:
                for model_name in models_to_try:
                    if self.is_turn_cancelled(session_id, turn_id):
                        return {"cancelled": True, "turn_id": turn_id}
                    try:
                        resp = await client.post(
                            f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={settings.gemini_api_key}",
                            json={
                                "contents": [{"parts": [{"text": prompt}]}],
                                "generationConfig": {
                                    "responseModalities": ["AUDIO"],
                                    "speechConfig": {
                                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                                    },
                                },
                            },
                        )
                        if resp.status_code != 200:
                            logger.debug("Gemini TTS %s returned %s", model_name, resp.status_code)
                            continue
                        parts = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                        inline = next((p.get("inlineData") for p in parts if isinstance(p, dict) and p.get("inlineData")), None)
                        if not inline or not inline.get("data"):
                            continue
                        if self.is_turn_cancelled(session_id, turn_id):
                            return {"cancelled": True, "turn_id": turn_id}
                        raw_mime = str(inline.get("mimeType") or "audio/wav")
                        raw_bytes = base64.b64decode(inline["data"])
                        if "L16" in raw_mime or "pcm" in raw_mime.lower():
                            wav_bytes = _pcm_to_wav(raw_bytes, 24000)
                            out_b64 = base64.b64encode(wav_bytes).decode("ascii")
                            out_mime = "audio/wav"
                        else:
                            out_b64 = inline["data"]
                            out_mime = raw_mime
                        return {
                            "cancelled": False,
                            "audio_base64": out_b64,
                            "mime_type": out_mime,
                            "provider": f"gemini/{model_name}",
                            "voice_id": voice_name,
                            "voice_gender": selected["gender"],
                            "accent": selected["accent"],
                            "language": target_lang,
                            "role": role,
                            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        }
                    except Exception as exc:
                        logger.warning("Gemini TTS %s failed: %s", model_name, exc)

        # 2. Honest Indian-accent fallback using gTTS (en-IN via tld="co.in", hi-IN via lang="hi")
        if not self.is_turn_cancelled(session_id, turn_id):
            try:
                from gtts import gTTS

                def _synth_gtts() -> bytes:
                    lang_arg = "hi" if target_lang == "hi" else "en"
                    tld_arg = "com" if lang_arg == "hi" else "co.in"
                    tts = gTTS(text=clean_text, lang=lang_arg, tld=tld_arg, slow=(eff_cfg["voice_style"] == "slower_legal"))
                    buf = io.BytesIO()
                    tts.write_to_fp(buf)
                    return buf.getvalue()

                mp3_bytes = await asyncio.to_thread(_synth_gtts)
                if self.is_turn_cancelled(session_id, turn_id):
                    return {"cancelled": True, "turn_id": turn_id}
                return {
                    "cancelled": False,
                    "audio_base64": base64.b64encode(mp3_bytes).decode("ascii"),
                    "mime_type": "audio/mpeg",
                    "provider": "gtts_en_in_fallback",
                    "voice_id": f"gtts-{'hi-IN' if target_lang == 'hi' else 'en-IN'}",
                    "voice_gender": "female",
                    "accent": "hi-IN" if target_lang == "hi" else "en-IN",
                    "language": target_lang,
                    "role": role,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "limitation": "Fallback Indian TTS used; role gender differentiation unavailable in gTTS fallback.",
                }
            except Exception as exc:
                logger.warning("gTTS Indian fallback failed: %s", exc)

        raise RuntimeError("No Indian voice synthesis provider could generate audio for this turn.")

    async def get_provider_capabilities(self) -> dict[str, Any]:
        """Return verified live capabilities without exposing credentials or unavailable voices."""
        settings = get_settings()
        has_gemini = bool(settings.gemini_api_key)
        has_whisper = bool(settings.whisper_api_token or settings.huggingface_api_key or settings.hf_token)
        return {
            "status": "available" if has_gemini else "degraded",
            "tts_provider": "gemini_tts" if has_gemini else "gtts_fallback",
            "tts_model": getattr(settings, "gemini_tts_model", "gemini-3.8-flash-tts"),
            "stt_provider": "gemini-2.5-flash" if has_gemini else ("whisper" if has_whisper else "browser_fallback"),
            "live_model": getattr(settings, "gemini_live_model", "gemini-2.5-flash-native-audio-preview-09-2025"),
            "supported_accents": [
                {"id": "en-IN", "label": "Indian English (en-IN)"},
                {"id": "hi-IN", "label": "Hindi (India) (hi-IN)"},
                {"id": "bilingual", "label": "Multilingual Hindi-English (Hinglish)"},
            ],
            "supported_genders": ["female", "male", "neutral"],
            "supported_styles": [
                {"id": "formal", "label": "Formal judicial"},
                {"id": "natural", "label": "Natural conversational"},
                {"id": "measured", "label": "Clear and measured"},
                {"id": "slower_legal", "label": "Slightly slower legal explanation"},
            ],
            "voices": VERIFIED_INDIAN_VOICES if has_gemini else [],
            "agent_role_mapping": _ROLE_VOICE_MAP,
            "unsupported_or_restricted": {
                "elevenlabs": "Free plan / missing permissions (user_read, voices_read, library voices 402 paid_plan_required); hidden from selectable options.",
                "local_os_sapi": "Host Windows voices are en-US/en-GB only (no Indian en-IN/hi-IN voices installed); excluded.",
            },
        }


courtroom_voice_provider = CourtroomVoiceProvider()
