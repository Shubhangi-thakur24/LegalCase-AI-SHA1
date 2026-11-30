import pytest
from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder
from backend.rag.prompts.case_chat import CASE_CHAT_SYSTEM_PROMPT
from backend.rag.prompts.query_intent import LegalQueryIntent, QueryAnalysis, QueryIntentClassifier
from backend.services.case_chat import CaseChatService


def test_system_prompt_mandates_quality_standards():
    """Verify CASE_CHAT_SYSTEM_PROMPT contains all explicit quality instructions."""
    # Structure & readability
    assert "Headings & Architecture" in CASE_CHAT_SYSTEM_PROMPT
    assert "Numbered Explanations" in CASE_CHAT_SYSTEM_PROMPT
    assert "Relevant Legal Provisions" in CASE_CHAT_SYSTEM_PROMPT
    assert "Supporting Evidence" in CASE_CHAT_SYSTEM_PROMPT
    assert "Concise Conclusions" in CASE_CHAT_SYSTEM_PROMPT

    # Prohibited patterns
    assert "NO Repetitive Introductions" in CASE_CHAT_SYSTEM_PROMPT
    assert "NO Unnecessary Disclaimers" in CASE_CHAT_SYSTEM_PROMPT
    assert "NO Generic Statements" in CASE_CHAT_SYSTEM_PROMPT
    assert "NO Excessively Long Paragraphs" in CASE_CHAT_SYSTEM_PROMPT

    # Adapt depth
    assert "RESPONSE DEPTH ADAPTATION" in CASE_CHAT_SYSTEM_PROMPT

    # Terminology explanation
    assert "EXPLANATION OF COMPLEX LEGAL TERMINOLOGY" in CASE_CHAT_SYSTEM_PROMPT
    assert "Quashment" in CASE_CHAT_SYSTEM_PROMPT
    assert "Doctrine of Parity" in CASE_CHAT_SYSTEM_PROMPT
    assert "Mens Rea" in CASE_CHAT_SYSTEM_PROMPT
    assert "Section 41A" in CASE_CHAT_SYSTEM_PROMPT


def test_adaptive_prompt_builder_depth_and_structure():
    """Verify AdaptivePromptBuilder adapts prompt directives and presentation rules."""
    focused_analysis = QueryIntentClassifier.classify("When was the FIR registered?")
    assert focused_analysis.is_focused is True

    sys_focused, user_focused = AdaptivePromptBuilder.build_prompts(
        analysis=focused_analysis,
        query="When was the FIR registered?",
        evidence_context="[S1] FIR registered on 15 March 2024.",
        case_id="case-focused-1",
    )
    assert "FOCUSED & CONCISE" in sys_focused
    assert "numbered explanations" in user_focused.lower()
    assert "concise conclusion" in user_focused.lower()
    assert "avoid repetitive introductions" in user_focused.lower()

    comprehensive_analysis = QueryIntentClassifier.classify("Draft grounds for quashing petition under Section 482 CrPC and analyze all facts")
    assert comprehensive_analysis.is_focused is False

    sys_comp, user_comp = AdaptivePromptBuilder.build_prompts(
        analysis=comprehensive_analysis,
        query="Draft grounds for quashing petition under Section 482 CrPC and analyze all facts",
        evidence_context="[S1] FIR No. 200/2024. [S2] Commercial agreement dated 2023.",
        case_id="case-comp-1",
    )
    assert "COMPREHENSIVE & STRUCTURED" in sys_comp


def test_synthesized_answer_avoids_disclaimers_and_repetitive_intros():
    """Verify synthesized case answers eliminate canned lead-ins and boilerplate disclaimers."""
    sample_results = [
        {
            "chunk_id": "c1",
            "document_id": "d1",
            "source_ref": "S1",
            "filename": "Bail_Application.pdf",
            "text": "The accused petitioner was detained without issuance of notice under Section 41A CrPC.",
            "page_number": 1,
        }
    ]

    answer_en = CaseChatService._synthesize_grounded_case_answer(
        query="What are the grounds for bail under Section 439?",
        results=sample_results,
        language="en",
    )

    # Must NOT have repetitive introductions
    assert "Based on authorized case filings and evidentiary records" not in answer_en
    assert "Hello!" not in answer_en
    assert "Certainly!" not in answer_en

    # Must NOT have unnecessary disclaimers
    assert "All citations and findings are strictly grounded in verified court records" not in answer_en

    # Must have clear headings, numbered points, and concise conclusion
    assert "### " in answer_en
    assert "1. " in answer_en
    assert "Concise Conclusion" in answer_en
    assert "[S1]" in answer_en

    # Must explain complex terms in simple language
    assert "Section 41A CrPC" in answer_en
    assert "notice of appearance before arrest" in answer_en.lower() or "arrest" in answer_en.lower()


def test_synthesized_answer_hindi_and_hinglish_quality():
    """Verify Hindi and Hinglish responses eliminate boilerplates and feature concise conclusions."""
    sample_results = [
        {
            "chunk_id": "c2",
            "document_id": "d2",
            "source_ref": "S1",
            "filename": "Petition.pdf",
            "text": "धारा 41A CrPC का अनुपालन नहीं किया गया।",
            "page_number": 1,
        }
    ]

    answer_hi = CaseChatService._synthesize_grounded_case_answer(
        query="जमानत के क्या आधार हैं?",
        results=sample_results,
        language="hi",
    )
    assert "केस के अधिकृत अभिलेखों" not in answer_hi
    assert "यह विश्लेषण केवल आधिकारिक अभिलेखों एवं मान्य विधि पर आधारित है" not in answer_hi
    assert "संक्षिप्त विधिक निष्कर्ष" in answer_hi
    assert "1. Record [S1]" in answer_hi

    answer_hinglish = CaseChatService._synthesize_grounded_case_answer(
        query="Bail ke grounds kya hain?",
        results=sample_results,
        language="hinglish",
    )
    assert "Case ke authorized records" not in answer_hinglish
    assert "Yeh analysis purely documented court filings" not in answer_hinglish
    assert "Concise Conclusion" in answer_hinglish
    assert "1. Record [S1]" in answer_hinglish


def test_synthesized_answer_depth_adaptation():
    """Verify focused queries receive crisp, direct synthesized responses."""
    sample_results = [
        {
            "chunk_id": "c3",
            "document_id": "d3",
            "source_ref": "S1",
            "filename": "Charge_Sheet.pdf",
            "text": "Date of FIR registration is 12 August 2024 at Connaught Place PS.",
            "page_number": 2,
        }
    ]

    # Focused query (< 10 words, specific factual ask)
    focused_answer = CaseChatService._synthesize_grounded_case_answer(
        query="What is the date of FIR registration?",
        results=sample_results,
        language="en",
    )
    assert "Substantive Evidence Findings" in focused_answer
    assert "Concise Conclusion" in focused_answer
    assert "Landmark Judicial Precedents" not in focused_answer  # Should not inflate unnecessary precedent sections for a simple factual date query
