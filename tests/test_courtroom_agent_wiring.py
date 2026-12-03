import pytest
from uuid import uuid4
from backend.services.agent_activity import record_agent_activity


def sync_step(coro):
    """Step a single coroutine to completion synchronously without loopback sockets."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value


class MockNested:
    async def __aenter__(self):
        return self
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


class MockDB:
    def __init__(self):
        self.added = []
        self.flushed = False

    def add(self, item):
        self.added.append(item)

    def begin_nested(self):
        return MockNested()

    async def flush(self):
        self.flushed = True


def test_courtroom_agents_record_live_activities():
    db = MockDB()
    user_id = uuid4()
    case_id = uuid4()
    
    # Record Vakil argument activity
    coro_vakil = record_agent_activity(
        db,
        user_id=user_id,
        case_id=case_id,
        agent_id="courtroom_vakil",
        action="agent_vakil_argued",
        title="Vakil · Opposing Argument Presented",
        detail={"argument": "Submitted rebuttal on Section 482 maintainability."},
    )
    act_vakil = sync_step(coro_vakil)
    assert act_vakil is not None
    assert act_vakil.action == "agent_vakil_argued"
    assert act_vakil.resource_id == str(case_id)

    # Record Sakshi witness examination
    coro_sakshi = record_agent_activity(
        db,
        user_id=user_id,
        case_id=case_id,
        agent_id="courtroom_sakshi",
        action="agent_sakshi_testified",
        title="Sakshi · Witness Examination Conducted",
        detail={"witness": "IO Sharma", "focus": "seizure memo"},
    )
    act_sakshi = sync_step(coro_sakshi)
    assert act_sakshi is not None
    assert act_sakshi.action == "agent_sakshi_testified"

    # Record Nyaya judicial order
    coro_nyaya = record_agent_activity(
        db,
        user_id=user_id,
        case_id=case_id,
        agent_id="courtroom_nyaya",
        action="agent_nyaya_assessed",
        title="Nyaya · Judicial Bench Order Formulated",
        detail={"inquiry": "Mandatory Section 35(3) BNSS notice"},
    )
    act_nyaya = sync_step(coro_nyaya)
    assert act_nyaya is not None
    assert act_nyaya.action == "agent_nyaya_assessed"

    # Record Tula hearing evaluation
    coro_tula = record_agent_activity(
        db,
        user_id=user_id,
        case_id=case_id,
        agent_id="courtroom_tula",
        action="agent_tula_evaluated",
        title="Tula · Hearing Evaluator Scored Round",
        detail={"overall_score": 88, "rubric": "Statutory Precision"},
    )
    act_tula = sync_step(coro_tula)
    assert act_tula is not None
    assert act_tula.action == "agent_tula_evaluated"
    assert len(db.added) == 4
    print("ALL 4 COURTROOM AGENT ACTIVITIES VERIFIED")
