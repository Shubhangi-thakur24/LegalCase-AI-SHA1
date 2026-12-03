"""Tests for Gemini Live API voice agent and full courtroom simulator environment."""

import asyncio
import base64
import json
from uuid import uuid4
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.courtroom.environment import (
    CourtroomEnvironment,
    CourtroomDocket,
    CourtroomParticipant,
    CourtroomObjection,
    CourtroomExhibit,
)
from backend.courtroom.live_agent import CourtroomLiveVoiceAgent
from backend.courtroom.tools import (
    COURTROOM_FUNCTION_DECLARATIONS,
    execute_courtroom_tool,
)


@pytest.fixture
def sample_case_context():
    return {
        "id": str(uuid4()),
        "title": "Anand Kumar v. State of Maharashtra",
        "case_number": "CRL.WP 452/2026",
        "court_name": "High Court of Judicature at Bombay",
        "case_type": "Criminal Writ Petition / Quashing",
        "parties": "Anand Kumar v. State of Maharashtra & Anr.",
        "facts": "FIR No. 112/2025 registered at Bandra Police Station alleging cheating under Section 420 IPC arising out of a software licensing contract dispute.",
        "legal_issues": "Whether a civil breach of commercial agreement can be criminalized; applicability of Bhajan Lal guideline No. 7 and Section 528 BNSS.",
        "user_role": "petitioner",
        "session_id": str(uuid4()),
    }


# =====================================================================
# 1. Courtroom Environment Tests
# =====================================================================

def test_courtroom_environment_initialization(sample_case_context):
    env = CourtroomEnvironment(case_data=sample_case_context, session_id=sample_case_context["session_id"], user_role="petitioner")
    assert not env.is_initialized
    assert env.hearing_state == "INITIALIZING"
    assert env.stage == "ROUND_1_OPENING"

    snapshot = env.initialize()
    assert env.is_initialized
    assert env.hearing_state == "COURT_OPENING"
    assert env.stage == "ROUND_1_OPENING"
    assert snapshot["hearing_state"] == "COURT_OPENING"

    roles = {p.role for p in env.participants}
    assert {"judge", "petitioner", "respondent", "witness", "court_clerk", "evaluator"}.issubset(roles)

    assert env.docket.title == "Anand Kumar v. State of Maharashtra"
    assert env.docket.case_number == "CRL.WP 452/2026"
    assert "Bombay" in env.docket.court_name
    assert len(env.bench_notes) >= 1
    assert "Anand Kumar" in env.bench_notes[0]


def test_courtroom_environment_objection_and_exhibits(sample_case_context):
    env = CourtroomEnvironment(case_data=sample_case_context)
    env.initialize()

    obj = env.record_objection(
        party="opposing_counsel",
        ground="hearsay",
        ruling="sustained",
        rationale="Statement is based on uncorroborated third-party assertions.",
    )
    assert obj.id
    assert obj.ruling == "SUSTAINED"
    assert len(env.objections_log) == 1

    ex = env.mark_exhibit(
        label="Exhibit D-1",
        description="Audited Software License Invoices",
        marked_by="respondent",
    )
    assert ex.label == "Exhibit D-1"
    assert len(env.exhibits) == 1

    new_stage = env.set_stage("WITNESS_EXAMINATION")
    assert new_stage == "WITNESS_EXAMINATION"
    assert env.stage == "WITNESS_EXAMINATION"
    assert env.current_round == 2

    data = env.to_dict()
    assert data["stage"] == "WITNESS_EXAMINATION"
    assert len(data["objections_log"]) == 1
    assert len(data["exhibits"]) == 1


# =====================================================================
# 2. Non-blocking Tools Tests
# =====================================================================

def test_courtroom_function_declarations_non_blocking():
    assert len(COURTROOM_FUNCTION_DECLARATIONS) >= 8
    for decl in COURTROOM_FUNCTION_DECLARATIONS:
        # Every live tool must have non-blocking behavior
        assert decl.behavior == "NON_BLOCKING", f"{decl.name} must be NON_BLOCKING"
        assert decl.name
        assert decl.description
        assert hasattr(decl.parameters, "type") or "type" in decl.parameters


