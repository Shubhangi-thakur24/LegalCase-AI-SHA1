import asyncio
import json
import os
import sys
import tempfile
import time
from unittest.mock import AsyncMock

from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.registry import AGENT_REGISTRY, get_agent
from backend.agents.schemas import AgentInput
from backend.document_intelligence.schemas import (
    DocExtractionResult,
    Language,
    ProcessingStatus,
)

results = {}

async def test_dox():
    print("Testing 1. Dox (doc / DocAgent)...")
    agent = get_agent("doc")
    
    # Create a temporary file to extract
    with tempfile.NamedTemporaryFile("w+", delete=False, suffix=".txt", encoding="utf-8") as f:
        f.write("IN THE HIGH COURT OF DELHI AT NEW DELHI\nSUIT NO. 101 OF 2024\nPetitioner v. Respondent\nJUDGMENT\n1. The petitioner filed this petition under Article 226.")
        temp_path = f.name

    try:
        doc_id = "doc-test-101"
        inp = AgentInput(
            request_id="req-doc-1",
            workflow_id="wf-doc-1",
            case_id="case-101",
            document_ids=[doc_id],
            authorized_context={
                "documents": [
                    {
                        "document_id": doc_id,
                        "storage_path": temp_path,
                        "filename": "test_order.txt",
                        "mime_type": "text/plain",
                        "file_size": os.path.getsize(temp_path),
                    }
                ]
            }
        )
        ctx = AgentContext(
            user_id="usr-1",
            case_id="case-101",
            authorized_document_ids={doc_id}
        )
        res = await agent.execute(inp, "trace-doc-1", ctx)
        results["doc"] = {
            "status": res.status.value,
            "duration_ms": res.duration_ms,
            "completed_stages": res.completed_stages,
            "errors": res.errors,
            "warnings": res.warnings,
            "has_evidence": len(res.evidence) > 0,
            "structured_keys": list((res.structured_data or {}).keys()),
        }
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

async def test_document_classification():
    print("Testing 2. Varg (document_classification)...")
    agent = get_agent("document_classification")
    doc_id = "doc-varg-1"
    inp = AgentInput(
        request_id="req-varg-1",
        workflow_id="wf-varg-1",
        case_id="case-101",
        document_ids=[doc_id],
        authorized_context={
            "documents": [
                {
                    "document_id": doc_id,
                    "extracted_text": "IN THE HIGH COURT OF DELHI\nJUDGMENT\nThe appeal is dismissed.",
                }
            ]
        }
    )
    ctx = AgentContext(user_id="usr-1", case_id="case-101", authorized_document_ids={doc_id})
    res = await agent.execute(inp, "trace-varg-1", ctx)
    results["document_classification"] = {
        "status": res.status.value,
        "duration_ms": res.duration_ms,
        "completed_stages": res.completed_stages,
        "errors": res.errors,
        "warnings": res.warnings,
        "structured_keys": list((res.structured_data or {}).keys()),
    }

async def test_pehchaan():
    print("Testing 3. Pehchaan (legal_entity)...")
    agent = get_agent("pehchaan")
    doc_id = "doc-pehchaan-1"
    inp = AgentInput(
        request_id="req-pehchaan-1",
        workflow_id="wf-pehchaan-1",
        case_id="case-101",
        document_ids=[doc_id],
        authorized_context={
            "documents": [
                {
                    "document_id": doc_id,
                    "extracted_text": "Justice Sanjay Kishan Kaul delivered the judgment in Ramesh Kumar v. State of Delhi.",
                }
            ]
        }
    )
    ctx = AgentContext(user_id="usr-1", case_id="case-101", authorized_document_ids={doc_id})
    res = await agent.execute(inp, "trace-pehchaan-1", ctx)
    results["pehchaan"] = {
        "status": res.status.value,
        "duration_ms": res.duration_ms,
        "completed_stages": res.completed_stages,
        "errors": res.errors,
        "warnings": res.warnings,
        "structured_keys": list((res.structured_data or {}).keys()),
    }

async def test_case_retrieval_and_ecourts():
    print("Testing 4 & 5. ECourtsAgent & MilaanAgent (case_retrieval)...")
    for name in ["ecourts", "case_retrieval"]:
        agent = get_agent(name)
        inp = AgentInput(
            request_id=f"req-{name}-1",
            workflow_id=f"wf-{name}-1",
            case_id="case-101",
            query="demolition notice under municipal corporation act",
            authorized_context={"filters": {"year": 2024}}
        )
        ctx = AgentContext(user_id="usr-1", case_id="case-101")
        res = await agent.execute(inp, f"trace-{name}-1", ctx)
        results[name] = {
            "status": res.status.value,
            "duration_ms": res.duration_ms,
            "completed_stages": res.completed_stages,
            "errors": res.errors,
            "warnings": res.warnings,
            "structured_keys": list((res.structured_data or {}).keys()),
        }

