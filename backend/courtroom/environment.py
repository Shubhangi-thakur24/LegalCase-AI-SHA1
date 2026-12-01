from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4


@dataclass
class CourtroomDocket:
    case_id: str
    title: str
    court_name: str
    case_number: str
    case_type: str
    parties: str
    facts: str
    legal_issues: str


@dataclass
class CourtroomParticipant:
    role: str  # "judge", "petitioner", "respondent", "witness", "evaluator"
    name: str
    agent_id: str | None = None
    active: bool = True


@dataclass
class CourtroomExhibit:
    id: str
    label: str
    description: str
    marked_by: str = "petitioner"
    admitted_in_round: int = 1
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "exhibit_no": self.label,
            "label": self.label,
            "description": self.description,
            "marked_by": self.marked_by,
            "admitted_in_round": self.admitted_in_round,
            "timestamp": self.timestamp,
        }


@dataclass
class CourtroomObjection:
    id: str
    round: int
    party: str
    ground: str
    ruling: str
    rationale: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "round": self.round,
            "raised_by": self.party,
            "party": self.party,
            "ground": self.ground,
            "ruling": self.ruling,
            "bench_remark": self.rationale,
            "rationale": self.rationale,
            "timestamp": self.timestamp,
        }


@dataclass
class CourtroomEnvironment:
    """Mutable real-time 3-round courtroom state controlled by deterministic judge orchestration."""

    case_data: dict[str, Any]
    session_id: UUID = field(default_factory=uuid4)
    user_role: str = "petitioner"
    current_round: int = 1
    max_rounds: int = 3
    stage: str = "ROUND_1_OPENING"
    hearing_state: str = "INITIALIZING"
    active_speaker: str = "judge"
    bench_mood: str = "attentive_and_probing"
    is_initialized: bool = False
    paused: bool = False
    turn_id: int = 0
    language: str = "en"
    participants: list[CourtroomParticipant] = field(default_factory=list)
    exhibits: list[CourtroomExhibit] = field(default_factory=list)
    objections_log: list[CourtroomObjection] = field(default_factory=list)
    bench_notes: list[str] = field(default_factory=list)
    clerk_events: list[dict[str, Any]] = field(default_factory=list)
    live_transcript: list[dict[str, Any]] = field(default_factory=list)
    final_evaluation: dict[str, Any] | None = None
    docket: CourtroomDocket = field(init=False)

    def __post_init__(self) -> None:
        self.docket = CourtroomDocket(
            case_id=str(self.case_data.get("id") or ""),
            title=str(self.case_data.get("title") or "Untitled Matter"),
            court_name=str(self.case_data.get("court_name") or "High Court of Judicature"),
            case_number=str(self.case_data.get("case_number") or "Pending Registration"),
            case_type=str(self.case_data.get("case_type") or "Criminal / Writ"),
            parties=str(self.case_data.get("parties") or "Petitioner vs. Respondent"),
            facts=str(self.case_data.get("facts") or self.case_data.get("description") or ""),
            legal_issues=str(self.case_data.get("legal_issues") or ""),
        )
        if not self.participants:
            self.participants = [
                CourtroomParticipant(role="judge", name="Justice Nyaya", agent_id="judge"),
                CourtroomParticipant(
                    role=self.user_role.lower(),
                    name="Advocate (You)",
                    agent_id=None,
                ),
                CourtroomParticipant(
                    role=self.ai_opposing_role,
                    name="Senior Advocate Vakil",
                    agent_id="opposing_counsel",
                ),
                CourtroomParticipant(role="witness", name="Sakshi (Witness)", agent_id="witness"),
                CourtroomParticipant(role="court_clerk", name="Court Clerk", agent_id="court_clerk"),
                CourtroomParticipant(role="evaluator", name="Justice Tula", agent_id="hearing_evaluator"),
            ]

    @property
    def ai_opposing_role(self) -> str:
        return "respondent" if self.user_role.lower() == "petitioner" else "petitioner"

    def log_clerk_event(self, event_type: str, detail: str, speaker: str | None = None) -> dict[str, Any]:
        evt = {
            "id": str(uuid4()),
            "turn_id": self.turn_id,
            "round": self.current_round,
            "hearing_state": self.hearing_state,
            "event_type": event_type,
            "speaker": speaker or self.active_speaker,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.clerk_events.append(evt)
        return evt

    def initialize(self) -> dict[str, Any]:
        self.current_round = 1
        self.stage = "ROUND_1_OPENING"
        self.hearing_state = "COURT_OPENING"
        self.active_speaker = "judge"
        self.is_initialized = True
        if not self.bench_notes:
            self.bench_notes.append(
                f"Matter called out: {self.docket.title} ({self.docket.case_number}). "
                f"Learned Counsel for {self.user_role.title()} may open arguments for Round 1."
            )
        self.log_clerk_event("hearing.initialized", f"Hearing initialized for {self.docket.title}", "judge")
        return self.to_dict()

    def pause_hearing(self) -> dict[str, Any]:
        self.paused = True
        self.log_clerk_event("hearing.paused", "Hearing paused by counsel/bench.")
        return self.to_dict()

    def resume_hearing(self) -> dict[str, Any]:
        self.paused = False
        self.log_clerk_event("hearing.resumed", "Hearing resumed.")
        return self.to_dict()

    def next_turn(self, speaker: str, hearing_state: str, reason: str = "") -> int:
        self.turn_id += 1
        self.active_speaker = speaker
        self.hearing_state = hearing_state
        if reason:
            self.log_clerk_event("speaker.turn_started", reason, speaker)
        return self.turn_id

    def set_stage(self, stage: str) -> str:
        normalized = str(stage or "ORAL_ARGUMENTS").strip().upper()
        self.stage = normalized
        if "ROUND_1" in normalized:
            self.current_round = 1
        elif "ROUND_2" in normalized or "WITNESS" in normalized:
            self.current_round = 2
        elif "ROUND_3" in normalized or "REBUTTAL" in normalized:
            self.current_round = 3
        elif "ORDER_RESERVED" in normalized or "COMPLETED" in normalized:
            self.current_round = self.max_rounds
            self.active_speaker = "evaluator"
        return self.stage

    def advance_round(self, target_round: int | None = None, reason: str = "") -> dict[str, Any]:
        next_round = target_round if target_round is not None else self.current_round + 1
        if next_round > self.max_rounds:
            self.current_round = self.max_rounds
            self.stage = "ORDER_RESERVED"
            self.active_speaker = "evaluator"
        else:
            self.current_round = max(1, next_round)
            stage_map = {
                1: "ROUND_1_OPENING",
                2: "ROUND_2_EVIDENCE_AND_STATUTES",
                3: "ROUND_3_REBUTTAL_AND_PRAYER",
            }
            self.stage = stage_map[self.current_round]
            self.active_speaker = "judge"

        if reason:
            self.bench_notes.append(f"[Round {self.current_round}] {reason}")
        return {
            "current_round": self.current_round,
            "stage": self.stage,
            "active_speaker": self.active_speaker,
            "bench_note": reason,
        }

    def record_objection(
        self,
        party: str = "counsel",
        ground: str = "relevance",
        ruling: str = "noted",
        rationale: str = "",
        **kwargs: Any,
    ) -> CourtroomObjection:
        # Accept legacy keyword aliases seamlessly
        resolved_party = str(kwargs.get("raised_by") or party)
        resolved_rationale = str(kwargs.get("bench_remark") or rationale)
        entry = CourtroomObjection(
            id=str(uuid4()),
            round=self.current_round,
            party=resolved_party,
            ground=ground,
            ruling=ruling.upper(),
            rationale=resolved_rationale,
        )
        self.objections_log.append(entry)
        self.bench_notes.append(f"Objection ({entry.ruling}): {resolved_rationale or ground}")
        return entry

    def mark_exhibit(
        self,
        label: str,
        description: str,
        marked_by: str = "petitioner",
    ) -> CourtroomExhibit:
        exhibit = CourtroomExhibit(
            id=str(uuid4()),
            label=label,
            description=description,
            marked_by=marked_by,
            admitted_in_round=self.current_round,
        )
        self.exhibits.append(exhibit)
        self.bench_notes.append(f"Marked {label}: {description}")
        return exhibit

    def admit_exhibit(
        self,
        exhibit_label: str,
        document_title: str,
        relevance_note: str = "",
    ) -> dict[str, Any]:
        desc = f"{document_title} ({relevance_note})".strip(" ()")
        return self.mark_exhibit(label=exhibit_label, description=desc).to_dict()

    def append_transcript(self, speaker: str, text: str) -> None:
        if not text.strip():
            return
        self.live_transcript.append(
            {
                "id": str(uuid4()),
                "round": self.current_round,
                "speaker": speaker,
                "content": text.strip(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": str(self.session_id),
            "user_role": self.user_role,
            "ai_opposing_role": self.ai_opposing_role,
            "current_round": self.current_round,
            "max_rounds": self.max_rounds,
            "stage": self.stage,
            "hearing_state": self.hearing_state,
            "active_speaker": self.active_speaker,
            "bench_mood": self.bench_mood,
            "is_initialized": self.is_initialized,
            "paused": self.paused,
            "turn_id": self.turn_id,
            "clerk_events": self.clerk_events[-15:],
            "participants": [
                {
                    "role": p.role,
                    "name": p.name,
                    "agent_id": p.agent_id,
                    "active": p.active,
                }
                for p in self.participants
            ],
            "docket": {
                "case_id": self.docket.case_id,
                "title": self.docket.title,
                "court_name": self.docket.court_name,
                "case_number": self.docket.case_number,
                "case_type": self.docket.case_type,
                "parties": self.docket.parties,
                "facts": self.docket.facts,
                "legal_issues": self.docket.legal_issues,
            },
            "exhibits": [ex.to_dict() for ex in self.exhibits],
            "objections_log": [obj.to_dict() for obj in self.objections_log],
            "bench_notes": self.bench_notes[-10:],
            "transcript_count": len(self.live_transcript),
            "final_evaluation": self.final_evaluation,
        }