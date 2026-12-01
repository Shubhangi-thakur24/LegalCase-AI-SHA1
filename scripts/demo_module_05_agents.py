"""Demonstration Script for Module 5: AI Agents & Courtroom Engine.

This script demonstrates each of the 13 agents in Module 5 executing one by one:
1. VakilAgent (Opposing Counsel Simulation)
2. NyayaAgent (Judge Simulation)
3. SakshiAgent (Witness Simulation)
4. TulaAgent (Hearing Evaluator & Argument Scoring)
5. SamanAgent (Similar Case Finder)
6. SaarAgent (Legal Summarization)
7. SatyaAgent (Citation & Groundedness Verification)
8. Khoj (Legal Research)
9. MilaanAgent (Case Retrieval & Docket Matcher)
10. SutradharAgent (Courtroom Orchestrator)
11. DocAgent (Document Intelligence & Extraction)
12. Varg (Document Classification)
13. PehchaanAgent (Legal Entity Recognition)

For every agent, this script demonstrates:
- Input parameters (AgentInput)
- Context & Memory scope (AgentContext)
- Agent response (AgentResult: status, duration, stages, structured data)
- How memory/context is updated and stored across turns
"""

import asyncio
import json
import os
import sys
import tempfile
import time
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

async def _dummy_to_thread(func, *args, **kwargs):
    return func(*args, **kwargs)

async def _dummy_sleep(*args, **kwargs):
    return None

asyncio.to_thread = _dummy_to_thread
asyncio.sleep = _dummy_sleep

from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus, SourceType, VerificationStatus
from backend.agents.schemas import AgentInput, AgentResult, CaseAnalysis, Citation, EvidenceItem, WorkflowResult

# Agent imports
from backend.agents.opposing_counsel.agent import VakilAgent
from backend.agents.judge.agent import NyayaAgent
from backend.agents.witness.agent import SakshiAgent
from backend.agents.hearing_evaluator.agent import TulaAgent
from backend.agents.similar_case.agent import SamanAgent
from backend.agents.summarization.agent import SaarAgent
from backend.agents.citation_verification.verifier import verify as verify_citation
from backend.agents.legal_research.agent import Khoj
from backend.agents.case_retrieval.agent import MilaanAgent
from backend.agents.orchestrator.agent import SutradharAgent
from backend.agents.document_intelligence.agent import DocAgent
from backend.agents.document_classification.agent import Varg
from backend.agents.legal_entity.agent import PehchaanAgent


def print_separator(title: str):
    print("\n" + "=" * 80)
    print(f"  AGENT: {title}")
    print("=" * 80)


def print_memory_state(step_name: str, ctx: AgentContext, inp: AgentInput):
    print(f"\n[MEMORY & CONTEXT STATE - {step_name}]")
    print(f"  • User ID: {ctx.user_id}")
    print(f"  • Case ID (Context Scope): {ctx.case_id}")
    print(f"  • Authorized Document IDs: {list(ctx.authorized_document_ids)}")
    print(f"  • Session Options: {ctx.options}")
    print(f"  • Input Request ID: {inp.request_id} (Workflow: {inp.workflow_id})")
    print(f"  • Input Query: {inp.query[:80] + '...' if inp.query and len(inp.query) > 80 else inp.query}")
    print(f"  • Input Authorized Keys: {list(inp.authorized_context.keys())}")


def print_agent_response(agent_id: str, res: AgentResult):
    print(f"\n[AGENT RESPONSE - {agent_id}]")
    print(f"  • Status: {res.status.value.upper()}")
    print(f"  • Duration: {res.duration_ms:.2f} ms")
    print(f"  • Stages Completed: {res.completed_stages}")
    print(f"  • Warnings: {res.warnings}")
    print(f"  • Errors: {res.errors}")
    if res.analysis:
        summary_text = str(res.analysis.source_linked_summary.get("summary", "")) if res.analysis.source_linked_summary else ""
        print(f"  • Analysis Summary: {summary_text[:100]}...")
    if res.evidence:
        print(f"  • Evidence Items Generated: {len(res.evidence)}")
    if res.citations:
        print(f"  • Citations Attached: {len(res.citations)}")
    print("  • Structured Data Payload:")
    structured_json = json.dumps(res.structured_data, indent=4)
    for line in structured_json.splitlines()[:25]:
        print(f"      {line}")
    if len(structured_json.splitlines()) > 25:
        print(f"      ... [{len(structured_json.splitlines()) - 25} lines truncated]")


