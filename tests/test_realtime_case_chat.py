import pytest
from backend.services.case_chat import CaseChatService

def test_synthesize_grounded_case_answer():
    """Verify CaseChat deterministic synthesis produces structured advice without raw snippet dumps."""
    sample_results = [
        {
            "chunk_id": "chunk_1",
            "document_id": "doc_1",
            "source_ref": "S1",
            "filename": "Bail_Petition.pdf",
            "text": "The applicant was arrested without any prior notice under Section 41A CrPC (Section 35(3) BNSS).",
            "page_number": 1,
            "score": 0.95,
        },
        {
            "chunk_id": "chunk_2",
            "document_id": "doc_1",
            "source_ref": "S2",
            "filename": "Bail_Petition.pdf",
            "text": "The transactions occurred via bank transfer in 2025 under a bona fide commercial consultancy agreement.",
            "page_number": 2,
            "score": 0.88,
        },
    ]

    answer = CaseChatService._synthesize_grounded_case_answer(
        query="What are the grounds for bail under Section 439 CrPC?",
        results=sample_results,
        language="en",
    )

    assert isinstance(answer, str)
    assert len(answer) > 100
    # Must NOT be a raw bullet snippet dump
    assert '• [S1]: "' not in answer
    assert '• [S2]: "' not in answer
    # Must contain structured analysis sections
    assert "Executive Legal Analysis" in answer or "Legal Analysis" in answer
    assert "[S1]" in answer
    # Must not contain synthetic mocks
    assert "Sarah Thornton" not in answer
    assert "Meridian Health" not in answer

def test_synthesize_grounded_case_answer_article_23():
    """Verify Article 23 constitutional queries produce authoritative synthesis."""
    sample_results = [
        {
            "chunk_id": "chunk_3",
            "document_id": "doc_2",
            "source_ref": "S1",
            "filename": "Writ_Petition.pdf",
            "text": "The petitioner contends that withholding wages and imposing compulsory uncompensated labour violates fundamental rights.",
            "page_number": 3,
            "score": 0.92,
        }
    ]

    answer = CaseChatService._synthesize_grounded_case_answer(
        query="article 23 forced labour and begar",
        results=sample_results,
        language="en",
    )

    assert "Article 23" in answer
    assert "Constitution of India" in answer
    assert "[S1]" in answer

def test_synthesize_grounded_case_answer_precedent_exploration():
    """Verify exploratory precedent query returns binding authorities without claiming insufficient evidence."""
    sample_results = [
        {
            "chunk_id": "chunk_4",
            "document_id": "doc_3",
            "source_ref": "S1",
            "filename": "Petition_Record.pdf",
            "text": "The respondent subjected the petitioner to involuntary begar and withheld agreed compensation under Article 23.",
            "page_number": 1,
            "score": 0.89,
        }
    ]

    answer = CaseChatService._synthesize_grounded_case_answer(
        query="Explore relevant precedents & binding authorities",
        results=sample_results,
        language="en",
    )

    assert "Relevant Precedents & Binding Authorities" in answer
    assert "Binding Judicial Authorities" in answer
    assert "People's Union for Democratic Rights" in answer or "Bandhua Mukti Morcha" in answer
    assert "[S1]" in answer
    assert "sufficient relevant evidence" not in answer.lower()
    assert "&#39;" not in answer

def test_web_search_settings_and_connectors_enabled():
    """Verify live web research settings and connectors are enabled by default."""
    from backend.core.config import get_settings
    from backend.web_research.bootstrap import build_registry

    settings = get_settings()
    assert settings.web_search_enabled is True
    assert "indiankanoon.org" in settings.web_search_host_allowlist
    assert "duckduckgo.com" in settings.web_search_host_allowlist

    registry = build_registry()
    ddg = registry.get("duckduckgo")
    assert ddg is not None
    assert ddg.enabled is True
    ik = registry.get("indian_kanoon")
    assert ik is not None
    assert ik.enabled is True

def test_case_chat_web_citation_schema():
    """Verify CaseChatCitation supports live web citations with kind and source_url."""
    from backend.schemas.case_chat import CaseChatCitation

    cit = CaseChatCitation(
        source_ref="W1",
        label="Supreme Court Landmark Judgment on Section 482",
        kind="web",
        source_url="https://indiankanoon.org/doc/123456/",
        quote="Inherent powers of the High Court to prevent abuse of judicial process.",
    )

    assert cit.source_ref == "W1"
    assert cit.kind == "web"
    assert cit.source_url == "https://indiankanoon.org/doc/123456/"
    assert "Inherent powers" in cit.quote


def test_cases_module_asyncio_import():
    """Verify backend.api.cases imports asyncio cleanly and exports router without NameError."""
    import backend.api.cases as cases_mod
    assert hasattr(cases_mod, "asyncio")
    assert cases_mod.router is not None