async def test_legal_research():
    print("Testing 6. Khoj (legal_research)...")
    agent = get_agent("legal_research")
    doc_id = "doc-khoj-1"
    inp = AgentInput(
        request_id="req-khoj-1",
        workflow_id="wf-khoj-1",
        case_id="case-101",
        document_ids=[doc_id],
        query="What was held regarding limitation period?",
        authorized_context={"retrieved_passages": []}
    )
    ctx = AgentContext(user_id="usr-1", case_id="case-101", authorized_document_ids={doc_id})
    res = await agent.execute(inp, "trace-khoj-1", ctx)
    results["legal_research"] = {
        "status": res.status.value,
        "duration_ms": res.duration_ms,
        "completed_stages": res.completed_stages,
        "errors": res.errors,
        "warnings": res.warnings,
        "structured_keys": list((res.structured_data or {}).keys()),
    }

async def test_summarization():
    print("Testing 7. SaarAgent (summarization)...")
    llm = type("MockLLM", (), {})()
    llm.generate_with_messages = AsyncMock(return_value=json.dumps({
        "title": "Commercial Dispute Summary",
        "overview": "Dispute over delivery of goods.",
        "sections": [{"heading": "Facts", "content": "Goods delivered."}],
        "key_points": ["Quantity disputed"],
        "unresolved_questions": [],
        "limitations": []
    }))
    llm.model = "mock-model"
    agent = get_agent("summarization")
    agent._llm = llm
    inp = AgentInput(
        request_id="req-saar-1",
        workflow_id="wf-saar-1",
        query="Dispute between Alpha and Beta",
        language="en"
    )
    ctx = AgentContext(user_id="usr-1", llm=llm)
    res = await agent.execute(inp, "trace-saar-1", ctx)
    results["summarization"] = {
        "status": res.status.value,
        "duration_ms": res.duration_ms,
        "completed_stages": res.completed_stages,
        "errors": res.errors,
        "warnings": res.warnings,
        "structured_keys": list((res.structured_data or {}).keys()),
    }

async def test_orchestrator():
    print("Testing 8. SutradharAgent (orchestrator)...")
    agent = get_agent("orchestrator")
    inp = AgentInput(
        request_id="req-orch-1",
        workflow_id="wf-orch-1",
        case_id="case-101",
        query="Search and summarize case precedent",
        authorized_context={"filters": {}}
    )
    ctx = AgentContext(user_id="usr-1", case_id="case-101")
    res = await agent.execute(inp, "trace-orch-1", ctx)
    results["orchestrator"] = {
        "status": res.status.value,
        "duration_ms": res.duration_ms,
        "completed_stages": res.completed_stages,
        "errors": res.errors,
        "warnings": res.warnings,
        "structured_keys": list((res.structured_data or {}).keys()),
    }

