"""Deterministic report assembly from persisted courtroom records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.database.models import Case, CourtroomSession


DISCLAIMER = (
    "This report summarizes a simulated AI-assisted evaluation and may contain errors or omissions. "
    "It does not establish legal facts, constitute an official court document or legal opinion, "
    "or determine the outcome of real litigation. Independently review all information before relying on it."
)


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _value(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in record:
            return record[key]
    return None


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item.strip()]


def _agent_outputs(rounds: list[dict[str, Any]], speaker: str) -> list[dict[str, Any]]:
    outputs: list[dict[str, Any]] = []
    for turn in rounds:
        if turn.get("speaker") != speaker:
            continue
        result = _mapping(_value(turn, "agent_result", "agentResult"))
        structured = _mapping(_value(result, "structured_data", "structuredData"))
        outputs.append({
            "round_id": turn.get("id"),
            "round": turn.get("round"),
            "recorded_at": turn.get("created_at", turn.get("createdAt")),
            "status": result.get("status"),
            "summary": turn.get("content"),
            "structured_data": structured or None,
            "available": bool(structured or turn.get("content")),
        })
    return outputs


def _evidence_register(rounds: list[dict[str, Any]], agents: dict[str, Any]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    by_key: dict[tuple[Any, ...], dict[str, Any]] = {}

    def add(reference: dict[str, Any], *, speaker: str, round_id: Any, origin: str, argument: dict[str, Any] | None = None) -> None:
        citation_id = reference.get("id")
        source_id = _value(reference, "source_id", "sourceId")
        document_id = _value(reference, "document_id", "documentId")
        chunk_id = _value(reference, "chunk_id", "chunkId")
        page = _value(reference, "page_number", "pageNumber", "page")
        citation = reference.get("citation") or reference.get("label")
        excerpt = reference.get("excerpt")
        primary_id = document_id or source_id or citation_id
        key = (primary_id, page, citation, excerpt)
        entry = by_key.get(key)
        if entry is None and (source_id or document_id):
            alt_key = (source_id or document_id, page, citation, excerpt)
            entry = by_key.get(alt_key)
        if entry is None:
            entry = {
                "register_id": f"reference-{len(entries) + 1}",
                "source_id": source_id,
                "document_id": document_id,
                "reference_id": citation_id if source_id is None and document_id is None else None,
                "chunk_id": chunk_id,
                "paragraph_id": _value(reference, "paragraph_id", "paragraphId"),
                "page": page,
                "citation": citation,
                "excerpt": excerpt,
                "reference_type": _value(reference, "kind", "reference_type", "referenceType") or origin,
                "source_title": _value(reference, "document_title", "documentTitle", "source_title", "sourceTitle"),
                "agent_reported_verification_status": _value(reference, "verification_status", "verificationStatus"),
                "verification_status": "not_independently_verified",
                "independently_verified": False,
                "references": [],
            }
            entries.append(entry)
            by_key[key] = entry
            if source_id and document_id:
                by_key[(source_id, page, citation, excerpt)] = entry
                by_key[(document_id, page, citation, excerpt)] = entry
        else:
            for field, candidate in (
                ("source_id", source_id), ("document_id", document_id), ("chunk_id", chunk_id),
                ("paragraph_id", _value(reference, "paragraph_id", "paragraphId")),
                ("source_title", _value(reference, "document_title", "documentTitle", "source_title", "sourceTitle")),
                ("agent_reported_verification_status", _value(reference, "verification_status", "verificationStatus")),
                ("reference_type", _value(reference, "kind", "reference_type", "referenceType")),
            ):
                if entry.get(field) is None and candidate is not None:
                    entry[field] = candidate
            if source_id is not None or document_id is not None:
                if entry.get("reference_id") in {source_id, document_id}:
                    entry["reference_id"] = None
        provenance = {"speaker": speaker, "round_id": round_id, "origin": origin}
        if argument:
            provenance["argument_id"] = _value(argument, "argument_id", "argumentId")
            provenance["argument_title"] = argument.get("title")
        if provenance not in entry["references"]:
            entry["references"].append(provenance)

    for turn in rounds:
        input_metadata = _mapping(_value(turn, "input_metadata", "inputMetadata"))
        attached_references = _value(input_metadata, "source_references", "sourceReferences")
        if isinstance(attached_references, list):
            for reference in attached_references:
                if isinstance(reference, dict):
                    add(
                        {**reference, "verification_status": "user_attached_unverified"},
                        speaker="user", round_id=turn.get("id"),
                        origin="user_attached_research_reference",
                    )
        citations = turn.get("citations")
        if isinstance(citations, list):
            for citation in citations:
                if isinstance(citation, dict):
                    add(citation, speaker=str(turn.get("speaker") or "unknown"), round_id=turn.get("id"), origin="persisted_turn_citation")

    for output in agents.get("vakil", {}).get("outputs", []):
        structured = _mapping(output.get("structured_data"))
        arguments = _value(structured, "arguments")
        if not isinstance(arguments, list):
            continue
        for argument in arguments:
            if not isinstance(argument, dict):
                continue
            refs = _value(argument, "evidence_refs", "evidenceRefs")
            if isinstance(refs, list):
                for reference in refs:
                    if isinstance(reference, dict):
                        add(reference, speaker="opposing_counsel", round_id=output.get("round_id"), origin="persisted_vakil_evidence_reference", argument=argument)
            authorities = _value(argument, "authority_refs", "authorityRefs")
            if isinstance(authorities, list):
                for authority in authorities:
                    if isinstance(authority, str) and authority.strip():
                        add({"citation": authority.strip(), "reference_type": "legal_authority_reference", "verification_status": "requires_verification"}, speaker="opposing_counsel", round_id=output.get("round_id"), origin="persisted_vakil_authority_reference", argument=argument)
    return entries


def build_courtroom_report(case: Case, session: CourtroomSession, *, generated_at: datetime | None = None) -> dict[str, Any]:
    """Assemble report data without inference, document retrieval, or mutation."""
    now = generated_at or datetime.now(timezone.utc)
    rounds = [item for item in (session.rounds or []) if isinstance(item, dict)]
    evaluation = _mapping(session.evaluation)
    evaluation_data = _mapping(_value(evaluation, "structured_data", "structuredData"))
    tula_status = _value(evaluation, "status")
    evaluation_status = _value(evaluation_data, "evaluation_status", "evaluationStatus")
    evaluation_at = session.completed_at

    agents = {
        "nyaya": {"name": "Nyaya", "role": "Simulated judicial-style assessment", "outputs": _agent_outputs(rounds, "judge")},
        "vakil": {"name": "Vakil", "role": "Simulated opposing counsel", "outputs": _agent_outputs(rounds, "opposing_counsel")},
        "sakshi": {
            "name": "Sakshi", "role": "Simulated hypothetical witness",
            "outputs": _agent_outputs(rounds, "witness"),
            "disclaimer": "AI-generated hypothetical testimony for practice; not a real witness statement or evidence.",
        },
        "tula": {
            "name": "Tula", "role": "Hearing evaluator",
            "available": bool(evaluation_data), "status": tula_status,
            "evaluation_status": evaluation_status,
            "structured_data": evaluation_data or None,
            "errors": _strings(evaluation.get("errors")),
            "warnings": _strings(evaluation.get("warnings")),
        },
    }
    evidence = _evidence_register(rounds, agents)
    user_turns = sum(1 for turn in rounds if turn.get("speaker") == "user")
    speakers = list(dict.fromkeys(str(turn.get("speaker")) for turn in rounds if turn.get("speaker")))

    summary: list[str] = [f"The persisted session contains {len(rounds)} hearing turn(s), including {user_turns} user submission(s)."]
    if isinstance(case.title, str) and case.title.strip():
        summary.append(f"Case context: {case.title.strip()}.")
    overall = _value(evaluation_data, "overall_score", "overallScore")
    explanation = _value(evaluation_data, "overall_score_explanation", "overallScoreExplanation")
    if isinstance(overall, (int, float)) and not isinstance(overall, bool):
        summary.append(f"Tula recorded an overall score of {overall}; no overall score scale was recorded." if _value(evaluation_data, "overall_max", "overallMax") is None else f"Tula recorded an overall score of {overall}.")
    if isinstance(explanation, str) and explanation.strip():
        summary.append(f"Tula's recorded assessment: {explanation.strip()}")
    for item in _strings(_value(evaluation_data, "strengths"))[:3]:
        summary.append(f"Evaluator-reported strength: {item}")
    for item in _strings(_value(evaluation_data, "weaknesses"))[:3]:
        summary.append(f"Evaluator-reported weakness: {item}")

    tula_complete = str(evaluation_status or "").strip().lower() in {"complete", "completed", "success"}
    report_complete = session.status == "completed" and bool(evaluation_data) and str(tula_status or "").lower() in {"success", "completed", "complete"} and tula_complete
    findings = {
        "supported_arguments": [],
        "partially_supported_arguments": [],
        "strengths": _strings(_value(evaluation_data, "strengths")),
        "weaknesses": _strings(_value(evaluation_data, "weaknesses")),
        "unaddressed_issues": _strings(_value(evaluation_data, "unaddressed_issues", "unaddressedIssues")),
        "unsupported_claims": _strings(_value(evaluation_data, "unsupported_claims", "unsupportedClaims")),
        "unverified_authorities": _strings(_value(evaluation_data, "unverified_authorities", "unverifiedAuthorities")),
        "unresolved_contradictions": _strings(_value(evaluation_data, "unresolved_contradictions", "unresolvedContradictions")),
        "missing_information": _strings(_value(evaluation_data, "missing_information", "missingInformation")),
        "unresolved_questions": [item for output in agents["nyaya"]["outputs"] for item in _strings(_value(_mapping(output.get("structured_data")), "unresolved_questions", "unresolvedQuestions"))],
        "vakil_reported_information_gaps": [
            item
            for output in agents["vakil"]["outputs"]
            for argument in (_value(_mapping(output.get("structured_data")), "arguments") or []) if isinstance(argument, dict)
            for item in _strings(_value(argument, "information_gaps", "informationGaps"))
        ],
        "vakil_referenced_authorities": [
            item
            for output in agents["vakil"]["outputs"]
            for argument in (_value(_mapping(output.get("structured_data")), "arguments") or []) if isinstance(argument, dict)
            for item in _strings(_value(argument, "authority_refs", "authorityRefs"))
        ],
    }
    deficiencies: list[str] = []
    dimensions = _value(evaluation_data, "dimension_scores", "dimensionScores")
    if isinstance(dimensions, list):
        for dimension in dimensions:
            if isinstance(dimension, dict):
                label = _value(dimension, "dimension", "label") or "Evaluation dimension"
                deficiencies.extend(f"{label}: {item}" for item in _strings(dimension.get("deficiencies")))
    findings["reported_dimension_deficiencies"] = deficiencies

    limitations: list[dict[str, Any]] = []
    for source, values in (
        ("Tula evaluation", _strings(_value(evaluation_data, "limitations"))),
        ("Nyaya assessment", [item for output in agents["nyaya"]["outputs"] for item in _strings(_value(_mapping(output.get("structured_data")), "limitations"))]),
        ("Vakil assessment", [item for output in agents["vakil"]["outputs"] for item in _strings(_value(_mapping(output.get("structured_data")), "overall_limitations", "overallLimitations"))]),
    ):
        limitations.extend({"source": source, "text": item} for item in values)
    limitations.append({"source": "Evidence provenance", "text": "Report generation did not retrieve source documents or independently verify citations. Agent-reported verification labels are preserved as claims, not treated as verified results."})
    if not agents["nyaya"]["outputs"]:
        limitations.append({"source": "Nyaya", "text": "No persisted Nyaya output was available for this session."})
    if not agents["vakil"]["outputs"]:
        limitations.append({"source": "Vakil", "text": "No persisted Vakil output was available for this session."})
    if not evaluation_data:
        limitations.append({"source": "Tula", "text": "No persisted Tula evaluation was available; evaluator findings and recommendations are unavailable."})
    elif not tula_complete:
        limitations.append({"source": "Tula", "text": f"The persisted evaluation is incomplete or has status {evaluation_status or tula_status or 'unavailable'}."})

    recommendations = [
        {"description": item, "related_finding": None, "supporting_evidence_references": [], "suggested_verification_action": None, "provenance": "persisted_tula_recommended_improvement"}
        for item in _strings(_value(evaluation_data, "recommended_improvements", "recommendedImprovements"))
    ]
    case_data = {
        "id": str(case.id), "title": case.title,
        "case_number": getattr(case, "case_number", None), "case_type": getattr(case, "case_type", None),
        "court_name": getattr(case, "court_name", None), "recorded_language": getattr(case, "language", None),
        "parties": getattr(case, "parties", None),
        "description": getattr(case, "description", None), "facts": getattr(case, "facts", None),
        "legal_issues": getattr(case, "legal_issues", None),
    }
    session_data = {
        "id": str(session.id), "case_id": str(session.case_id), "status": session.status,
        "position": session.position, "created_at": session.created_at,
        "updated_at": session.updated_at, "completed_at": session.completed_at,
        "last_activity_at": session.updated_at, "transcript_turn_count": len(rounds),
        "recorded_speakers": speakers, "evaluation_status": evaluation_status or tula_status,
    }
    return {
        "application_name": "LegalCase AI",
        "title": "Simulated Courtroom Evaluation Report",
        "report_status": "complete" if report_complete else "incomplete",
        "generated_at": now,
        "evaluation_at": evaluation_at,
        "case": case_data,
        "session": session_data,
        "executive_summary": summary,
        "hearing_summary": {
            "recorded_turn_count": len(rounds), "user_submission_count": user_turns,
            "recorded_speakers": speakers, "summary_type": "metadata_only_not_generated_narrative",
        },
        "hearing_turns": rounds,
        "agents": agents,
        "evidence_register": evidence,
        "findings": findings,
        "recommendations": recommendations,
        "limitations": limitations,
        "provenance": {
            "session_id": str(session.id), "case_id": str(case.id),
            "transcript_source": "persisted courtroom session rounds",
            "evaluation_source": "persisted courtroom session evaluation JSON",
            "agent_outputs_source": "persisted agent_result fields on hearing rounds",
            "generated_summary": False,
            "source_documents_retrieved": False,
            "citations_independently_verified": False,
            "evidence_reference_count": len(evidence),
            "note": "The report is assembled from stored records only. Agent-reported citation statuses are retained separately and are not treated as independent verification.",
        },
        "disclaimer": DISCLAIMER,
    }


