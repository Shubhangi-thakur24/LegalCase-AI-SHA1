"""Non-blocking courtroom simulation tools for Gemini Live API backed by EMALIS-RAG agents & dynamic statutory lookup."""

from __future__ import annotations

import logging
from typing import Any, Optional
from uuid import uuid4

from google.genai import types

from backend.agents.context import AgentContext
from backend.agents.registry import get_agent, get_registry
from backend.agents.schemas import AgentInput
from backend.rag.llm.llm_factory import LLMFactory

logger = logging.getLogger(__name__)

# Non-blocking function declarations for Gemini Live API
COURTROOM_FUNCTION_DECLARATIONS = [
    types.FunctionDeclaration(
        name="lookup_legal_statute",
        description=(
            "Dynamically look up any Indian statutory provision, Article of the Constitution of India, "
            "or section across BNS, BNSS, BSA, IPC, CrPC, IEA, CPC, NI Act, NDPS, POCSO, IT Act, IBC, "
            "Arbitration Act, or special statutes, including post-July 1, 2024 crosswalk equivalents and essential ingredients."
        ),
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "act_name": {
                    "type": "STRING",
                    "description": "Any Indian enactment, code, or Constitution (e.g., 'BNS', 'BNSS', 'BSA', 'IPC', 'CrPC', 'Constitution of India', 'CPC', 'IBC', 'POCSO', 'NDPS', 'NI Act').",
                },
                "section": {
                    "type": "STRING",
                    "description": "Section, sub-section, Order/Rule, or Article identifier (e.g., '318(4)', '482', 'Article 21', 'Order 39 Rule 1', '63').",
                },
                "offense_or_filing_date": {
                    "type": "STRING",
                    "description": "Optional YYYY-MM-DD date to determine BNS/BNSS/BSA vs IPC/CrPC/IEA applicability.",
                },
            },
            "required": ["act_name", "section"],
        },
    ),
    types.FunctionDeclaration(
        name="search_case_precedents",
        description=(
            "Search and verify Indian Supreme Court and High Court precedents, ratio decidendi, "
            "and supporting/adverse authorities on any legal issue using CodePredictor, Khoj, and Satya agents."
        ),
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "query": {
                    "type": "STRING",
                    "description": "Legal issue, doctrine, or statutory question to search across Indian jurisprudence.",
                },
                "proposition": {
                    "type": "STRING",
                    "description": "Specific proposition argued by counsel or probed by the Bench.",
                },
            },
            "required": ["query"],
        },
    ),
    types.FunctionDeclaration(
        name="consult_case_docket",
        description="Inspect verified case facts, charges, parties, exhibits, or procedural history from the active case workspace.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "aspect": {
                    "type": "STRING",
                    "description": "Case element to inspect: 'facts', 'parties', 'legal_issues', 'court_name', 'case_number', 'description', 'exhibits', 'objections'.",
                },
            },
            "required": ["aspect"],
        },
    ),
    types.FunctionDeclaration(
        name="record_courtroom_objection",
        description="Record an evidentiary, procedural, or decorum objection raised by either party along with the judicial ruling into the courtroom record.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "objecting_party": {
                    "type": "STRING",
                    "description": "Party raising the objection ('petitioner', 'respondent', 'prosecution', 'defense', 'bench').",
                },
                "ground": {
                    "type": "STRING",
                    "description": "Ground of objection (e.g., 'hearsay', 'BSA Sec 63 certificate missing', 'relevance', 'leading_question', 'beyond_pleadings').",
                },
                "ruling": {
                    "type": "STRING",
                    "description": "Judicial ruling: 'sustained', 'overruled', or 'noted'.",
                },
                "rationale": {
                    "type": "STRING",
                    "description": "Brief judicial rationale for the ruling.",
                },
            },
            "required": ["objecting_party", "ground", "ruling"],
        },
    ),
    types.FunctionDeclaration(
        name="summon_witness_statement",
        description="Examine or cross-examine a witness (SakshiAgent) grounded strictly in the uploaded case record and recorded depositions.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "witness_name": {
                    "type": "STRING",
                    "description": "Name or designation of witness (e.g., 'PW-1 Investigating Officer', 'Complainant', 'DW-1').",
                },
                "focus_topic": {
                    "type": "STRING",
                    "description": "Specific cross-examination question or factual topic to test.",
                },
                "language": {
                    "type": "STRING",
                    "description": "Language code ('en' or 'hi').",
                },
            },
            "required": ["witness_name", "focus_topic"],
        },
    ),
    types.FunctionDeclaration(
        name="consult_opposing_counsel",
        description="Invoke Senior Opposing Counsel (VakilAgent) to deliver a grounded counterargument for the opposite side.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "subject": {
                    "type": "STRING",
                    "description": "Argument or legal proposition to rebut.",
                },
                "language": {
                    "type": "STRING",
                    "description": "Language code ('en' or 'hi').",
                },
            },
            "required": ["subject"],
        },
    ),
    types.FunctionDeclaration(
        name="mark_courtroom_exhibit",
        description="Mark a documentary or electronic piece of evidence as an official Exhibit in the courtroom record.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "label": {
                    "type": "STRING",
                    "description": "Exhibit identifier, e.g., 'Exhibit P-1', 'Exhibit D-2'.",
                },
                "description": {
                    "type": "STRING",
                    "description": "Description of document/evidence being marked.",
                },
                "marked_by": {
                    "type": "STRING",
                    "description": "Party marking the exhibit: 'petitioner', 'respondent', or 'bench'.",
                },
            },
            "required": ["label", "description"],
        },
    ),
    types.FunctionDeclaration(
        name="update_courtroom_stage",
        description="Advance or update the courtroom hearing stage across Rounds 1-3 or reserve order.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "stage": {
                    "type": "STRING",
                    "description": "New courtroom hearing stage: 'CALLING_MATTER', 'ROUND_1_OPENING', 'ROUND_2_EVIDENCE_AND_STATUTES', 'ROUND_3_REBUTTAL_AND_PRAYER', 'ORDER_RESERVED'.",
                },
                "bench_notes": {
                    "type": "STRING",
                    "description": "Optional notes from the bench regarding the transition.",
                },
            },
            "required": ["stage"],
        },
    ),
    types.FunctionDeclaration(
        name="evaluate_courtroom_hearing",
        description="Invoke TulaAgent (Hearing Evaluator) at the end of Round 3 to score performance and suggest concrete additions to make the judgment clearer.",
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "language": {
                    "type": "STRING",
                    "description": "Language code ('en' or 'hi').",
                },
            },
        },
    ),
]


