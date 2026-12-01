from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect

from backend.agents.context import AgentContext
from backend.agents.registry import get_agent
from backend.agents.schemas import AgentInput
from backend.courtroom.environment import CourtroomEnvironment
from backend.courtroom.tools import (
    execute_courtroom_tool,
)

logger = logging.getLogger(__name__)

AGENT_VOICE_PROFILES: dict[str, dict[str, Any]] = {
    "judge": {"label": "Presiding Justice Nyaya", "pitch": 0.88, "rate": 0.94},
    "opposing_counsel": {"label": "Opposing Counsel", "pitch": 1.04, "rate": 1.0},
    "witness": {"label": "Witness", "pitch": 1.12, "rate": 0.96},
    "legal_research": {"label": "Legal Researcher", "pitch": 0.98, "rate": 1.02},
    "court_clerk": {"label": "Court Clerk", "pitch": 0.96, "rate": 0.98},
    "evaluator": {"label": "Justice Tula", "pitch": 0.90, "rate": 0.94},
}


class CourtroomLiveVoiceAgent:
    """Streams deterministic judge-orchestrated courtroom turns over WebSocket."""

    def __init__(
        self,
        case_context: dict[str, Any],
        environment: CourtroomEnvironment | None = None,
        start_with_init: bool = True,
        model: str | None = None,
        voice: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.case_context = case_context
        self.environment = environment or CourtroomEnvironment(
            case_data=case_context,
            user_role=str(case_context.get("user_role") or "petitioner"),
        )
        self.start_with_init = start_with_init
        self.model = model
        self.voice = voice
        self.api_key = api_key
        from backend.rag.llm.llm_factory import LLMFactory

        self.llm = LLMFactory.create()
        if self.llm is None:
            raise RuntimeError("No LLM provider is configured to start the live courtroom agent.")

    def _select_next_speakers(self, user_text: str) -> list[str]:
        """Judge-controlled deterministic speaker selection based on hearing stage and query."""
        lower = user_text.lower()
        if any(tok in lower for tok in ("witness", "cross-examine", "cross examine", "testify", "deposition")):
            return ["witness", "judge"]
        if any(tok in lower for tok in ("clarify", "permission", "my lord", "your honour", "your honor")) and len(user_text.split()) < 18:
            return ["judge"]
        return ["opposing_counsel", "judge"]

    def _build_system_instruction(self) -> str:
        docket = self.environment.docket
        return (
        "You are Justice Nyaya presiding over a live, interactive Indian Courtroom Simulator "
            "(Supreme Court / High Court / Sessions Court) conducted in both English and Hindi (bilingual). "
            f"The user is arguing as Counsel for the {self.environment.user_role.upper()}, while the opposing side "
            f"is {self.environment.ai_opposing_role.upper()}.\n\n"
            f"CASE DOCKET:\n"
            f"- Title: {docket.title} ({docket.case_number})\n"
            f"- Court: {docket.court_name}\n"
            f"- Parties: {docket.parties}\n"
            f"- Facts: {docket.facts[:2500]}\n"
            f"- Legal Issues: {docket.legal_issues[:1000]}\n\n"
            "COURTROOM PROTOCOL (3 ROUNDS):\n"
            "- Round 1: Maintainability, jurisdiction, locus standi, and opening submissions.\n"
            "- Round 2: Evidentiary scrutiny (Bharatiya Sakshya Adhiniyam / BSA 2023), statutory ingredients "
            "(BNS / BNSS / Constitution of India), and precedents.\n"
            "- Round 3: Final rejoinder, relief/prayer precision, and closing submissions.\n\n"
            "RECORD AND TURN RULES:\n"
            "- Treat the case record and cited authorities as the source of truth; clearly mark facts or authorities that are missing or unverified.\n"
            "- Answer only in your assigned role and avoid repeating the other agents' response.\n"
            "- Ask one concise question when a missing case fact or document is needed, then wait for Counsel.\n"
            "- Keep spoken judicial remarks crisp, authoritative, polite ('Learned Counsel...'), and match the user's language (Hindi or English)."
        )

    async def _execute_tool(
        self,
        name: str,
        args: dict[str, Any],
        on_activity: Callable[[str, str, dict[str, Any]], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        """Dispatch tool call to environment state or non-blocking backend/courtroom/tools.py."""
        user_id = str(self.case_context.get("user_id") or "live_voice_user")
        case_id = str(self.case_context.get("id") or "")
        lang = str(args.get("language") or "en")

        if name == "advance_courtroom_round":
            result = self.environment.advance_round(
                target_round=int(args.get("target_round", self.environment.current_round + 1)),
                reason=str(args.get("reason") or ""),
            )
        elif name == "conclude_and_evaluate_hearing":
            self.environment.active_speaker = "evaluator"
            agent_input = AgentInput(
                case_id=case_id,
                user_id=user_id,
                query="Conclude 3-round hearing and evaluate judicial clarity.",
                language=lang,
                authorized_context={
                    "user_role": self.environment.user_role,
                    "language": lang,
                    "transcript_history": self.environment.live_transcript,
                    "hearing_materials": {
                        "case": self.environment.to_dict()["docket"],
                        "user_role": self.environment.user_role,
                        "rounds": self.environment.live_transcript,
                        "exhibits": [ex.to_dict() for ex in self.environment.exhibits],
                        "objections": [obj.to_dict() for obj in self.environment.objections_log],
                    },
                },
            )
            res = await get_agent("hearing_evaluator").execute(
                agent_input, str(uuid4()), AgentContext(user_id=user_id, case_id=case_id)
            )
            self.environment.final_evaluation = res.structured_data
            self.environment.stage = "ORDER_RESERVED"
            result = res.structured_data
        else:
            # Delegate all 8 courtroom tools (statutes, precedents, docket, objections, witness, Vakil, exhibits, stage)
            if name == "consult_opposing_counsel":
                self.environment.active_speaker = "opposing_counsel"
            elif name == "summon_witness_statement":
                self.environment.active_speaker = "witness"

            try:
                result = await execute_courtroom_tool(
                    name=name,
                    args=args,
                    case_context=self.case_context,
                    environment=self.environment,
                )
            finally:
                self.environment.active_speaker = "judge"

        if on_activity is not None:
            await on_activity(
                "courtroom_live_voice",
                "courtroom_tool_executed",
                {"tool": name, "round": self.environment.current_round, "args": args},
            )
        return result

    async def stream_websocket(
        self,
        websocket: WebSocket,
        on_turn_completed: Callable[[str, str, str], Awaitable[None]] | None = None,
        on_activity: Callable[[str, str, dict[str, Any]], Awaitable[None]] | None = None,
    ) -> None:
        """Run KodeKey-backed multi-agent turns; browser speech recognition supplies live text."""
        await self._kodekey_loop(
            websocket=websocket,
            on_turn_completed=on_turn_completed,
            on_activity=on_activity,
        )
        return

    async def _kodekey_loop(
        self,
        *,
        websocket: WebSocket,
        on_turn_completed: Callable[[str, str, str], Awaitable[None]] | None = None,
        on_activity: Callable[[str, str, dict[str, Any]], Awaitable[None]] | None = None,
    ) -> None:
        """Run KodeKey grounded agents concurrently and emit each reply as it completes."""
        llm = self.llm
        sys_inst = self._build_system_instruction()
        case_id = str(self.case_context.get("id") or "case")
        ctx = AgentContext(user_id="live-voice", case_id=case_id, llm=llm)

        if self.start_with_init:
            await websocket.send_json({"type": "agent_status", "agent_id": "judge", "state": "working"})
            try:
                greeting = await asyncio.wait_for(
                    llm.generate_with_messages(
                        [
                            {"role": "system", "content": sys_inst},
                            {
                                "role": "user",
                                "content": (
                                    f"The court is assembled for {self.environment.docket.title} ({self.environment.docket.case_number}). "
                                    f"As Presiding Justice Nyaya, formally address Counsel for the {self.environment.user_role.title()}.\n"
                                    "1. Announce the three-round hearing protocol and ask counsel to confirm the case facts, side, and any documents they want considered.\n"
                                    "2. Ask one concise clarifying question if essential case details are missing.\n"
                                    "3. Invite counsel to give the opening submission, then wait for the user."
                                ),
                            },
                        ],
                        max_tokens=320,
                        temperature=0.25,
                    ),
                    timeout=8.0,
                )
            except Exception as init_err:
                logger.warning("Live courtroom opening greeting fallback used: %s", init_err)
                greeting = (
                    f"The court is now in session for {self.environment.docket.title} "
                    f"({self.environment.docket.case_number}). Counsel for the {self.environment.user_role.title()}, "
                    "this three-round hearing will cover opening submissions, examination, and final arguments. "
                    "Please state your opening submission and confirm the key facts you rely on."
                )
            self.environment.append_transcript("judge", greeting)
            await websocket.send_json({"type": "output_transcription", "text": greeting, "speaker": "judge"})
            if on_turn_completed is not None:
                await on_turn_completed("judge", "", greeting)
            await websocket.send_json(
                {
                    "type": "turn_complete",
                    "speaker": "judge",
                    "voice_profile": AGENT_VOICE_PROFILES["judge"],
                    "user_text": "",
                    "agent_text": greeting,
                    "environment": self.environment.to_dict(),
                }
            )
            await websocket.send_json({"type": "agent_status", "agent_id": "judge", "state": "complete"})
            await websocket.send_json({"type": "input_ready"})

        async def _run_built_in_agent(agent_name: str, user_text: str, tool_ctx: Any) -> str:
            try:
                agent = get_agent(agent_name)
                res = await agent.execute(
                    AgentInput(
                        case_id=case_id,
                        user_id="live-voice",
                        query=user_text,
                        language="en",
                        authorized_context={
                            "case": self.environment.to_dict().get("docket", {}),
                            "user_role": self.environment.user_role,
                            "round": self.environment.current_round,
                            "transcript": self.environment.live_transcript[-6:],
                            "precedents": tool_ctx,
                        },
                    ),
                    str(uuid4()),
                    ctx,
                )
                if res.answer and res.answer.strip():
                    return res.answer.strip()
                if res.structured_data:
                    for key in ("bench_question", "response", "counter_argument", "statement", "summary", "text"):
                        val = res.structured_data.get(key)
                        if isinstance(val, str) and val.strip():
                            return val.strip()
            except Exception as agent_err:
                logger.debug("Built-in agent %s failed; using direct KodeKey response: %s", agent_name, agent_err)

            role_label = AGENT_VOICE_PROFILES.get(agent_name, {}).get("label", agent_name)
            return await llm.generate_with_messages(
                [
                    {"role": "system", "content": sys_inst},
                    {
                        "role": "user",
                        "content": (
                            f"Act strictly as {role_label} in Round {self.environment.current_round}.\n"
                            f"Counsel Submission: {user_text}\n"
                            f"Authority Context: {json.dumps(tool_ctx, ensure_ascii=False)[:2000]}\n"
                            "Respond in 2-4 crisp courtroom sentences."
                        ),
                    },
                ],
                max_tokens=360,
                temperature=0.35,
            )

        active_generation_id = 0

        async def _emit_speaker_turn(role_name: str, user_text_for_turn: str, reply: str, hearing_state: str, gen_id: int) -> None:
            if gen_id != active_generation_id:
                return
            turn_id = self.environment.next_turn(role_name, hearing_state, f"{role_name} speaking")
            await websocket.send_json({"type": "speaker.turn_started", "turn_id": turn_id, "speaker": role_name, "hearing_state": hearing_state})
            await websocket.send_json({"type": "courtroom.focus_changed", "speaker": role_name, "turn_id": turn_id})
            self.environment.append_transcript(role_name, reply)
            await websocket.send_json({"type": "output_transcription", "text": reply, "speaker": role_name, "turn_id": turn_id})
            if on_turn_completed is not None:
                await on_turn_completed(role_name, user_text_for_turn, reply)
            await websocket.send_json({
                "type": "turn_complete",
                "turn_id": turn_id,
                "speaker": role_name,
                "hearing_state": hearing_state,
                "voice_profile": AGENT_VOICE_PROFILES.get(role_name, AGENT_VOICE_PROFILES["judge"]),
                "user_text": user_text_for_turn,
                "agent_text": reply,
                "environment": self.environment.to_dict(),
            })
            await websocket.send_json({"type": "speaker.turn_completed", "turn_id": turn_id, "speaker": role_name})
            await websocket.send_json({"type": "agent_status", "agent_id": role_name, "state": "complete"})

        try:
            while True:
                raw_msg = await websocket.receive_text()
                payload = json.loads(raw_msg)
                msg_type = payload.get("type")

                if msg_type == "advance_round":
                    target = int(payload.get("round", self.environment.current_round + 1))
                    self.environment.advance_round(
                        target_round=target,
                        reason="Advocate requested next hearing round.",
                    )
                    await websocket.send_json(
                        {"type": "environment_state", "environment": self.environment.to_dict()}
                    )
                elif msg_type == "confirm_ready":
                    active_generation_id += 1
                    gen_id = active_generation_id
                    self.environment.hearing_state = "CEREMONIAL_AFFIRMATION"
                    msg_text = (
                        "Before we commence, you may take an optional simulated affirmation to speak truthfully "
                        "and rely only upon facts within your knowledge and materials available in this hearing. "
                        "You may choose a Gita-inspired affirmation, a neutral affirmation, or skip."
                    )
                    await _emit_speaker_turn("judge", "Ready to proceed, My Lord.", msg_text, "CEREMONIAL_AFFIRMATION", gen_id)
                    await websocket.send_json({"type": "input_ready"})
                elif msg_type == "confirm_affirmation":
                    active_generation_id += 1
                    gen_id = active_generation_id
                    mode = str(payload.get("mode") or "neutral").lower()
                    note = (
                        "Affirmation (Gita-inspired simulation): I will speak truthfully and present facts honestly."
                        if mode == "gita"
                        else "Affirmation skipped by counsel."
                        if mode == "skip"
                        else "Neutral affirmation recorded for this educational simulation."
                    )
                    self.environment.log_clerk_event("hearing.affirmation", note, "user")
                    open_msg = (
                        "The hearing is now formally open for this educational simulation. "
                        "Learned Counsel for the "
                        f"{self.environment.user_role.title()}, please present your opening submission for Round 1."
                    )
                    await _emit_speaker_turn("judge", note, open_msg, "HEARING_OPEN", gen_id)
                    self.environment.active_speaker = "user"
                    await websocket.send_json({"type": "input_ready"})
                elif msg_type == "pause":
                    await websocket.send_json({"type": "hearing.paused", "environment": self.environment.pause_hearing()})
                elif msg_type == "resume":
                    await websocket.send_json({"type": "hearing.resumed", "environment": self.environment.resume_hearing()})
                    await websocket.send_json({"type": "input_ready"})
                elif msg_type == "interrupt":
                    active_generation_id += 1
                    self.environment.log_clerk_event("speaker.interrupted", "Active speaker interrupted by counsel.")
                    await websocket.send_json({"type": "turn_interrupted", "turn_id": self.environment.turn_id})
                    await websocket.send_json({"type": "input_ready"})
                elif msg_type == "objection":
                    active_generation_id += 1
                    gen_id = active_generation_id
                    ground = str(payload.get("ground") or "relevance").strip()
                    note = str(payload.get("text") or f"Counsel raises objection on ground of {ground}.").strip()
                    self.environment.hearing_state = "OBJECTION_PENDING"
                    self.environment.append_transcript("user", note)
                    await websocket.send_json({"type": "objection.raised", "ground": ground, "party": self.environment.user_role})
                    await websocket.send_json({"type": "agent_status", "agent_id": "judge", "state": "working"})
                    ruling_prompt = (
                        f"Counsel for {self.environment.user_role} has raised an objection on the ground of '{ground}': {note}. "
                        "As Presiding Justice Nyaya under Indian procedural law (BSA 2023 / BNSS / CPC), rule 'SUSTAINED', 'OVERRULED', or 'NOTED' "
                        "and give a 2-sentence reasoned simulated ruling."
                    )
                    reply = await _run_built_in_agent("judge", ruling_prompt, {})
                    ruling_val = "SUSTAINED" if "sustained" in reply.lower() else "OVERRULED" if "overruled" in reply.lower() else "NOTED"
                    obj = self.environment.record_objection(
                        party=self.environment.user_role,
                        ground=ground,
                        ruling=ruling_val,
                        rationale=reply[:300],
                    )
                    await websocket.send_json({"type": "objection.ruled", "objection": obj.to_dict()})
                    await _emit_speaker_turn("judge", note, reply, "JUDGE_RULING", gen_id)
                    self.environment.active_speaker = "user"
                    await websocket.send_json({"type": "input_ready"})
                elif msg_type in ("text", "audio.input.final") and payload.get("text"):
                    user_text = str(payload["text"]).strip()
                    if not user_text:
                        continue
                    if self.environment.paused:
                        self.environment.resume_hearing()
                    active_generation_id += 1
                    gen_id = active_generation_id
                    self.environment.append_transcript("user", user_text)
                    await websocket.send_json({"type": "input_transcription", "text": user_text})

                    speakers = self._select_next_speakers(user_text)
                    tool_ctx = await execute_courtroom_tool(
                        name="search_precedent_cases",
                        args={"query": user_text[:200]},
                        case_context=self.case_context,
                        environment=self.environment,
                    )
                    if on_activity is not None:
                        await on_activity(
                            "courtroom_live_voice",
                            "courtroom_tool_executed",
                            {"tool": "search_precedent_cases", "round": self.environment.current_round},
                        )

                    for idx, role_name in enumerate(speakers):
                        if gen_id != active_generation_id:
                            break
                        await websocket.send_json({"type": "agent_status", "agent_id": role_name, "state": "working"})
                        try:
                            reply = await _run_built_in_agent(role_name, user_text, tool_ctx)
                        except Exception:
                            reply = "I could not complete this response. Please retry your submission."
                        if gen_id != active_generation_id:
                            break
                        state_map = {
                            "opposing_counsel": "DEFENCE_ARGUMENT" if self.environment.ai_opposing_role == "respondent" else "PETITIONER_ARGUMENT",
                            "witness": "CROSS_EXAMINATION",
                            "judge": "JUDICIAL_QUESTION",
                        }
                        await _emit_speaker_turn(
                            role_name,
                            user_text if idx == 0 else "",
                            str(reply).strip(),
                            state_map.get(role_name, "JUDICIAL_QUESTION"),
                            gen_id,
                        )
                    if gen_id == active_generation_id:
                        self.environment.active_speaker = "user"
                        await websocket.send_json({"type": "input_ready"})
        except WebSocketDisconnect:
            logger.info("Client disconnected from KodeKey courtroom WebSocket.")
