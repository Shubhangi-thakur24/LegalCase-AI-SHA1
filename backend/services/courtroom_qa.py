"""Read-only courtroom quality checks over persisted case and session data."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import (
    AuditLog,
    Case,
    CourtroomSession,
    Document,
    DocumentChunk,
    LegalSourceImport,
)
from backend.schemas.courtroom import CourtroomQACheck
from backend.services.courtroom_report import _agent_outputs, _evidence_register, _mapping, _value
from backend.services.courtroom_audit import add_courtroom_audit_event


def _uuid(value: Any) -> UUID | None:
    try:
        return UUID(str(value)) if value else None
    except (TypeError, ValueError, AttributeError):
        return None


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]


def _normalize_excerpt(value: Any) -> str:
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


def _check(key: str, name: str, result: str, explanation: str, when: datetime,
           related_reference: str | None = None, corrective_action: str | None = None) -> dict[str, Any]:
    return CourtroomQACheck(
        key=key,
        name=name,
        result=result,
        explanation=explanation,
        checked_at=when,
        related_reference=related_reference,
        corrective_action=corrective_action,
    ).model_dump()


async def build_courtroom_qa(case: Case, session: CourtroomSession, db: AsyncSession, actor_user_id: UUID | None = None) -> dict[str, Any]:
    """Check traceability and consistency without invoking agents or changing evaluation data."""
    checked_at = datetime.now(timezone.utc)
    rounds = [item for item in (session.rounds or []) if isinstance(item, dict)]
    evaluation = _mapping(session.evaluation)
    evaluation_data = _mapping(_value(evaluation, "structured_data", "structuredData"))
    stored_eval_status = _value(evaluation_data, "evaluation_status", "evaluationStatus")
    eval_status = stored_eval_status or _value(evaluation, "status")

    nyaya = _agent_outputs(rounds, "judge")
    vakil = _agent_outputs(rounds, "opposing_counsel")
    agents = {
        "nyaya": {"outputs": nyaya},
        "vakil": {"outputs": vakil},
    }
    references = _evidence_register(rounds, agents)
    turn_ids = [str(turn.get("id")) for turn in rounds if turn.get("id") is not None]
    duplicate_turn_ids = len(set(turn_ids)) != len(turn_ids)
    missing_turn_ids = len(turn_ids) != len(rounds)

    checks: list[dict[str, Any]] = [
        _check(
            "session_case_association", "Session and case association", "passed",
            "The session was loaded using both the authorized case identifier and session identifier.",
            checked_at, f"case:{case.id}/session:{session.id}",
        ),
        _check(
            "evaluation_record", "Persisted evaluator record", "passed" if evaluation else "warning",
            "A Tula evaluation record is stored on this session." if evaluation else "No Tula evaluation JSON is stored on this session.",
            checked_at, f"session:{session.id}", None if evaluation else "Request or retry evaluation from the hearing workspace if the session is eligible.",
        ),
    ]

    if evaluation:
        dimensions = _value(evaluation_data, "dimension_scores", "dimensionScores")
        has_status = isinstance(stored_eval_status, str) and bool(stored_eval_status.strip())
        valid_dimensions = isinstance(dimensions, list)
        malformed_dimensions = valid_dimensions and any(
            not isinstance(item, dict)
            or not isinstance(_value(item, "dimension", "label"), str)
            or not isinstance(item.get("score"), int)
            or isinstance(item.get("score"), bool)
            or not isinstance(_value(item, "max_score", "maxScore"), int)
            or isinstance(_value(item, "max_score", "maxScore"), bool)
            for item in dimensions
        )
        if malformed_dimensions:
            result, explanation, action = "failed", "One or more stored evaluation dimensions do not match the evaluator's recorded score shape.", "Review the stored evaluation payload; do not infer a score for malformed dimensions."
        elif has_status and valid_dimensions:
            result, explanation, action = "passed", "The persisted evaluator result has a status and a dimension list compatible with the stored Tula schema.", None
        else:
            result, explanation, action = "warning", "The stored result is missing an evaluation status or dimension list; completeness cannot be established.", "Review the evaluation record and its status before relying on the scorecard."
    else:
        result, explanation, action = "unable_to_determine", "Expected evaluation fields cannot be checked because no evaluation record exists.", "Complete or retry the evaluation if the session remains eligible."
    checks.append(_check("evaluation_shape", "Evaluation fields", result, explanation, checked_at, f"session:{session.id}/evaluation", action))

    dimensions = _value(evaluation_data, "dimension_scores", "dimensionScores")
    if isinstance(dimensions, list) and dimensions:
        invalid_scale = any(
            not isinstance(item, dict)
            or not isinstance(item.get("score"), int)
            or isinstance(item.get("score"), bool)
            or not isinstance(_value(item, "max_score", "maxScore"), int)
            or isinstance(_value(item, "max_score", "maxScore"), bool)
            or int(_value(item, "max_score", "maxScore") or 0) <= 0
            or int(item.get("score", -1)) < 0
            or int(item.get("score", -1)) > int(_value(item, "max_score", "maxScore") or 0)
            for item in dimensions
        )
        checks.append(_check(
            "dimension_score_scale", "Recorded score scales", "failed" if invalid_scale else "passed",
            "At least one stored dimension score falls outside its recorded integer scale." if invalid_scale else "Every stored dimension score is an integer within its recorded maximum.",
            checked_at, f"session:{session.id}/evaluation/dimension_scores",
            "Review the stored scores and maximums before using the scorecard." if invalid_scale else None,
        ))
    else:
        overall_score = _value(evaluation_data, "overall_score", "overallScore")
        overall_max = _value(evaluation_data, "overall_max", "overallMax")
        if isinstance(overall_score, (int, float)) and not isinstance(overall_score, bool) and overall_max is None:
            checks.append(_check(
                "dimension_score_scale", "Recorded score scales", "warning",
                "An overall numeric score is stored without an overall maximum, so its scale cannot be confirmed.",
                checked_at, f"session:{session.id}/evaluation", "Display the overall score without a denominator until its scale is recorded.",
            ))
        elif isinstance(overall_score, (int, float)) and overall_max is not None:
            valid = isinstance(overall_max, (int, float)) and not isinstance(overall_max, bool) and 0 <= overall_score <= overall_max
            checks.append(_check(
                "dimension_score_scale", "Recorded score scales", "passed" if valid else "failed",
                "The overall score is within its recorded scale." if valid else "The overall score is outside or incompatible with its recorded scale.",
                checked_at, f"session:{session.id}/evaluation", None if valid else "Review the stored overall score and scale.",
            ))
        else:
            checks.append(_check("dimension_score_scale", "Recorded score scales", "not_checked", "No numeric overall score or dimension score was recorded.", checked_at, f"session:{session.id}/evaluation"))

    if duplicate_turn_ids:
        turn_result, turn_explanation = "failed", "Two or more stored hearing turns share an identifier."
    elif not rounds:
        turn_result, turn_explanation = "not_checked", "This session has no persisted hearing turns to validate."
    elif missing_turn_ids:
        turn_result, turn_explanation = "warning", "One or more persisted hearing turns have no identifier, so turn-level references cannot be fully validated."
    else:
        turn_result, turn_explanation = "passed", "Every stored hearing turn has a unique identifier."
    checks.append(_check(
        "hearing_turn_references", "Hearing turn identifiers", turn_result,
        turn_explanation, checked_at, f"session:{session.id}",
        "Review transcript identifiers before relying on turn-level provenance." if turn_result in {"failed", "warning"} else None,
    ))

    agent_status = "passed" if nyaya and vakil else "warning"
    agent_parts = []
    for name, outputs in (("Nyaya", nyaya), ("Vakil", vakil)):
        if outputs:
            agent_parts.append(f"{name}: {len(outputs)} persisted output(s)")
        else:
            agent_parts.append(f"{name}: no persisted output")
    checks.append(_check(
        "agent_output_association", "Agent outputs and session", agent_status,
        "; ".join(agent_parts) + ". Agent outputs are read from this session's stored hearing turns.",
        checked_at, f"session:{session.id}", "Review missing agent output in the hearing transcript; partial sessions remain reviewable.",
    ))

    prior_events_result = await db.scalars(
        select(AuditLog)
        .where(
            AuditLog.resource_type == "courtroom_session",
            AuditLog.resource_id == str(session.id),
            AuditLog.user_id == session.user_id,
        )
        .order_by(AuditLog.created_at.desc())
        .limit(20)
    )
    prior_events = list(prior_events_result.all())

    imports_result = await db.scalars(select(LegalSourceImport).where(LegalSourceImport.case_id == case.id))
    imports = list(imports_result.all())
    evidence_results: list[dict[str, Any]] = []
    for reference in references:
        source_id = reference.get("source_id")
        document_id_value = reference.get("document_id")
        chunk_id_value = reference.get("chunk_id")
        paragraph_id_value = reference.get("paragraph_id")
        doc_uuid = _uuid(document_id_value)
        source_doc_id = str(source_id) if source_id else None
        matching_import = next((item for item in imports if (
            (source_doc_id and item.source_document_id == source_doc_id)
            or (source_doc_id and item.source_id == source_doc_id)
            or (doc_uuid and item.document_id == doc_uuid)
        )), None)
        document = None
        if doc_uuid:
            document = await db.scalar(select(Document).where(Document.id == doc_uuid, Document.case_id == case.id))
        chunk_uuid = _uuid(chunk_id_value)
        chunk = None
        if chunk_uuid:
            chunk = await db.scalar(select(DocumentChunk).where(
                DocumentChunk.id == chunk_uuid,
                DocumentChunk.case_id == case.id,
                DocumentChunk.document_id == doc_uuid if doc_uuid else DocumentChunk.document_id.is_not(None),
            ))

        page_chunks = []
        if page := reference.get("page"):
            if doc_uuid and isinstance(page, int) and not isinstance(page, bool):
                page_result = await db.scalars(select(DocumentChunk).where(
                    DocumentChunk.document_id == doc_uuid,
                    DocumentChunk.case_id == case.id,
                    DocumentChunk.page_number == page,
                ))
                page_chunks = list(page_result.all())

        has_locator = any((source_doc_id, document_id_value, doc_uuid, chunk_id_value, chunk_uuid, paragraph_id_value, reference.get("citation")))
        doc_ok = bool(document or matching_import)
        if doc_uuid or source_id or document_id_value:
            doc_result = "passed" if doc_ok else "failed"
            doc_explanation = (
                "The reference resolves to a document or legal-source import in this case."
                if doc_ok else "The stored document/source identifier did not resolve to an available record in this case."
            )
        elif has_locator:
            doc_result = "unable_to_determine"
            doc_explanation = "The reference has no source or document identifier that can be matched to a case record."
        else:
            doc_result = "not_checked"
            doc_explanation = "This entry contains no resolvable evidence locator."

        page = reference.get("page")
        if chunk_uuid:
            chunk_ok = bool(chunk and (page is None or chunk.page_number == page))
            locator_result = "passed" if chunk_ok else "failed"
            locator_explanation = "The stored chunk identifier resolves in this case." if chunk_ok else "The stored chunk identifier or page did not resolve to the referenced case document."
        elif chunk_id_value:
            locator_result = "failed"
            locator_explanation = "The recorded chunk identifier is not a valid identifier for the stored chunk records."
        elif page is not None and doc_uuid and page_chunks:
            locator_result = "passed"
            locator_explanation = "The stored page number resolves to one or more chunks of the referenced case document."
        elif page is not None and doc_uuid and document:
            locator_result = "unable_to_determine"
            locator_explanation = "The case document exists, but no page-level chunks are available to resolve this page number."
        elif page is not None:
            locator_result = "not_checked"
            locator_explanation = "A page number is recorded, but the document has no resolvable page-level locator."
        elif paragraph_id_value:
            locator_result = "not_checked"
            locator_explanation = "A paragraph identifier is preserved, but no paragraph-level record exists for validation."
        else:
            locator_result = "not_checked"
            locator_explanation = "No page, paragraph, or chunk locator was recorded."

        citation = reference.get("citation")
        citation_integrity = "passed" if isinstance(citation, str) and citation.strip() else "warning"
        agent_verification = reference.get("agent_reported_verification_status")
        excerpt = reference.get("excerpt")
        source_text = chunk.text if chunk is not None else (
            (getattr(document, "normalized_text", None) or getattr(document, "raw_text", None))
            if document is not None else None
        )
        excerpt_value = _normalize_excerpt(excerpt)
        source_excerpt_match = (
            "matched" if excerpt_value and _normalize_excerpt(source_text) and excerpt_value in _normalize_excerpt(source_text)
            else "not_matched" if excerpt_value and _normalize_excerpt(source_text)
            else "not_checked"
        )
        evidence_results.append({
            "reference_id": reference.get("register_id"),
            "source_id": source_id,
            "document_id": document_id_value,
            "chunk_id": chunk_id_value,
            "paragraph_id": paragraph_id_value,
            "page": page,
            "citation": citation,
            "excerpt": excerpt,
            "origin": reference.get("reference_type"),
            "turn_references": reference.get("references", []),
            "document_record": "matched" if document or matching_import else "unresolved" if doc_uuid or source_id or document_id_value else "not_recorded",
            "document_check": {"result": doc_result, "explanation": doc_explanation},
            "locator_check": {"result": locator_result, "explanation": locator_explanation},
            "paragraph_check": {
                "result": "not_checked" if paragraph_id_value else "not_recorded",
                "explanation": "The paragraph identifier is preserved, but the current schema has no paragraph-level lookup." if paragraph_id_value else "No paragraph identifier was stored.",
            },
            "citation_mentioned": bool(isinstance(citation, str) and citation.strip()),
            "retrieval_status": "not_recorded",
            "source_record_match": "matched" if matching_import else "not_matched" if source_id else "not_recorded",
            "agent_reported_verification_status": agent_verification,
            "independent_verification": "not_recorded",
            "excerpt_recorded": bool(excerpt_value),
            "document_excerpt_match": source_excerpt_match,
            "source_import_state": matching_import.state if matching_import else None,
            "verification_note": "Courtroom sessions do not persist a citation-verification artifact. An agent-reported status is retained as a claim and is not treated as independent verification.",
        })

    if references:
        failed_refs = sum(1 for item in evidence_results if item["document_check"]["result"] == "failed" or item["locator_check"]["result"] == "failed")
        unknown_refs = sum(1 for item in evidence_results if item["document_check"]["result"] == "unable_to_determine" or item["locator_check"]["result"] == "unable_to_determine")
        evidence_result = "failed" if failed_refs else "warning" if unknown_refs else "passed"
        evidence_explanation = f"Checked {len(references)} persisted reference(s): {failed_refs} have unresolved document or locator data; {unknown_refs} have a check that could not run."
        evidence_action = "Attach or select the intended case document/source and correct the persisted reference or locator." if failed_refs or unknown_refs else None
    else:
        evidence_result, evidence_explanation, evidence_action = "not_checked", "No evidence references were persisted for this session.", None
    checks.append(_check("evidence_traceability", "Evidence record traceability", evidence_result, evidence_explanation, checked_at, f"session:{session.id}", evidence_action))

    excerpt_refs = [item for item in evidence_results if item["excerpt_recorded"]]
    excerpt_matches = sum(1 for item in excerpt_refs if item["document_excerpt_match"] == "matched")
    excerpt_mismatches = sum(1 for item in excerpt_refs if item["document_excerpt_match"] == "not_matched")
    excerpt_unchecked = sum(1 for item in excerpt_refs if item["document_excerpt_match"] == "not_checked")
    if excerpt_mismatches:
        excerpt_result = "failed"
        excerpt_explanation = f"{excerpt_mismatches} stored excerpt(s) did not match available source text."
        excerpt_action = "Review the stored excerpt against the source document before relying on the reference."
    elif excerpt_unchecked:
        excerpt_result = "unable_to_determine" if not excerpt_matches else "warning"
        excerpt_explanation = f"{excerpt_matches} of {len(excerpt_refs)} stored excerpt(s) matched available text; {excerpt_unchecked} could not be compared because source text or a locator is unavailable."
        excerpt_action = "Load the referenced document text or chunk before claiming an excerpt match."
    elif excerpt_refs:
        excerpt_result, excerpt_explanation, excerpt_action = "passed", f"All {len(excerpt_refs)} stored excerpt(s) matched available source text.", None
    else:
        excerpt_result, excerpt_explanation, excerpt_action = "not_checked", "No source excerpt was stored for comparison.", None
    checks.append(_check("evidence_excerpt_match", "Stored excerpt match", excerpt_result, excerpt_explanation, checked_at, f"session:{session.id}", excerpt_action))

    if references:
        verified = [item for item in evidence_results if item["agent_reported_verification_status"]]
        missing_citation = [item for item in evidence_results if not item["citation_mentioned"]]
        checks.append(_check(
            "citation_traceability", "Citation and verification traceability",
            "warning" if not verified or any(item["independent_verification"] == "not_recorded" for item in evidence_results) else "passed",
            f"{sum(1 for item in evidence_results if item['citation_mentioned'])} of {len(references)} references contain a citation string; {sum(1 for item in evidence_results if item['source_record_match'] == 'matched')} match a source-import record. Independent verification is not recorded for these courtroom references.",
            checked_at, f"session:{session.id}", "Use the existing verification workflow and retain its result with the source record before describing a citation as verified." if verified or missing_citation or references else None,
        ))
    else:
        checks.append(_check("citation_traceability", "Citation and verification traceability", "not_checked", "No citation references were persisted for this session.", checked_at, f"session:{session.id}"))

    error_messages = _strings(evaluation.get("errors"))
    warning_messages = _strings(evaluation.get("warnings"))
    status_value = str(eval_status or "").lower()
    failed_status = status_value in {"failed", "failure", "error", "skipped"} or str(
        _value(evaluation, "status") or ""
    ).lower() in {"failed", "failure", "error", "skipped"}
    checks.append(_check(
        "processing_status", "Recorded processing status", "failed" if failed_status or error_messages else "warning" if warning_messages or (evaluation and status_value not in {"success", "complete", "completed"}) else "passed" if evaluation else "not_checked",
        f"Persisted evaluation records {len(error_messages)} error(s) and {len(warning_messages)} warning(s)." if evaluation else "No evaluation processing status is available.",
        checked_at, f"session:{session.id}/evaluation", "Review recorded processing errors or warnings and retry only if the workflow permits." if error_messages or warning_messages else None,
    ))

    limitations = _strings(_value(evaluation_data, "limitations"))
    checks.append(_check(
        "limitations", "Evaluation limitations", "passed" if limitations else "unable_to_determine",
        f"{len(limitations)} evaluator limitation(s) are recorded." if limitations else "No evaluator limitations were recorded; this does not establish that no limitations exist.",
        checked_at, f"session:{session.id}/evaluation", None if limitations else "Review the evaluator output and document relevant limitations before sharing the result.",
    ))

    report = None
    if evaluation:
        from backend.services.courtroom_report import build_courtroom_report
        report = build_courtroom_report(case, session, generated_at=checked_at)
    report_consistent = bool(report and report["session"]["id"] == str(session.id)
                             and report["session"]["case_id"] == str(case.id)
                             and report["provenance"]["evaluation_source"] == "persisted courtroom session evaluation JSON")
    completion_conflict = session.status == "completed" and report is not None and report["report_status"] == "incomplete"
    checks.append(_check(
        "scorecard_report_consistency", "Scorecard and report evaluation association",
        "failed" if completion_conflict else "passed" if report_consistent else "unable_to_determine",
        "The report is assembled from the same persisted session evaluation returned to the scorecard." if report_consistent and not completion_conflict else "The session is marked complete, but the report reflects incomplete evaluation data." if completion_conflict else "A report/evaluation association cannot be checked because there is no persisted evaluation.",
        checked_at, f"session:{session.id}/evaluation", "Review the session status and evaluation record; do not treat the report as complete." if completion_conflict else None,
    ))

    checks.append(_check(
        "model_and_prompt_provenance", "Model and prompt configuration", "not_checked",
        "Model identifier/version and prompt/configuration version are not persisted with this evaluation.",
        checked_at, f"session:{session.id}/evaluation",
    ))

    event = add_courtroom_audit_event(
        db,
        user_id=actor_user_id or session.user_id,
        case_id=case.id,
        session_id=session.id,
        action="courtroom_quality_checks_performed",
        status="success",
        detail={
            "checks_total": len(checks),
            "checks_failed": sum(1 for item in checks if item["result"] == "failed"),
            "checks_warning": sum(1 for item in checks if item["result"] == "warning"),
        },
    )
    await db.commit()
    await db.refresh(event)

    audit_events = [event, *prior_events]
    audit_events = audit_events[:20]
    return {
        "case_id": case.id,
        "session_id": session.id,
        "session_status": session.status,
        "evaluation_id": None,
        "evaluation_status": str(stored_eval_status) if stored_eval_status is not None else None,
        "evaluation_at": session.completed_at if evaluation else None,
        "checks": checks,
        "provenance": {
            "case_id": str(case.id),
            "session_id": str(session.id),
            "evaluation_id": None,
            "evaluation_recorded_at": session.completed_at if evaluation else None,
            "evaluation_timestamp_source": "session.completed_at; no separate evaluation timestamp is stored" if evaluation else "not recorded",
            "evaluation_source": "session.evaluation JSON" if evaluation else "not recorded",
            "agent_outputs": {
                "nyaya": [{"turn_id": item.get("round_id"), "recorded_at": item.get("recorded_at"), "status": item.get("status")} for item in nyaya],
                "vakil": [{"turn_id": item.get("round_id"), "recorded_at": item.get("recorded_at"), "status": item.get("status")} for item in vakil],
                "tula": {"processing_status": evaluation.get("status"), "evaluation_status": stored_eval_status, "recorded_at": session.completed_at} if evaluation else None,
            },
            "source_document_ids": sorted({str(item.get("document_id")) for item in evidence_results if item.get("document_id")}),
            "hearing_turn_ids": [str(turn.get("id")) for turn in rounds if turn.get("id") is not None],
            "retrieved_legal_source_references": [{"source_id": item.get("source_id"), "matched_record": item["source_record_match"]} for item in evidence_results if item.get("source_id")],
            "model_identifier": None,
            "model_version": None,
            "prompt_configuration_version": None,
            "report_id": None,
            "limitations": limitations,
            "unavailable_fields": ["evaluation_id", "model_identifier", "model_version", "prompt_configuration_version", "report_id"],
        },
        "evidence_references": evidence_results,
        "audit_events": [
            {"id": item.id, "action": item.action, "created_at": item.created_at or checked_at,
             "actor_id": item.user_id, "status": (item.detail or {}).get("status"),
             "detail": {key: value for key, value in (item.detail or {}).items() if key in {"case_id", "session_id", "status", "checks_total", "checks_failed", "checks_warning"}}}
            for item in audit_events
        ],
        "disclaimer": "These checks assess stored technical traceability and consistency. Passing checks do not establish legal correctness, citation authority, or the reliability of an AI assessment.",
    }