async def test_courtroom_agents():
    print("Testing 9, 10, 11, 12. Courtroom agents (opposing_counsel, judge, hearing_evaluator, witness)...")
    
    # 9. Vakil (opposing counsel)
    vakil_llm = type("L", (), {})()
    vakil_llm.generate_with_messages = AsyncMock(return_value=json.dumps({
        "challenged_position": "Claim maintainable",
        "arguments": [],
        "overall_limitations": [],
        "unverified_issues": []
    }))
    vakil = get_agent("opposing_counsel")
    vakil._llm = vakil_llm
    v_inp = AgentInput(request_id="r-v", workflow_id="w-v", query="Claim maintainable", authorized_context={"position": "Claim maintainable"})
    res_v = await vakil.execute(v_inp, "t-v", AgentContext(user_id="u-1", llm=vakil_llm))
    results["opposing_counsel"] = {
        "status": res_v.status.value,
        "duration_ms": res_v.duration_ms,
        "completed_stages": res_v.completed_stages,
        "errors": res_v.errors,
        "warnings": res_v.warnings,
        "structured_keys": list((res_v.structured_data or {}).keys()),
    }

    # 10. Nyaya (judge)
    nyaya_llm = type("L", (), {})()
    nyaya_llm.generate_with_messages = AsyncMock(return_value=json.dumps({
        "overall_assessment": "Matter requires evidence",
        "issues_assessed": [],
        "unresolved_questions": [],
        "missing_information": [],
        "limitations": []
    }))
    nyaya = get_agent("judge")
    nyaya._llm = nyaya_llm
    n_inp = AgentInput(request_id="r-n", workflow_id="w-n", query="pos", authorized_context={"position": "pos", "opposing_arguments": []})
    res_n = await nyaya.execute(n_inp, "t-n", AgentContext(user_id="u-1", llm=nyaya_llm))
    results["judge"] = {
        "status": res_n.status.value,
        "duration_ms": res_n.duration_ms,
        "completed_stages": res_n.completed_stages,
        "errors": res_n.errors,
        "warnings": res_n.warnings,
        "structured_keys": list((res_n.structured_data or {}).keys()),
    }

    # 11. Tula (hearing evaluator)
    tula_llm = type("L", (), {})()
    tula_llm.generate_with_messages = AsyncMock(return_value=json.dumps({
        "evaluation_status": "complete",
        "dimension_scores": [],
        "overall_score": 4,
        "overall_score_explanation": "Good arguments",
        "strengths": ["Clear facts"],
        "weaknesses": [],
        "unaddressed_issues": [],
        "unsupported_claims": [],
        "unverified_authorities": [],
        "unresolved_contradictions": [],
        "missing_information": [],
        "recommended_improvements": [],
        "limitations": []
    }))
    tula = get_agent("hearing_evaluator")
    tula._llm = tula_llm
    t_inp = AgentInput(request_id="r-t", workflow_id="w-t", authorized_context={"hearing_materials": {"arg": "val"}})
    res_t = await tula.execute(t_inp, "t-t", AgentContext(user_id="u-1", llm=tula_llm))
    results["hearing_evaluator"] = {
        "status": res_t.status.value,
        "duration_ms": res_t.duration_ms,
        "completed_stages": res_t.completed_stages,
        "errors": res_t.errors,
        "warnings": res_t.warnings,
        "structured_keys": list((res_t.structured_data or {}).keys()),
    }

    # 12. Sakshi (witness)
    witness_llm = type("L", (), {})()
    witness_llm.generate_with_messages = AsyncMock(return_value=json.dumps({
        "testimony": "I observed the agreement being signed on 10 January.",
        "basis": "Firsthand presence",
        "limitations": ["Did not inspect goods"]
    }))
    sakshi = get_agent("witness")
    sakshi._llm = witness_llm
    w_inp = AgentInput(request_id="r-w", workflow_id="w-w", authorized_context={"brief": {"event": "signing"}, "position": "present"})
    res_w = await sakshi.execute(w_inp, "t-w", AgentContext(user_id="u-1", llm=witness_llm))
    results["witness"] = {
        "status": res_w.status.value,
        "duration_ms": res_w.duration_ms,
        "completed_stages": res_w.completed_stages,
        "errors": res_w.errors,
        "warnings": res_w.warnings,
        "structured_keys": list((res_w.structured_data or {}).keys()),
    }

async def test_citation_and_similar_case():
    print("Testing 13 & 14. Satya & Saman...")
    # 13. Satya (citation verification)
    satya = get_agent("citation_verification")
    s_inp = AgentInput(
        request_id="r-s",
        workflow_id="w-s",
        query="AIR 2020 SC 123",
        authorized_context={"claim": "Notice invalid", "passage": "Notice under section 18 was held invalid in AIR 2020 SC 123", "source_id": "src-1"}
    )
    res_s = await satya.execute(s_inp, "t-s", AgentContext(user_id="u-1"))
    results["citation_verification"] = {
        "status": res_s.status.value,
        "duration_ms": res_s.duration_ms,
        "completed_stages": res_s.completed_stages,
        "errors": res_s.errors,
        "warnings": res_s.warnings,
        "structured_keys": list((res_s.structured_data or {}).keys()),
    }

    # 14. Saman (similar case)
    saman_llm = type("L", (), {})()
    saman_llm.generate_with_messages = AsyncMock(return_value=json.dumps({
        "candidate_title": "Ram Kishore v. MCD",
        "evidence_coverage": "partial_overlap",
        "overall_assessment": "High legal similarity on Section 18 notice",
        "limitations": [],
        "factual_similarities": ["Demolition notice without sanction"],
        "legal_issue_similarities": ["Maintainability of suit"],
        "statutory_similarities": ["Delhi Municipal Corporation Act Section 18"],
        "procedural_similarities": [],
        "reasoning_comparisons": [],
        "material_differences": []
    }))
    saman = get_agent("similar_case")
    saman._llm = saman_llm
    sm_inp = AgentInput(
        request_id="r-sm",
        workflow_id="w-sm",
        query="Demolition notice dispute",
        authorized_context={"candidates": [{"case_id": "c1", "title": "Ram Kishore v. MCD", "rank": 1, "score": 0.88, "method": "hybrid"}]}
    )
    res_sm = await saman.execute(sm_inp, "t-sm", AgentContext(user_id="u-1", llm=saman_llm))
    results["similar_case"] = {
        "status": res_sm.status.value,
        "duration_ms": res_sm.duration_ms,
        "completed_stages": res_sm.completed_stages,
        "errors": res_sm.errors,
        "warnings": res_sm.warnings,
        "structured_keys": list((res_sm.structured_data or {}).keys()),
    }

async def main():
    await test_dox()
    await test_document_classification()
    await test_pehchaan()
    await test_case_retrieval_and_ecourts()
    await test_legal_research()
    await test_summarization()
    await test_orchestrator()
    await test_courtroom_agents()
    await test_citation_and_similar_case()
    
    print("\n========== AUDIT RESULTS JSON ==========")
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