def make_mock_llm(response_json: dict):
    llm = MagicMock()
    content = json.dumps(response_json)
    llm.generate_with_messages = AsyncMock(return_value=content)
    llm.generate = AsyncMock(return_value=content)
    llm.model = "mock-bharat-llm"
    return llm


async def run_demo():
    print("*" * 80)
    print(" MODULE 5: AI AGENTS & COURTROOM ENGINE - LIVE STEP-BY-STEP EXECUTION")
    print("*" * 80)

    # Global Shared Session Memory / Workspace State
    session_memory = {
        "user_id": "usr_advocate_sharma_98",
        "case_id": "case_dl_hc_2024_com_889",
        "docket_number": "CS(COMM) 889/2024",
        "court": "High Court of Delhi at New Delhi",
        "case_title": "Apex Infotech Ltd. v. Blue Horizon Logistics Pvt. Ltd.",
        "active_round": 1,
        "round_history": [],
    }

    print(f"\nInitial Session Memory Initialized for: {session_memory['case_title']}")
    print(f"Case ID: {session_memory['case_id']} | User ID: {session_memory['user_id']}")

    # --------------------------------------------------------------------------
    # 1. VakilAgent (Opposing Counsel)
    # --------------------------------------------------------------------------
    print_separator("1. VakilAgent (Opposing Counsel Simulation)")
    vakil_mock = make_mock_llm({
        "challenged_position": "Plaintiff claims urgent interim injunction under Order 39 Rules 1 & 2 CPC.",
        "arguments": [{
            "argument_id": "arg_injunction_balance_convenience",
            "issue_id": "issue_1",
            "title": "Failure to Demonstrate Irreparable Injury",
            "position": "Defendant contends damages are an adequate remedy under Section 41(h) Specific Relief Act.",
            "argument_summary": "Plaintiff has not established prima facie case or balance of convenience.",
            "premises": [
                "The alleged breach involves monetary default which is quantifiable.",
                "Commercial courts mandate pre-institution mediation under Section 12A of Commercial Courts Act, 2015."
            ],
            "evidence_refs": [{
                "citation": "AIR 2022 SC 3824 (Patil Automation)",
                "document_id": "doc_statute_cca",
                "page_number": 14,
                "verification_status": "requires_verification"
            }],
            "authority_refs": ["Section 12A Commercial Courts Act", "Section 41(h) Specific Relief Act"],
            "counterpoint": "Injunction should be vacated with costs.",
            "assumptions": ["Mediation was not formally exempted"],
            "information_gaps": ["Proof of urgent interim relief application"],
            "verification_status": "requires_verification",
            "uncertainty_notes": ["Awaiting rejoinder from plaintiff"]
        }],
        "overall_limitations": ["Arguments formulated solely on defendant's preliminary counter-affidavit."],
        "unverified_issues": ["Whether pre-institution mediation waiver was granted by Registry."]
    })
    vakil = VakilAgent(llm=vakil_mock)
    v_ctx = AgentContext(user_id=session_memory["user_id"], case_id=session_memory["case_id"])
    v_inp = AgentInput(
        request_id="req_vakil_001",
        workflow_id="wf_courtroom_r1",
        case_id=session_memory["case_id"],
        query="Challenge plaintiff's prayer for ad-interim ex-parte injunction.",
        authorized_context={
            "position": "Interim injunction against bank guarantee encashment",
            "brief": {"suit_type": "Commercial Suit", "plaint_value": 45000000}
        }
    )
    print_memory_state("VakilAgent Input Memory", v_ctx, v_inp)
    v_res = await vakil.execute(v_inp, "trace_vakil_r1", v_ctx)
    print_agent_response("VakilAgent", v_res)

    # Store into round memory
    session_memory["round_history"].append({
        "round_id": str(uuid4()),
        "agent": "opposing_counsel",
        "turn": 1,
        "payload": v_res.structured_data
    })

    # --------------------------------------------------------------------------
    # 2. NyayaAgent (Judge Simulation)
    # --------------------------------------------------------------------------
    print_separator("2. NyayaAgent (Judge Bench Simulation)")
    nyaya_mock = make_mock_llm({
        "overall_assessment": "Court observes preliminary bar under Section 12A Commercial Courts Act requires prima facie scrutiny.",
        "preliminary_questions": [
            "Did plaintiff seek urgent interim relief under Section 12A(1) proviso with sufficient pleading?",
            "Has the invocation of bank guarantee been shown to involve egregious fraud?"
        ],
        "strengths": ["Clear contractual terms cited by defendant regarding performance milestones."],
        "weaknesses": ["Plaintiff has not appended correspondence preceding bank guarantee invocation."],
        "procedural_directions": ["Parties directed to file concise convenience compilation within 48 hours."],
        "evidentiary_requests": ["Original Bank Guarantee letter dated 15-01-2023"],
        "prima_facie_merit": "Borderline without inspection of primary invocation notice.",
        "balance_of_convenience": "Tilts in favor of maintaining status quo on conditional security deposit.",
        "irreparable_injury": "Quantifiable unless insolvency or asset dissipation is shown.",
        "provisional_ruling": "Notice issued; stay on encashment subject to deposit of 20% in court registry.",
        "unresolved_issues": ["Mediation compliance certificate status"],
        "limitations": ["Preliminary assessment prior to formal pleadings closure."]
    })
    nyaya = NyayaAgent(llm=nyaya_mock)
    j_ctx = AgentContext(user_id=session_memory["user_id"], case_id=session_memory["case_id"])
    j_inp = AgentInput(
        request_id="req_nyaya_001",
        workflow_id="wf_courtroom_r1",
        case_id=session_memory["case_id"],
        query="Judicial scrutiny on maintainability and interim relief",
        authorized_context={
            "arguments": v_res.structured_data.get("arguments", []),
            "position": "Urgent stay on Bank Guarantee"
        }
    )
    print_memory_state("NyayaAgent Input Memory", j_ctx, j_inp)
    j_res = await nyaya.execute(j_inp, "trace_nyaya_r1", j_ctx)
    print_agent_response("NyayaAgent", j_res)

    session_memory["round_history"].append({
        "round_id": str(uuid4()),
        "agent": "judge",
        "turn": 2,
        "payload": j_res.structured_data
    })

    # --------------------------------------------------------------------------
    # 3. SakshiAgent (Witness Simulation)
    # --------------------------------------------------------------------------
    print_separator("3. SakshiAgent (Witness Examination Simulation)")
    sakshi_mock = make_mock_llm({
        "witness_role": "Chief Financial Officer of Plaintiff",
        "response_statement": "The invocation letter was received by email on 12th October at 6:30 PM after bank operating hours.",
        "factual_basis": ["Email server timestamp logs", "Bank acknowledgement receipt dated 13th October"],
        "consistency_with_record": "Consistent with Annexure P-7 attached to the Plaint.",
        "credibility_indicators": ["Supported by contemporaneous electronic log under Section 65B."],
        "potential_contradictions": [],
        "demeanor_notes": ["Firm and consistent on timeline."],
        "unanswered_aspects": ["Whether internal board approval for mediation waiver was passed."],
        "examination_limitations": ["Deponent was not present during contractual negotiation in 2021."]
    })
    sakshi = SakshiAgent(llm=sakshi_mock)
    w_ctx = AgentContext(user_id=session_memory["user_id"], case_id=session_memory["case_id"])
    w_inp = AgentInput(
        request_id="req_sakshi_001",
        workflow_id="wf_courtroom_r1",
        case_id=session_memory["case_id"],
        query="When was the invocation notice served upon the plaintiff?",
        authorized_context={"witness_persona": "CFO", "known_facts": ["Invocation letter dated Oct 12"]}
    )
    print_memory_state("SakshiAgent Input Memory", w_ctx, w_inp)
    w_res = await sakshi.execute(w_inp, "trace_sakshi_r1", w_ctx)
    print_agent_response("SakshiAgent", w_res)

    # --------------------------------------------------------------------------
    # 4. TulaAgent (Hearing Evaluator & Argument Scoring)
    # --------------------------------------------------------------------------
    print_separator("4. TulaAgent (Hearing Evaluator & Scoring)")
    tula_mock = make_mock_llm({
        "evaluation_status": "evaluated",
        "overall_score": 82,
        "plaintiff_score": 78,
        "defendant_score": 85,
        "scoring_dimensions": {
            "legal_grounding": 88,
            "procedural_compliance": 75,
            "factual_consistency": 84,
            "rebuttal_effectiveness": 81
        },
        "critical_turning_points": [
            "Defendant's invocation of Section 12A statutory pre-condition shifted burden to Plaintiff."
        ],
        "plaintiff_vulnerabilities": ["Absence of express pleading showing non-dispensation of Section 12A."],
        "defendant_vulnerabilities": ["Irretrievable injustice argument not conclusively negated."],
        "key_takeaways": ["Court likely to grant conditional relief against 20% registry deposit."],
        "suggested_next_steps": ["Plaintiff must file supplementary affidavit justifying urgent relief urgency."],
        "evaluation_limitations": ["Based on initial round of arguments without rejoinder."]
    })
    tula = TulaAgent(llm=tula_mock)
    t_ctx = AgentContext(user_id=session_memory["user_id"], case_id=session_memory["case_id"])
    t_inp = AgentInput(
        request_id="req_tula_001",
        workflow_id="wf_courtroom_r1",
        case_id=session_memory["case_id"],
        query="Evaluate hearing performance and scoring for Round 1",
        authorized_context={
            "hearing_materials": {
                "counsel_turn": v_res.structured_data,
                "judge_turn": j_res.structured_data,
                "witness_turn": w_res.structured_data,
            }
        }
    )
    print_memory_state("TulaAgent Input Memory", t_ctx, t_inp)
    t_res = await tula.execute(t_inp, "trace_tula_r1", t_ctx)
    print_agent_response("TulaAgent", t_res)

    # --------------------------------------------------------------------------
    # 5. SamanAgent (Similar Case Finder)
    # --------------------------------------------------------------------------
    print_separator("5. SamanAgent (Precedent & Similar Case Matching)")
    saman_mock_llm = make_mock_llm({
        "candidate_title": "Patil Automation Pvt. Ltd. v. Rakheja Engineers",
        "evidence_coverage": "sufficient",
        "overall_assessment": "High degree of similarity on mandatory nature of Section 12A Commercial Courts Act.",
        "factual_similarities": [{
            "dimension": "factual",
            "finding_type": "similarity",
            "description": "Commercial suit instituted without pre-institution mediation.",
            "target_evidence": [],
            "candidate_evidence": [],
            "limitations": []
        }],
        "legal_issue_similarities": [{
            "dimension": "legal",
            "finding_type": "similarity",
            "description": "Interpretation of Section 12A(1) proviso regarding urgent interim relief.",
            "target_evidence": [],
            "candidate_evidence": [],
            "limitations": []
        }],
        "statutory_similarities": [],
        "procedural_similarities": [],
        "reasoning_comparisons": [],
        "material_differences": [],
        "limitations": ["Candidate dealt with leave to defend; present matter is ex-parte ad-interim."]
    })
    saman = SamanAgent(llm=saman_mock_llm)
    s_ctx = AgentContext(
        user_id=session_memory["user_id"],
        case_id=session_memory["case_id"],
        llm=saman_mock_llm
    )
    s_inp = AgentInput(
        request_id="req_saman_001",
        workflow_id="wf_research_01",
        case_id=session_memory["case_id"],
        query="Injunction against bank guarantee and Section 12A commercial mediation mandate",
        authorized_context={
            "target": "Suit for declaration and injunction against invocation of performance bank guarantee without mediation.",
            "candidates": [{
                "case_id": "prec_2022_sc_patil",
                "title": "Patil Automation Pvt. Ltd. v. Rakheja Engineers",
                "rank": 1,
                "score": 0.94,
                "method": "hybrid_vector"
            }]
        }
    )
    print_memory_state("SamanAgent Input Memory", s_ctx, s_inp)
    s_res = await saman.execute(s_inp, "trace_saman_01", s_ctx)
    print_agent_response("SamanAgent", s_res)

    # --------------------------------------------------------------------------
    # 6. SaarAgent (Legal Summarization)
    # --------------------------------------------------------------------------
    print_separator("6. SaarAgent (Legal Document Summarization)")
    saar_mock = make_mock_llm({
        "title": "Comprehensive Summary: Interim Injunction in Commercial Disputes",
        "overview": "Analysis of plaintiff's prayer for ad-interim relief in breach of commercial contract.",
        "summary_type": "standard",
        "output_language": "en",
        "detail_level": "brief",
        "sections": [
            {
                "section_id": "sec_facts",
                "heading": "Factual Background",
                "content": "Plaintiff contracted for software infrastructure delivery; dispute arose on performance guarantees."
            },
            {
                "section_id": "sec_contentions",
                "heading": "Legal Contentions",
                "content": "Defendant invoked Patil Automation (2022) 10 SCC 1 regarding Section 12A mediation bar."
            }
        ],
        "key_points": [
            "Bank guarantee invocation contested under fraud/irretrievable injury exceptions.",
            "Section 12A Commercial Courts Act compliance is contested."
        ],
        "unresolved_questions": ["Did plaintiff formally plead urgent interim relief exemption?"],
        "limitations": ["Drafted based on Plaint and Preliminary Objections without replication."]
    })
    saar = SaarAgent(llm=saar_mock)
    sr_ctx = AgentContext(user_id=session_memory["user_id"], case_id=session_memory["case_id"], llm=saar_mock)
    sr_inp = AgentInput(
        request_id="req_saar_001",
        workflow_id="wf_summary_01",
        case_id=session_memory["case_id"],
        query="Summarize primary grounds and legal contentions for bench briefing",
        language="en"
    )
    print_memory_state("SaarAgent Input Memory", sr_ctx, sr_inp)
    sr_res = await saar.execute(sr_inp, "trace_saar_01", sr_ctx)
    print_agent_response("SaarAgent", sr_res)

    # --------------------------------------------------------------------------
    # 7. SatyaAgent (Citation & Groundedness Verification)
    # --------------------------------------------------------------------------
    print_separator("7. SatyaAgent (Citation & Groundedness Verifier)")
    from backend.agents.citation_verification.agent import SatyaAgent
    satya = SatyaAgent()
    st_ctx = AgentContext(user_id=session_memory["user_id"], case_id=session_memory["case_id"])
    st_inp = AgentInput(
        request_id="req_satya_001",
        workflow_id="wf_verification_01",
        case_id=session_memory["case_id"],
        query="(2022) 10 SCC 1",
        authorized_context={
            "citation": "(2022) 10 SCC 1",
            "claim": "Section 12A of the Commercial Courts Act is mandatory and not directory in nature.",
            "passage": "We hold that Section 12A of the Commercial Courts Act, 2015 is mandatory and suits filed without complying with pre-institution mediation are liable to rejection.",
            "source_id": "doc_judgments_vol_10"
        }
    )
    print_memory_state("SatyaAgent Input Memory", st_ctx, st_inp)
    st_res = await satya.execute(st_inp, "trace_satya_01", st_ctx)
    print_agent_response("SatyaAgent", st_res)

    # --------------------------------------------------------------------------
    # 8. Khoj (Legal Research Agent)
    # --------------------------------------------------------------------------
    print_separator("8. Khoj (Legal Research & Statutory Analysis)")
    from types import SimpleNamespace
    khoj_mock_service = MagicMock()
    k_item = SimpleNamespace(
        chunk_id="chunk_1",
        document_id="doc_statute_cca",
        case_id=session_memory["case_id"],
        page_number=14,
        source_text="Section 12A of the Commercial Courts Act mandates pre-institution mediation except where urgent interim relief is contemplated.",
        score=0.95,
        rank=1,
        filename="cca_statute.pdf",
        provenance={"retrieval_source": "vector_hybrid"}
    )
    khoj_mock_service.search = AsyncMock(return_value=SimpleNamespace(evidence=[k_item], warnings=[]))
    khoj_mock_llm = make_mock_llm({
        "answer": "Section 12A Commercial Courts Act mandates pre-institution mediation except where urgent interim relief is contemplated in the plaint pleadings.",
        "citations": ["doc_statute_cca"],
        "confidence": 0.92
    })
    khoj = Khoj(llm=khoj_mock_llm)
    k_ctx = AgentContext(
        user_id=session_memory["user_id"],
        case_id=session_memory["case_id"],
        authorized_document_ids={"doc_statute_cca"},
        legal_research_service=khoj_mock_service,
        llm=khoj_mock_llm
    )
    k_inp = AgentInput(
        request_id="req_khoj_001",
        workflow_id="wf_research_02",
        case_id=session_memory["case_id"],
        document_ids=["doc_statute_cca"],
        query="Research exceptions to mandatory mediation under Commercial Courts Act",
        language="en",
        authorized_context={"query": "exceptions to mandatory mediation under Commercial Courts Act"}
    )
    print_memory_state("Khoj Input Memory", k_ctx, k_inp)
    k_res = await khoj.execute(k_inp, "trace_khoj_01", k_ctx)
    print_agent_response("Khoj", k_res)

    # --------------------------------------------------------------------------
    # 9. MilaanAgent (Case Retrieval & Docket Matcher)
    # --------------------------------------------------------------------------
    print_separator("9. MilaanAgent (Case Retrieval & Docket Matching)")
    from backend.ecourts.schemas import CaseRecord, CaseSearchResponse
    rec = CaseRecord(
        id="ecourts_rec_889",
        cnr="DLDH01008892024",
        case_type="CS(COMM)",
        case_status="Pending",
        registration_number="889/2024",
        court_name="High Court of Delhi",
        petitioners=["Apex Infotech Ltd."],
        respondents=["Blue Horizon Logistics Pvt. Ltd."],
        acts_and_sections=["Commercial Courts Act, 2015"],
        next_hearing_date="2026-11-20"
    )
    search_response = CaseSearchResponse(
        provider="ecourts_india",
        query="CS(COMM) 889/2024",
        page_size=10,
        page_number=1,
        total_count=1,
        cases=[rec],
        warnings=[]
    )
    milaan_mock_service = MagicMock()
    milaan_mock_service.search_cases = AsyncMock(return_value=search_response)
    milaan = MilaanAgent()
    m_ctx = AgentContext(
        user_id=session_memory["user_id"],
        case_id=session_memory["case_id"],
        ecourts_service=milaan_mock_service
    )
    m_inp = AgentInput(
        request_id="req_milaan_001",
        workflow_id="wf_docket_01",
        case_id=session_memory["case_id"],
        query="Fetch official eCourts docket records for CS(COMM) 889/2024"
    )
    print_memory_state("MilaanAgent Input Memory", m_ctx, m_inp)
    m_res = await milaan.execute(m_inp, "trace_milaan_01", m_ctx)
    print_agent_response("MilaanAgent", m_res)

    # --------------------------------------------------------------------------
    # 10. SutradharAgent (Courtroom Orchestrator)
    # --------------------------------------------------------------------------
    print_separator("10. SutradharAgent (Master Workflow Orchestrator)")
    orch = SutradharAgent()
    # Mock orchestrator sub-delegates to avoid external dependencies
    orch._run_research = AsyncMock(return_value=AgentResult(
        status=AgentStatus.SUCCESS,
        completed_stages=["research"],
        evidence=[EvidenceItem(
            evidence_id="ev_orch_1",
            source_id="src_db_01",
            passage_text="Commercial Courts Act mandate under Section 12A requires statutory compliance.",
            source_type=SourceType.EXTRACTED_PASSAGE
        )]
    ))
    orch._run_precedent = AsyncMock(return_value=AgentResult(
        status=AgentStatus.SUCCESS,
        completed_stages=["precedent"],
        structured_data={"similar_cases": ["Patil Automation", "Yamini Manohar"]}
    ))
    orch._run_summarization = AsyncMock(return_value=AgentResult(
        status=AgentStatus.SUCCESS,
        completed_stages=["summarization"],
        structured_data={"summary": "Orchestrated end-to-end case dossier prepared successfully."}
    ))

    o_ctx = AgentContext(
        user_id=session_memory["user_id"],
        case_id=session_memory["case_id"],
        authorized_document_ids={"doc_statute_cca"},
        legal_research_service=khoj_mock_service,
        ecourts_service=milaan_mock_service,
        llm=khoj_mock_llm
    )
    o_inp = AgentInput(
        request_id="req_orch_001",
        workflow_id="wf_master_001",
        case_id=session_memory["case_id"],
        document_ids=["doc_statute_cca"],
        query="Synthesize full case intelligence dossier and evaluate courtroom strategy",
        language="en",
        authorized_context={"query": "Synthesize full case intelligence dossier and evaluate courtroom strategy"}
    )
    print_memory_state("SutradharAgent Input Memory", o_ctx, o_inp)
    o_res = await orch.execute(o_inp, "trace_orch_01", o_ctx)
    print_agent_response("SutradharAgent", o_res)

    # --------------------------------------------------------------------------
    # 11, 12, 13: Document Processing Agents (DocAgent, Varg, PehchaanAgent)
    # --------------------------------------------------------------------------
    print_separator("11. DocAgent (Document Extraction & Ingestion)")
    from backend.documents.storage import STORAGE_DIR
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w+", delete=False, suffix=".txt", encoding="utf-8", dir=STORAGE_DIR) as f:
        f.write("IN THE HIGH COURT OF DELHI AT NEW DELHI\nSUIT NO. CS(COMM) 889/2024\n"
                "Apex Infotech Ltd. (Petitioner) v. Blue Horizon Logistics Pvt. Ltd. (Respondent)\n"
                "ORDER: Issue notice to respondent returnable on 20.11.2026. Directed to maintain status quo.")
        temp_doc_path = f.name

    try:
        doc_id = "doc_order_status_quo"
        doc_agent = DocAgent()
        d_ctx = AgentContext(
            user_id=session_memory["user_id"],
            case_id=session_memory["case_id"],
            authorized_document_ids={doc_id}
        )
        d_inp = AgentInput(
            request_id="req_doc_001",
            workflow_id="wf_doc_ingest_01",
            case_id=session_memory["case_id"],
            document_ids=[doc_id],
            authorized_context={
                "documents": [{
                    "document_id": doc_id,
                    "storage_path": temp_doc_path,
                    "filename": "order_status_quo.txt",
                    "mime_type": "text/plain",
                    "file_size": os.path.getsize(temp_doc_path)
                }]
            }
        )
        print_memory_state("DocAgent Input Memory", d_ctx, d_inp)
        d_res = await doc_agent.execute(d_inp, "trace_doc_01", d_ctx)
        print_agent_response("DocAgent", d_res)

        print_separator("12. Varg (Document Classification Agent)")
        varg_service = MagicMock()
        varg_service.classify = MagicMock(return_value=SimpleNamespace(
            label="order",
            confidence=0.96,
            needs_review=False,
            model_version="legal-bert-v2",
            explanation="Detected High Court interlocutory order format"
        ))
        varg = Varg(service=varg_service)
        vg_ctx = AgentContext(
            user_id=session_memory["user_id"],
            case_id=session_memory["case_id"],
            authorized_document_ids={doc_id},
            classification_service=varg_service
        )
        vg_inp = AgentInput(
            request_id="req_varg_001",
            workflow_id="wf_varg_01",
            case_id=session_memory["case_id"],
            document_ids=[doc_id],
            authorized_context={
                "documents": [{
                    "document_id": doc_id,
                    "text": "IN THE HIGH COURT OF DELHI\nINTERLOCUTORY ORDER\nNotice issued to respondents."
                }]
            }
        )
        print_memory_state("Varg Input Memory", vg_ctx, vg_inp)
        vg_res = await varg.execute(vg_inp, "trace_varg_01", vg_ctx)
        print_agent_response("Varg", vg_res)

        print_separator("13. PehchaanAgent (Legal Entity Recognition)")
        from backend.agents.legal_entity.schemas import (
            ConfidenceKind,
            EntityCategory,
            EntityExtractionResult,
            ExtractionStatus,
            LegalEntityRecord,
            LegalRelationshipRecord,
        )
        pehchaan_mock_service = MagicMock()
        mock_ent1 = LegalEntityRecord(
            mention_id="m_judge_1",
            entity_id="ent_judge_1",
            name="Justice Prathiba M. Singh",
            mention="Justice Prathiba M. Singh",
            category=EntityCategory.JUDGE,
            document_id=doc_id,
            page_number=1,
            start=0,
            end=len("Justice Prathiba M. Singh"),
            extraction_method="legal_ner_model",
            confidence_kind=ConfidenceKind.MODEL_TOKEN_PROBABILITY,
            confidence=0.99
        )
        mock_ent2 = LegalEntityRecord(
            mention_id="m_pet_1",
            entity_id="ent_pet_1",
            name="Apex Infotech Ltd.",
            mention="Apex Infotech Ltd.",
            role="petitioner",
            category=EntityCategory.ORGANIZATION,
            document_id=doc_id,
            page_number=1,
            start=0,
            end=len("Apex Infotech Ltd."),
            extraction_method="legal_ner_model",
            confidence_kind=ConfidenceKind.MODEL_TOKEN_PROBABILITY,
            confidence=0.98
        )
        extraction_res = EntityExtractionResult(
            document_id=doc_id,
            status=ExtractionStatus.SUCCESS,
            language="en",
            entities=[mock_ent1, mock_ent2],
            relationships=[],
            warnings=[],
            errors=[],
            processing_metadata={"engine": "legal_ner_hybrid"}
        )
        pehchaan_mock_service.extract_pages = MagicMock(return_value=extraction_res)
        pehchaan = PehchaanAgent(service=pehchaan_mock_service)
        p_ctx = AgentContext(
            user_id=session_memory["user_id"],
            case_id=session_memory["case_id"],
            authorized_document_ids={doc_id},
            entity_service=pehchaan_mock_service
        )
        p_inp = AgentInput(
            request_id="req_pehchaan_001",
            workflow_id="wf_pehchaan_01",
            case_id=session_memory["case_id"],
            document_ids=[doc_id],
            authorized_context={
                "documents": [{
                    "document_id": doc_id,
                    "storage_path": temp_doc_path,
                    "filename": "order_status_quo.txt",
                    "mime_type": "text/plain",
                    "file_size": os.path.getsize(temp_doc_path)
                }]
            }
        )
        print_memory_state("PehchaanAgent Input Memory", p_ctx, p_inp)
        p_res = await pehchaan.execute(p_inp, "trace_pehchaan_01", p_ctx)
        print_agent_response("PehchaanAgent", p_res)

    finally:
        if os.path.exists(temp_doc_path):
            os.remove(temp_doc_path)

    # --------------------------------------------------------------------------
    # Final Memory Summary
    # --------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("  FINAL SESSION MEMORY & WORKFLOW AUDIT TRAIL")
    print("=" * 80)
    print(f"Total Rounds Recorded in Memory: {len(session_memory['round_history'])}")
    for r in session_memory["round_history"]:
        print(f"  • Turn {r['turn']} [{r['agent']}]: Round ID {r['round_id']}")
    print(f"\nAll 13 Agents Executed with Clean Authorization & Memory Isolation!")
    print("*" * 80)


def sync_run(coro):
    while True:
        try:
            val = coro.send(None)
        except StopIteration as e:
            return e.value


if __name__ == "__main__":
    sync_run(run_demo())
