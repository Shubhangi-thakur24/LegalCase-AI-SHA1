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
    assert env.stage == "INITIALIZING"

    snapshot = env.initialize()
    assert env.is_initialized
    assert env.stage == "CALLING_MATTER"
    assert snapshot["stage"] == "CALLING_MATTER"

    # Verify participants
    assert len(env.participants) == 5
    assert "judge" in env.participants
    assert "opposing_counsel" in env.participants
    assert "witness" in env.participants
    assert "clerk" in env.participants
    assert "counsel" in env.participants

    # Verify docket
    assert env.docket.title == "Anand Kumar v. State of Maharashtra"
    assert env.docket.case_number == "CRL.WP 452/2026"
    assert "Bombay" in env.docket.court_name

    # Verify announcements
    assert "All rise" in env.clerk_announcement
    assert "Item Number 1" in env.clerk_announcement
    assert "perused the record" in env.bench_opening
    assert "Anand Kumar" in env.bench_opening

    # Verify initial exhibits
    assert len(env.exhibits) >= 2
    assert env.exhibits[0].label == "Exhibit P-1"


def test_courtroom_environment_objection_and_exhibits(sample_case_context):
    env = CourtroomEnvironment(case_data=sample_case_context)
    env.initialize()

    # Record objection
    obj = env.record_objection(
        party="opposing_counsel",
        ground="hearsay",
        ruling="sustained",
        rationale="Statement is based on uncorroborated third-party assertions.",
    )
    assert obj.id == "OBJ-01"
    assert obj.ruling == "sustained"
    assert env.stage == "OBJECTIONS"
    assert len(env.objections) == 1

    # Mark new exhibit
    ex = env.mark_exhibit(
        label="Exhibit D-1",
        description="Audited Software License Invoices",
        marked_by="respondent",
    )
    assert ex.label == "Exhibit D-1"
    assert len(env.exhibits) == 3

    # Advance stage
    new_stage = env.set_stage("WITNESS_EXAMINATION")
    assert new_stage == "WITNESS_EXAMINATION"
    assert env.stage == "WITNESS_EXAMINATION"

    # Verify serialization
    data = env.to_dict()
    assert data["stage"] == "WITNESS_EXAMINATION"
    assert len(data["objections"]) == 1
    assert len(data["exhibits"]) == 3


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

    # 1. Lookup legal statute
    res_statute = await execute_courtroom_tool(
        "lookup_legal_statute",
        {"act_name": "CrPC", "section": "482"},
        sample_case_context,
        environment=env,
    )
    assert res_statute["found"] is True
    assert "Section 482 CrPC" in res_statute["content"]

    # 2. Search case precedents
    res_prec = await execute_courtroom_tool(
        "search_case_precedents",
        {"query": "quashing", "proposition": "quashing of FIR in commercial dispute"},
        sample_case_context,
        environment=env,
    )
    assert res_prec["found"] is True
    assert "Bhajan Lal" in res_prec["citation"]

    # 3. Consult case docket
    res_docket = await execute_courtroom_tool(
        "consult_case_docket",
        {"aspect": "facts"},
        sample_case_context,
        environment=env,
    )
    assert "FIR No. 112/2025" in res_docket["case_detail"]

    # 4. Record objection with environment update
    res_obj = await execute_courtroom_tool(
        "record_courtroom_objection",
        {"objecting_party": "petitioner", "ground": "relevance", "ruling": "overruled", "rationale": "Directly touches the mens rea."},
        sample_case_context,
        environment=env,
    )
    assert res_obj["recorded"] is True
    assert len(env.objections) == 1

    # 5. Summon witness statement
    res_witness = await execute_courtroom_tool(
        "summon_witness_statement",
        {"witness_name": "Inspector R. K. Sharma", "focus_topic": "seizure_memo"},
        sample_case_context,
        environment=env,
    )
    assert "Inspector R. K. Sharma" in res_witness["witness"]
    assert "BNSS/CrPC" in res_witness["statement"]

    # 6. Consult opposing counsel
    res_opp = await execute_courtroom_tool(
        "consult_opposing_counsel",
        {"subject": "maintainability_of_quashing"},
        sample_case_context,
        environment=env,
    )
    assert "Senior Advocate Mr. T. Mehta" in res_opp["opposing_counsel"]
    assert "disputed questions of fact" in res_opp["rebuttal_submission"]

    # 7. Mark exhibit
    res_ex = await execute_courtroom_tool(
        "mark_courtroom_exhibit",
        {"label": "Exhibit P-3", "description": "WhatsApp communications export", "marked_by": "petitioner"},
        sample_case_context,
        environment=env,
    )
    assert res_ex["marked"] is True
    assert len(env.exhibits) == 3

    # 8. Update courtroom stage
    res_stage = await execute_courtroom_tool(
        "update_courtroom_stage",
        {"stage": "COUNTER_ARGUMENTS", "bench_notes": "Counsel for State to respond."},
        sample_case_context,
        environment=env,
    )
    assert res_stage["stage_updated"] is True
    assert env.stage == "COUNTER_ARGUMENTS"