@pytest.mark.asyncio
async def test_execute_courtroom_tools(sample_case_context):
    env = CourtroomEnvironment(case_data=sample_case_context)
    env.initialize()

    fake_llm = MagicMock()
    fake_llm.generate_with_messages = AsyncMock(
        return_value="Section 482 CrPC / Section 528 BNSS preserves inherent High Court quashing powers (State of Haryana v. Bhajan Lal)."
    )
    empty_registry = MagicMock()
    empty_registry.has.return_value = False

    with patch("backend.courtroom.tools.LLMFactory.create", return_value=fake_llm), \
         patch("backend.courtroom.tools.get_registry", return_value=empty_registry):
        res_statute = await execute_courtroom_tool(
            "lookup_legal_statute",
            {"act_name": "CrPC", "section": "482"},
            sample_case_context,
            environment=env,
        )
        assert res_statute["found"] is True
        assert "Section 482" in res_statute["content"]

        res_prec = await execute_courtroom_tool(
            "search_case_precedents",
            {"query": "quashing", "proposition": "quashing of FIR in commercial dispute"},
            sample_case_context,
            environment=env,
        )
        assert res_prec["found"] is True
        assert "Bhajan Lal" in res_prec["precedents_summary"]

    res_docket = await execute_courtroom_tool(
        "consult_case_docket",
        {"aspect": "facts"},
        sample_case_context,
        environment=env,
    )
    assert "FIR No. 112/2025" in res_docket["case_detail"]

    res_obj = await execute_courtroom_tool(
        "record_courtroom_objection",
        {"objecting_party": "petitioner", "ground": "relevance", "ruling": "overruled", "rationale": "Directly touches the mens rea."},
        sample_case_context,
        environment=env,
    )
    assert res_obj["recorded"] is True
    assert len(env.objections_log) == 1

    res_ex = await execute_courtroom_tool(
        "mark_courtroom_exhibit",
        {"label": "Exhibit P-3", "description": "WhatsApp communications export", "marked_by": "petitioner"},
        sample_case_context,
        environment=env,
    )
    assert res_ex["marked"] is True
    assert len(env.exhibits) == 1

    res_stage = await execute_courtroom_tool(
        "update_courtroom_stage",
        {"stage": "COUNTER_ARGUMENTS", "bench_notes": "Counsel for State to respond."},
        sample_case_context,
        environment=env,
    )
    assert res_stage["stage_updated"] is True
    assert env.stage == "COUNTER_ARGUMENTS"


def test_courtroom_live_voice_agent_config(sample_case_context):
    fake_llm = MagicMock()
    with patch("backend.rag.llm.llm_factory.LLMFactory.create", return_value=fake_llm):
        agent = CourtroomLiveVoiceAgent(
            case_context=sample_case_context,
            model="gemini-3.8-live",
            voice="Puck",
            start_with_init=True,
        )

    agent.environment.initialize()
    assert agent.environment.is_initialized
    assert agent.environment.docket.title == sample_case_context["title"]

    instr = agent._build_system_instruction()
    assert "Justice Nyaya" in instr
    assert "BNS" in instr
    assert "Anand Kumar v. State of Maharashtra" in instr


@pytest.mark.asyncio
async def test_courtroom_live_voice_agent_streaming(sample_case_context):
    fake_llm = MagicMock()
    fake_llm.generate_with_messages = AsyncMock(
        return_value="Counsel for Petitioner, the matter is called out. Please state your opening submission."
    )
    with patch("backend.rag.llm.llm_factory.LLMFactory.create", return_value=fake_llm):
        agent = CourtroomLiveVoiceAgent(
            case_context=sample_case_context,
            start_with_init=True,
        )

    sent_messages = []

    class MockWebSocket:
        async def send_json(self, data):
            sent_messages.append(data)

        async def receive_text(self):
            await asyncio.sleep(0.01)
            raise asyncio.CancelledError()

    turns_completed = []

    async def on_turn(speaker, user_t, agent_t):
        turns_completed.append((speaker, user_t, agent_t))

    with pytest.raises(asyncio.CancelledError):
        await agent.stream_websocket(MockWebSocket(), on_turn_completed=on_turn)

    types_sent = [m["type"] for m in sent_messages]
    assert "agent_status" in types_sent
    assert "output_transcription" in types_sent
    assert "turn_complete" in types_sent
    assert len(turns_completed) == 1
    assert "Counsel for Petitioner" in turns_completed[0][2]