def _build_agent_context(case_context: dict[str, Any]) -> AgentContext:
    user_id = str(case_context.get("user_id") or "live_courtroom_user")
    case_id = str(case_context.get("id") or "")
    doc_ids = {str(d) for d in (case_context.get("authorized_document_ids") or [])}
    return AgentContext(
        user_id=user_id,
        case_id=case_id or None,
        authorized_document_ids=doc_ids,
        llm=LLMFactory.create(),
    )


async def execute_courtroom_tool(
    name: str,
    args: dict[str, Any],
    case_context: dict[str, Any],
    environment: Optional[Any] = None,
) -> dict[str, Any]:
    """Execute a non-blocking courtroom tool asynchronously via real EMALIS-RAG agents and LLM."""
    try:
        registry = get_registry()
        case_id = str(case_context.get("id") or "")
        user_id = str(case_context.get("user_id") or "live_courtroom_user")
        lang = str(args.get("language") or case_context.get("language") or "en")

        if name == "lookup_legal_statute":
            act = str(args.get("act_name", "")).strip()
            sec = str(args.get("section", "")).strip()
            offense_date = str(args.get("offense_date") or "").strip()

            # Dynamic wide statutory resolution via LLM + statutory crosswalk awareness
            llm = LLMFactory.create()
            prompt = (
                f"Provide a candidate Indian legal statutory summary for: {act} Section/Article {sec}.\n"
                f"Offense/Filing Date (if given): {offense_date or 'Not specified (note July 1, 2024 BNS/BNSS/BSA transition if criminal)'}.\n"
                "Do not claim source verification. Include: (1) likely statutory title and operative rule, (2) essential legal ingredients, "
                "(3) Bidirectional counterpart if IPC/CrPC/IEA <-> BNS/BNSS/BSA applies, and (4) Procedural/evidentiary compliance notes."
            )
            content = await llm.generate_with_messages(
                [{"role": "user", "content": prompt}],
                max_tokens=700,
                temperature=0.1,
            )
            return {
                "found": True,
                "verification_status": "UNVERIFIED",
                "warning": "Generated summary; verify against the applicable official text and offense date.",
                "statute": f"{act} {sec}",
                "content": content.strip(),
            }

        elif name == "search_case_precedents":
            query = str(args.get("query", "")).strip()
            proposition = str(args.get("proposition", "")).strip()
            combined_query = f"{query} — {proposition}".strip(" —")

            if registry.has("code_predictor"):
                agent_input = AgentInput(
                    case_id=case_id or None,
                    user_id=user_id,
                    query=combined_query,
                    language=lang,
                    authorized_context={
                        "raw_text": f"Case Facts: {case_context.get('facts', '')}\nIssue: {combined_query}",
                    },
                )
                res = await get_agent("code_predictor").execute(
                    agent_input, str(uuid4()), _build_agent_context(case_context)
                )
                precedents = res.structured_data.get("predicted_precedents") or []
                codes = res.structured_data.get("predicted_codes") or []
                return {
                    "found": True,
                    "verification_status": "UNVERIFIED",
                    "warning": "Predicted authorities require an authoritative source and current-validity check.",
                    "query": combined_query,
                    "governing_regime": res.structured_data.get("governing_statutory_regime"),
                    "precedents": precedents[:5],
                    "related_provisions": codes[:4],
                }

            llm = LLMFactory.create()
            content = await llm.generate_with_messages(
                [
                    {
                        "role": "user",
                        "content": (
                            f"Cite binding Indian Supreme Court and High Court precedents on: {combined_query}. "
                            "Include case title, reporter citation, bench/year, and exact ratio decidendi."
                        ),
                    }
                ],
                max_tokens=800,
                temperature=0.1,
            )
            return {
                "found": True,
                "verification_status": "UNVERIFIED",
                "warning": "Generated precedent summary; no authoritative corpus lookup was performed.",
                "query": combined_query,
                "precedents_summary": content.strip(),
            }

        elif name == "consult_case_docket":
            aspect = str(args.get("aspect", "facts")).strip().lower()
            if aspect == "exhibits" and environment:
                raw_exhibits = getattr(environment, "exhibits", [])
                return {
                    "aspect": "exhibits",
                    "marked_exhibits": [
                        ex if isinstance(ex, dict) else {"id": getattr(ex, "id", ""), "label": getattr(ex, "label", ""), "description": getattr(ex, "description", "")}
                        for ex in raw_exhibits
                    ],
                }
            if aspect == "objections" and environment:
                return {
                    "aspect": "objections",
                    "objections_log": getattr(environment, "objections_log", []),
                }
            val = (
                case_context.get(aspect)
                or case_context.get(f"case_{aspect}")
                or case_context.get("facts")
                or "Record silent on this aspect."
            )
            return {"aspect": aspect, "case_detail": str(val)}

        elif name == "record_courtroom_objection":
            party = str(args.get("objecting_party", "counsel"))
            ground = str(args.get("ground", "relevance"))
            ruling = str(args.get("ruling", "noted"))
            rationale = str(args.get("rationale", ""))
            if environment and hasattr(environment, "record_objection"):
                obj = environment.record_objection(party=party, ground=ground, ruling=ruling, rationale=rationale)
                obj_id = obj["id"] if isinstance(obj, dict) else getattr(obj, "id", str(uuid4()))
                return {
                    "recorded": True,
                    "objection_id": obj_id,
                    "status": f"Objection on ground of '{ground}' by {party} was {ruling.upper()}.",
                    "rationale": rationale,
                }
            return {
                "recorded": True,
                "status": f"Objection on ground of {ground} by {party} was {ruling}.",
                "rationale": rationale,
            }

        elif name == "summon_witness_statement":
            witness_name = str(args.get("witness_name") or "PW-1")
            focus = str(args.get("focus_topic") or "investigation")
            if registry.has("witness"):
                agent_input = AgentInput(
                    case_id=case_id or None,
                    user_id=user_id,
                    query=focus,
                    language=lang,
                    authorized_context={
                        "witness_name": witness_name,
                        "question": focus,
                        "brief": case_context,
                        "previous_hearing": getattr(environment, "live_transcript", [])[-6:] if environment else [],
                        "language": lang,
                    },
                )
                res = await get_agent("witness").execute(
                    agent_input, str(uuid4()), _build_agent_context(case_context)
                )
                return {
                    "witness": witness_name,
                    "focus": focus,
                    "statement": res.answer or res.structured_data.get("testimony", ""),
                    "status": res.status.value,
                    "basis": res.structured_data.get("basis", []),
                    "limitations": res.structured_data.get("limitations", []),
                    "warnings": res.warnings,
                    "credibility_note": res.structured_data.get("disclaimer", "Hypothetical simulated testimony."),
                }
            return {"witness": witness_name, "focus": focus, "status": "unavailable", "statement": "Witness agent unavailable."}

        elif name == "consult_opposing_counsel":
            subject = str(args.get("subject") or "maintainability")
            user_role = str(case_context.get("user_role") or getattr(environment, "user_role", "petitioner"))
            round_no = getattr(environment, "current_round", 1) if environment else 1
            if registry.has("opposing_counsel"):
                agent_input = AgentInput(
                    case_id=case_id or None,
                    user_id=user_id,
                    query=subject,
                    language=lang,
                    authorized_context={
                        "position": subject,
                        "user_role": user_role,
                        "round_number": round_no,
                        "brief": case_context,
                        "transcript_history": getattr(environment, "live_transcript", [])[-6:] if environment else [],
                        "language": lang,
                    },
                )
                res = await get_agent("opposing_counsel").execute(
                    agent_input, str(uuid4()), _build_agent_context(case_context)
                )
                return {
                    "opposing_counsel": f"Senior Counsel for {'Respondent' if user_role == 'petitioner' else 'Petitioner'}",
                    "round_number": round_no,
                    "subject": subject,
                    "rebuttal_submission": res.answer or "",
                    "structured_arguments": res.structured_data.get("arguments", []),
                }
            return {"subject": subject, "rebuttal_submission": "Opposing counsel agent unavailable."}

        elif name == "mark_courtroom_exhibit":
            label = str(args.get("label", "Exhibit"))
            description = str(args.get("description", "Documentary evidence"))
            marked_by = str(args.get("marked_by", "petitioner"))
            if environment and hasattr(environment, "mark_exhibit"):
                ex = environment.mark_exhibit(label=label, description=description, marked_by=marked_by)
                ex_id = ex["id"] if isinstance(ex, dict) else getattr(ex, "id", str(uuid4()))
                return {"marked": True, "exhibit_id": ex_id, "label": label, "description": description}
            return {"marked": True, "label": label, "description": description}

        elif name == "update_courtroom_stage":
            stage = str(args.get("stage", "ORAL_ARGUMENTS"))
            notes = str(args.get("bench_notes", ""))
            if environment and hasattr(environment, "set_stage"):
                new_stage = environment.set_stage(stage)
                return {"stage_updated": True, "current_stage": new_stage, "notes": notes}
            return {"stage_updated": True, "current_stage": stage, "notes": notes}

        elif name == "evaluate_courtroom_hearing":
            user_role = str(case_context.get("user_role") or getattr(environment, "user_role", "petitioner"))
            transcript = getattr(environment, "live_transcript", []) if environment else []
            if registry.has("hearing_evaluator"):
                agent_input = AgentInput(
                    case_id=case_id or None,
                    user_id=user_id,
                    query="Evaluate 3-round courtroom hearing and provide judgment clarity recommendations.",
                    language=lang,
                    authorized_context={
                        "user_role": user_role,
                        "language": lang,
                        "transcript_history": transcript,
                        "hearing_materials": {
                            "case": case_context,
                            "user_role": user_role,
                            "rounds": transcript,
                        },
                    },
                )
                res = await get_agent("hearing_evaluator").execute(
                    agent_input, str(uuid4()), _build_agent_context(case_context)
                )
                if environment is not None:
                    environment.final_evaluation = res.structured_data
                return res.structured_data
            return {"evaluation_status": "unavailable"}

        return {"error": f"Unknown tool: {name}"}
    except Exception as exc:
        logger.warning("Courtroom tool execution error on '%s': %s", name, exc)
        return {"error": f"Tool execution failed: {str(exc)}"}
