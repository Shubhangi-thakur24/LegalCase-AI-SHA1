import pytest
from uuid import uuid4
from backend.agents.schemas import AgentInput
from backend.agents.enums import AgentStatus


@pytest.mark.asyncio
async def test_case_analysis_orchestrator_contract():
    """Verify CaseAnalysisOrchestrator generates real-time analysis from authentic pleadings."""
    from backend.agents.orchestrator import CaseAnalysisOrchestrator
    from backend.agents.context import AgentContext

    orchestrator = CaseAnalysisOrchestrator()
    agent_input = AgentInput(
        request_id=uuid4().hex,
        workflow_id=uuid4().hex,
        case_id="case-test-1",
        document_ids=["doc-1"],
        query="Analyze the legal issues and bail prospects",
        language="en",
        authorized_context={
            "case_title": "State of U.P. v. Rohit Sharma",
            "case_number": "BAIL-4021-2026",
            "court": "Allahabad High Court",
        },
    )

    context = AgentContext(
        user_id="user-1",
        case_id="case-test-1",
        authorized_document_ids={"doc-1"},
    )

    # In-memory document mock for unit verification without DB dependency
    mock_doc_text = """
    BEFORE THE HIGH COURT OF JUDICATURE AT ALLAHABAD
    CRIMINAL MISC. BAIL APPLICATION NO. 4021 OF 2026
    
    IN THE MATTER OF:
    Rohit Sharma ... Applicant / Accused
    VERSUS
    State of Uttar Pradesh ... Respondent
    
    FIR No. 204/2026, Police Station: Sector 20 Noida,
    Under Sections 420, 406 IPC (Sections 318, 316 BNS 2023).
    
    1. The applicant is an innocent software engineer falsely implicated in a commercial breach of contract.
    2. The complainant entered into a software consultancy agreement dated 14.01.2025.
    3. No custodial interrogation is required as all transaction records are on bank transfer.
    4. Mandatory notice under Section 41A CrPC (Section 35(3) BNSS) was never served prior to apprehension.
    """

    result = await orchestrator.analyze_pleadings(
        agent_input=agent_input,
        context=context,
        documents_text={"doc-1": mock_doc_text},
        filenames={"doc-1": "Bail_Application.pdf"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.analysis is not None
    # Verify no synthetic placeholders
    text_content = str(result.analysis)
    assert "Sarah Thornton" not in text_content
    assert "Meridian Health" not in text_content
    # Verify real extracted entities
    assert len(result.analysis.issues.items) > 0
    issue_texts = [i.claim_text for i in result.analysis.issues.items]
    assert any("420" in t or "318" in t or "section" in t.lower() for t in issue_texts)
    assert len(result.analysis.key_facts.items) > 0
