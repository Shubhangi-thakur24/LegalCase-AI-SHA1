import pytest
from backend.rag.prompts.query_intent import LegalQueryIntent, QueryAnalysis
from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder


def test_build_prompts_statutory():
    analysis = QueryAnalysis(
        intent=LegalQueryIntent.STATUTORY,
        language="en",
        temperature=0.0,
        max_tokens=1500,
        suggested_structure=["statutory_crosswalk", "statutory_ingredients"],
    )
    system_prompt, user_prompt = AdaptivePromptBuilder.build_prompts(
        analysis=analysis,
        query="What are the ingredients of Section 103 BNS?",
        evidence_context="[S1] FIR No. 12/2024 states section 103 BNS.",
        case_id="case-xyz-123",
    )
    assert "LegalCase AI" in system_prompt
    assert "STATUTORY ANALYSIS DIRECTIVE" in system_prompt
    assert "Statutory Crosswalk" in system_prompt
    assert "Suggested Next Inquiries" in system_prompt
    assert "case-xyz-123" in user_prompt
    assert "[S1] FIR No. 12/2024" in user_prompt


def test_build_prompts_evidentiary():
    analysis = QueryAnalysis(
        intent=LegalQueryIntent.EVIDENTIARY,
        language="en",
        temperature=0.0,
        max_tokens=1500,
        suggested_structure=["chronological_timeline", "witness_depositions"],
    )
    system_prompt, user_prompt = AdaptivePromptBuilder.build_prompts(
        analysis=analysis,
        query="What did the witness say?",
        evidence_context="[S1] Witness statement recorded on 12 Jan.",
        case_id="case-100",
    )
    assert "EVIDENTIARY ANALYSIS DIRECTIVE" in system_prompt
    assert "witness" in system_prompt.lower()
    assert "case-100" in user_prompt


def test_build_prompts_hindi_glossary():
    analysis = QueryAnalysis(
        intent=LegalQueryIntent.STRATEGY,
        language="hi",
        temperature=0.2,
        max_tokens=1800,
        suggested_structure=["procedural_posture", "legal_contentions"],
    )
    system_prompt, user_prompt = AdaptivePromptBuilder.build_prompts(
        analysis=analysis,
        query="जमानत के आधार क्या हैं?",
        evidence_context="[S1] चार्जशीट दाखिल हो चुकी है।",
        case_id="case-hindi-1",
    )
    assert "HINDI/HINGLISH LEGAL VOCABULARY GUIDANCE" in system_prompt
    assert "Zamanat" in system_prompt or "जमानत" in system_prompt
    assert "STRATEGY & DEFENSE DIRECTIVE" in system_prompt


def test_ai_clerk_system_prompt_rules():
    from backend.rag.prompts.case_chat import AI_CLERK_SYSTEM_PROMPT

    assert "AI Legal Clerk" in AI_CLERK_SYSTEM_PROMPT
    # (1) Tool-first retrieval & truncation / adjacent section disclosure
    assert "TOOL-FIRST RETRIEVAL" in AI_CLERK_SYSTEM_PROMPT
    assert "Section text truncated" in AI_CLERK_SYSTEM_PROMPT
    assert "Adjacent sections" in AI_CLERK_SYSTEM_PROMPT
    # (2) Inline citation links formatted as [Short Label](cite:DOC_ID)
    assert "[Short Label](cite:DOC_ID)" in AI_CLERK_SYSTEM_PROMPT
    # (3) Mandatory BNSS/BNS/BSA to CrPC/IPC/IEA crosswalk bullets with equivalence level
    assert "BNSS/BNS/BSA" in AI_CLERK_SYSTEM_PROMPT
    assert "Equivalence level" in AI_CLERK_SYSTEM_PROMPT
    assert "Crosswalk:" in AI_CLERK_SYSTEM_PROMPT
    # (4) Refusing to cite judgments from memory when no judgment tool is invoked
    assert "JUDGMENT CITATION REFUSAL" in AI_CLERK_SYSTEM_PROMPT
    assert "memory" in AI_CLERK_SYSTEM_PROMPT
    assert "judgment retrieval tool" in AI_CLERK_SYSTEM_PROMPT