# =====================================================================
# 3. Live Voice Agent Configuration & Execution Tests
# =====================================================================

def test_courtroom_live_voice_agent_config(sample_case_context):
    agent = CourtroomLiveVoiceAgent(
        case_context=sample_case_context,
        model="gemini-3.8-live",
        voice="Puck",
        start_with_init=True,
    )

    # Verify environment attached & initialized
    assert agent.environment.is_initialized
    assert agent.environment.docket.title == sample_case_context["title"]

    # Verify connect config
    config = agent.build_connect_config()
    assert config.response_modalities == ["AUDIO"]
    assert config.speech_config.voice_config.prebuilt_voice_config.voice_name == "Puck"
    assert config.input_audio_transcription is not None
    assert config.output_audio_transcription is not None

    # Verify tools registered in config
    assert len(config.tools) == 1
    decls = config.tools[0].function_declarations
    assert len(decls) >= 8
    tool_names = {d.name for d in decls}
    assert "lookup_legal_statute" in tool_names
    assert "search_case_precedents" in tool_names
    assert "consult_case_docket" in tool_names
    assert "record_courtroom_objection" in tool_names
    assert "summon_witness_statement" in tool_names
    assert "consult_opposing_counsel" in tool_names
    assert "mark_courtroom_exhibit" in tool_names
    assert "update_courtroom_stage" in tool_names

    # Verify system instruction contains Indian legal protocol
    instr = config.system_instruction.parts[0].text
    assert "Justice S. K. Kaul" in instr
    assert "Bharatiya Nyaya Sanhita (BNS)" in instr
    assert "Anand Kumar v. State of Maharashtra" in instr


@pytest.mark.asyncio
async def test_courtroom_live_voice_agent_streaming(sample_case_context):
    agent = CourtroomLiveVoiceAgent(
        case_context=sample_case_context,
        model="gemini-3.8-live",
        api_key="mock_api_key",
        start_with_init=True,
    )

    # Mock client WebSocket
    sent_messages = []

    class MockWebSocket:
        def __init__(self):
            self.closed = False

        async def send_json(self, data):
            sent_messages.append(data)

        async def receive(self):
            # Send one text message, then cancel
            await asyncio.sleep(0.01)
            raise asyncio.CancelledError()

    # Mock Gemini Live session
    mock_session = AsyncMock()
    mock_session.send_realtime_input = AsyncMock()
    mock_session.send_tool_response = AsyncMock()

    class MockServerContent:
        def __init__(self):
            self.model_turn = MagicMock()
            part = MagicMock()
            part.inline_data = MagicMock()
            part.inline_data.data = b"\x00\x01\x02\x03"  # Sample PCM chunk
            self.model_turn.parts = [part]
            self.input_transcription = MagicMock(text="My Lord, I appear for the petitioner.")
            self.output_transcription = MagicMock(text="Yes, Counsel, please address the Court.")
            self.interrupted = False
            self.turn_complete = True

    class MockResponse:
        def __init__(self):
            self.tool_call = None
            self.server_content = MockServerContent()
            self.interaction_status = "IDLE"

    async def mock_receive_gen():
        yield MockResponse()

    mock_session.receive = mock_receive_gen

    class MockLiveContext:
        async def __aenter__(self):
            return mock_session
        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

    mock_ws = MockWebSocket()
    turns_completed = []

    async def on_turn(user_t, agent_t):
        turns_completed.append((user_t, agent_t))

    with patch("backend.courtroom.live_agent.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.aio.live.connect.return_value = MockLiveContext()
        mock_client_cls.return_value = mock_client

        await agent.stream_websocket(mock_ws, on_turn_completed=on_turn)

    # 1. Verify initial courtroom initialization message sent to client
    assert len(sent_messages) > 0
    init_msg = sent_messages[0]
    assert init_msg["type"] == "courtroom_init"
    assert init_msg["environment"]["stage"] == "CALLING_MATTER"
    assert "All rise" in init_msg["environment"]["clerk_announcement"]

    # 2. Verify start_with_init sent opening judicial greeting prompt to Gemini session
    mock_session.send_realtime_input.assert_any_call(
        text=f"The court is in session. As the Presiding Judge, deliver your opening statement welcoming Learned Counsel in '{agent.environment.docket.title}'. Ask Counsel to open their oral submissions on maintainability and the core factual grounds."
    )

    # 3. Verify audio frame, transcripts, and status sent to client
    types_sent = [m["type"] for m in sent_messages]
    assert "audio" in types_sent
    assert "input_transcription" in types_sent
    assert "output_transcription" in types_sent
    assert "status" in types_sent

    # 4. Verify turn completed callback triggered
    await asyncio.sleep(0.05)  # Let background task run
    assert len(turns_completed) == 1
    assert "My Lord" in turns_completed[0][0]
    assert "Yes, Counsel" in turns_completed[0][1]
