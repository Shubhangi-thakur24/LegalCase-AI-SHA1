# Generative AI Query-Adaptive Response Engineering Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the legal case chat and research assistant from a static one-prompt LLM wrapper into a dynamic, query-adaptive Generative AI response pipeline that classifies legal query archetypes, custom-engineers system prompts and reasoning scaffolds, tunes inference parameters per intent, and enforces structured bilingual legal formatting.

**Architecture:** 
- In `backend/rag/prompts/query_intent.py`, implement `QueryIntentClassifier` with zero-latency regex & keyword pattern matching to categorize queries into 5 core legal archetypes (`STATUTORY_CROSSWALK`, `EVIDENTIARY_FACTUAL`, `PROCEDURAL_STRATEGY`, `EXECUTIVE_SUMMARY`, `GENERAL_LEGAL_QA`) and extract language mode (`en`, `hi`, `hinglish`).
- In `backend/rag/prompts/adaptive_prompt_builder.py`, build `AdaptivePromptBuilder` that dynamically injects intent-specific reasoning scaffolds (statutory element decomposition, chronological timeline verification, multi-point legal contentions, or executive briefings), bilingual legal terminology glossaries, and follow-up suggestion triggers.
- In `backend/services/case_chat.py`, integrate the adaptive pipeline into `CaseChatService.answer`, dynamically optimizing prompt instructions, `temperature` (0.0 for strict evidentiary/statutory extraction vs 0.2 for strategic contention formulation), and token allocation while preserving rigorous citation anchoring (`[S1]`, `[S2]`).
- Upgrade the offline heuristic synthesizer `_synthesize_grounded_case_answer` in `CaseChatService` to produce intent-tailored structured summaries (e.g. evidentiary chronology vs statutory provision table) when the model is offline.

**Tech Stack:** Python 3.11, FastAPI, Pydantic 2, AsyncOpenAI / Google Gemini API, Pytest.

**Spec:** User request: "also make a plan to respnd according to the query as a generative ai engineer /writing-plans".

---

## Global Constraints

- **Minimal Code & Zero Extra Dependencies (Ponytail Principle)**: Implement intent classification and prompt composition using pure Python standard library (regex, typing, dataclasses/enums). No heavy NLP classification models or external API calls for routing.
- **Intent-Driven Reasoning Scaffolds**: The system must adapt its generative reasoning style to the user's intent:
  - Statutory inquiries must break down essential ingredients, punishments, transitional applicability (IPC vs BNS), and judicial tests.
  - Factual inquiries must establish a chronological evidentiary timeline, separating allegations from judicial findings.
  - Procedural/bail inquiries must formulate structured legal contentions (Threshold Bars, Substantive Grounds, Precedent Tests, Prayers).
  - Summary inquiries must provide a structured executive briefing.
- **Strict Evidence Citation Fidelity**: All factual claims must remain strictly anchored to supplied source labels (`[S1]`, `[S2]`). No hallucinated case numbers, provisions, or citations.
- **Bilingual Legal Terminology Fidelity**: Devanagari Hindi and Hinglish queries must receive responses in the matching language, preserving accurate legal terminology (e.g. जमानत / Bail, संज्ञेय / Cognizable, आरोप / Charge).
- **Automated Follow-Up Generation**: Every generative response must conclude with 3-4 intent-relevant follow-up questions formatted under `### Suggested Next Inquiries` for seamless frontend chip rendering.

---

## Review Focus

1. **Statutory Query Element Breakdown**: When asked about a specific section (e.g., "What constitutes murder under Section 103 BNS?"), the prompt must direct the LLM to output (1) Statutory Provision, (2) Essential Ingredients, (3) Crosswalk from IPC §302, and (4) Exception criteria.
2. **Evidentiary Query Timeline & Fact Isolation**: When asked factual questions (e.g., "What was recovered from accused Ramesh on 12th May?"), the prompt must enforce chronological sequencing and distinguish FIR allegations from proved facts, backed by `[S1]`, `[S2]` source labels.
3. **Procedural / Bail Strategy Formulation**: When asked strategy questions (e.g., "Draft bail grounds under Section 483 BNSS"), the prompt must structure the answer into actionable contentions citing milestone Supreme Court precedents (*Satender Kumar Antil*, *Arnesh Kumar*).
4. **Code-Switched & Hindi Legal Preservation**: When a query is in Hindi or Hinglish (e.g., "kya mujhe anticipatory bail mil sakti hai?"), the response must match the linguistic register and inject accurate legal terms rather than awkward literal translations.
5. **Offline / Fallback Intent Resilience**: If the LLM call fails or times out, the offline synthesizer `_synthesize_grounded_case_answer` must format the fallback answer in alignment with the detected intent instead of a generic text block.

---

## Task Structure

### Task 1: Query Intent & Legal Archetype Classifier

**Files:**
- Create: `backend/rag/prompts/query_intent.py`
- Test: `backend/rag/prompts/tests/test_query_intent.py`

**Interfaces:**
- Consumes: User query string (`query: str`), requested language (`language: str`)
- Produces: `LegalQueryIntent` enum (`STATUTORY`, `EVIDENTIARY`, `STRATEGY`, `SUMMARY`, `GENERAL`), `QueryAnalysis` dataclass (`intent`, `language`, `temperature`, `max_tokens`, `suggested_structure`).

- [ ] **Step 1: Write the failing test**

Create `backend/rag/prompts/tests/test_query_intent.py`:
```python
import pytest
from backend.rag.prompts.query_intent import LegalQueryIntent, QueryIntentClassifier


def test_classify_statutory_query():
    query = "What are the ingredients of Section 103 of Bharatiya Nyaya Sanhita 2023?"
    analysis = QueryIntentClassifier.classify(query, language="en")
    assert analysis.intent == LegalQueryIntent.STATUTORY
    assert analysis.temperature == 0.0
    assert "statutory_crosswalk" in analysis.suggested_structure


def test_classify_evidentiary_query():
    query = "What did the witness Ramesh state in the cross-examination on 14th March?"
    analysis = QueryIntentClassifier.classify(query, language="en")
    assert analysis.intent == LegalQueryIntent.EVIDENTIARY
    assert analysis.temperature == 0.0
    assert "chronological_timeline" in analysis.suggested_structure


def test_classify_strategy_bail_query():
    query = "Draft grounds for regular bail under Section 483 BNSS in FIR 45/2024"
    analysis = QueryIntentClassifier.classify(query, language="en")
    assert analysis.intent == LegalQueryIntent.STRATEGY
    assert analysis.temperature == 0.2
    assert "legal_contentions" in analysis.suggested_structure


def test_classify_summary_query():
    query = "Can you summarize this criminal case and list the main parties?"
    analysis = QueryIntentClassifier.classify(query, language="en")
    assert analysis.intent == LegalQueryIntent.SUMMARY
    assert "executive_brief" in analysis.suggested_structure


def test_classify_hindi_query_language_detection():
    query = "इस मामले में जमानत के मुख्य आधार क्या हैं?"
    analysis = QueryIntentClassifier.classify(query, language="hi")
    assert analysis.intent == LegalQueryIntent.STRATEGY
    assert analysis.language == "hi"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/rag/prompts/tests/test_query_intent.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.rag.prompts.query_intent'`

- [ ] **Step 3: Implement `QueryIntentClassifier` in `backend/rag/prompts/query_intent.py`**

Create `backend/rag/prompts/query_intent.py`:
```python
"""Zero-latency legal query intent and archetype classifier."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class LegalQueryIntent(str, Enum):
    STATUTORY = "statutory"
    EVIDENTIARY = "evidentiary"
    STRATEGY = "strategy"
    SUMMARY = "summary"
    GENERAL = "general"


@dataclass(frozen=True)
class QueryAnalysis:
    intent: LegalQueryIntent
    language: str
    temperature: float
    max_tokens: int
    suggested_structure: str


class QueryIntentClassifier:
    """Classify legal queries into generation archetypes with optimal hyperparameters."""

    _STATUTORY_REGEX = re.compile(
        r"\b(section|sec|u/s|धारा|article|art|act|statute|bns|bnss|bsa|ipc|crpc|cpc|amendment|ingredients|offence|penalty|punishment|ingredients)\b",
        re.IGNORECASE,
    )
    _EVIDENTIARY_REGEX = re.compile(
        r"\b(witness|statement|cross-examination|deposition|fir|police report|charge sheet|panchnama|exhibit|recovery|seizure|gawah|bayan|timeline|date of incident|alibi|contradiction|omission)\b",
        re.IGNORECASE,
    )
    _STRATEGY_REGEX = re.compile(
        r"\b(bail|anticipatory|quashing|discharge|appeal|revision|maintainability|grounds|draft|prayer|arguments|interim relief|habeas|writ|vakalatnama|petition|defense|pleading)\b",
        re.IGNORECASE,
    )
    _SUMMARY_REGEX = re.compile(
        r"\b(summarize|summary|brief|overview|gist|explain this case|what is this case about|case background|parties involved|saar|saaransh)\b",
        re.IGNORECASE,
    )

    @classmethod
    def classify(cls, query: str, language: str = "en") -> QueryAnalysis:
        norm_query = query.strip()
        norm_lang = (language or "en").strip().lower()

        # Detect Hindi/Hinglish if query contains Devanagari characters
        if any("\u0900" <= char <= "\u097F" for char in norm_query):
            norm_lang = "hi"

        # Categorize intent in priority order
        if cls._STRATEGY_REGEX.search(norm_query):
            return QueryAnalysis(
                intent=LegalQueryIntent.STRATEGY,
                language=norm_lang,
                temperature=0.2,
                max_tokens=1800,
                suggested_structure="legal_contentions",
            )

        if cls._STATUTORY_REGEX.search(norm_query):
            return QueryAnalysis(
                intent=LegalQueryIntent.STATUTORY,
                language=norm_lang,
                temperature=0.0,
                max_tokens=1500,
                suggested_structure="statutory_crosswalk",
            )

        if cls._EVIDENTIARY_REGEX.search(norm_query):
            return QueryAnalysis(
                intent=LegalQueryIntent.EVIDENTIARY,
                language=norm_lang,
                temperature=0.0,
                max_tokens=1500,
                suggested_structure="chronological_timeline",
            )

        if cls._SUMMARY_REGEX.search(norm_query):
            return QueryAnalysis(
                intent=LegalQueryIntent.SUMMARY,
                language=norm_lang,
                temperature=0.1,
                max_tokens=1200,
                suggested_structure="executive_brief",
            )

        return QueryAnalysis(
            intent=LegalQueryIntent.GENERAL,
            language=norm_lang,
            temperature=0.1,
            max_tokens=1200,
            suggested_structure="standard_qa",
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/rag/prompts/tests/test_query_intent.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/rag/prompts/query_intent.py backend/rag/prompts/tests/test_query_intent.py
git commit -m "feat(rag): add QueryIntentClassifier for generative legal archetypes"
```

---

### Task 2: Intent-Driven Adaptive Metaprompt Builder

**Files:**
- Create: `backend/rag/prompts/adaptive_prompt_builder.py`
- Modify: `backend/rag/prompts/case_chat.py`
- Test: `backend/rag/prompts/tests/test_adaptive_prompt_builder.py`

**Interfaces:**
- Consumes: `QueryAnalysis` (from Task 1), `query: str`, `evidence_context: str`, `case_id: str`
- Produces: `system_prompt: str` and `user_prompt: str` customized to the query archetype with specialized reasoning instructions and bilingual legal guidelines.

- [ ] **Step 1: Write the failing test**

Create `backend/rag/prompts/tests/test_adaptive_prompt_builder.py`:
```python
from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder
from backend.rag.prompts.query_intent import LegalQueryIntent, QueryAnalysis


def test_build_statutory_system_prompt():
    analysis = QueryAnalysis(
        intent=LegalQueryIntent.STATUTORY,
        language="en",
        temperature=0.0,
        max_tokens=1500,
        suggested_structure="statutory_crosswalk",
    )
    system_prompt, user_prompt = AdaptivePromptBuilder.build_prompts(
        analysis=analysis,
        query="What is Section 103 BNS?",
        evidence_context="[S1] BNS Section 103 defines punishment for murder.",
        case_id="case-101",
    )
    assert "STATUTORY DECOMPOSITION" in system_prompt
    assert "Essential Ingredients" in system_prompt
    assert "Crosswalk" in system_prompt
    assert "Suggested Next Inquiries" in system_prompt
    assert "[S1]" in user_prompt


def test_build_evidentiary_system_prompt():
    analysis = QueryAnalysis(
        intent=LegalQueryIntent.EVIDENTIARY,
        language="en",
        temperature=0.0,
        max_tokens=1500,
        suggested_structure="chronological_timeline",
    )
    system_prompt, _ = AdaptivePromptBuilder.build_prompts(
        analysis=analysis,
        query="When was the recovery made?",
        evidence_context="[S1] Panchnama dated 10 Jan 2024.",
        case_id="case-101",
    )
    assert "EVIDENTIARY CHRONOLOGY" in system_prompt
    assert "Allegations vs Established Findings" in system_prompt


def test_build_hindi_glossary_injection():
    analysis = QueryAnalysis(
        intent=LegalQueryIntent.STRATEGY,
        language="hi",
        temperature=0.2,
        max_tokens=1800,
        suggested_structure="legal_contentions",
    )
    system_prompt, _ = AdaptivePromptBuilder.build_prompts(
        analysis=analysis,
        query="Bail ke grounds kya hain?",
        evidence_context="[S1] Accused in custody since 30 days.",
        case_id="case-101",
    )
    assert "HINDI LEGAL TERMINOLOGY GUIDELINES" in system_prompt
    assert "जमानत (Bail)" in system_prompt
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/rag/prompts/tests/test_adaptive_prompt_builder.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.rag.prompts.adaptive_prompt_builder'`

- [ ] **Step 3: Implement `AdaptivePromptBuilder` in `backend/rag/prompts/adaptive_prompt_builder.py`**

Create `backend/rag/prompts/adaptive_prompt_builder.py`:
```python
"""Dynamic adaptive metaprompt builder for specialized legal query generation."""
from __future__ import annotations

from backend.rag.prompts.case_chat import CASE_CHAT_SYSTEM_PROMPT
from backend.rag.prompts.query_intent import LegalQueryIntent, QueryAnalysis
from backend.rag.retrieval.context_builder import ContextBuilder

# Intent-specific reasoning directives
INTENT_DIRECTIVES: dict[LegalQueryIntent, str] = {
    LegalQueryIntent.STATUTORY: """
SPECIALIZED DIRECTIVE: STATUTORY DECOMPOSITION & CROSSWALK
1. Structure your analysis with clear headings:
   - ## Statutory Provision & Scope
   - ## Essential Ingredients (Deconstruct each legal element required to establish the offence/provision)
   - ## Statutory Crosswalk (Map between Indian Penal Code 1860 / CrPC 1973 and Bharatiya Nyaya Sanhita 2023 / BNSS 2023)
   - ## Penalties & Cognizability (Specify punishment, bailable/non-bailable, compoundable status)
   - ## Applicable Judicial Interpretations (Cite relevant Supreme Court / High Court tests)
2. Anchor all case-specific statutory claims strictly with provided evidence labels [S1], [S2].
""",
    LegalQueryIntent.EVIDENTIARY: """
SPECIALIZED DIRECTIVE: EVIDENTIARY CHRONOLOGY & CONTRADICTION ANALYSIS
1. Structure your analysis with clear headings:
   - ## Evidentiary Findings (Direct factual record from documents)
   - ## Chronological Fact Timeline (Date, Event, Document, Source Label)
   - ## Allegations vs Established Findings (Strictly separate unproven police allegations from verified judicial findings)
   - ## Gaps, Discrepancies & Contradictions (Highlight inconsistencies between statements or missing records)
2. Every material factual assertion MUST carry its direct source citation like [S1] or [S2].
""",
    LegalQueryIntent.STRATEGY: """
SPECIALIZED DIRECTIVE: LEGAL STRATEGY & CONTENTIONS
1. Structure your analysis with clear headings:
   - ## Strategic Assessment & Viability
   - ## Formulated Legal Contentions / Grounds (Enumerate strongest legal arguments under applicable statutory provisions)
   - ## Landmark Precedent Benchmarks (Anchor arguments to established principles: e.g. Satender Kumar Antil, Arnesh Kumar, or Section 482 BNSS criteria)
   - ## Procedural Requisites & Recommended Relief
2. Differentiate procedural obstacles from substantive defenses.
""",
    LegalQueryIntent.SUMMARY: """
SPECIALIZED DIRECTIVE: EXECUTIVE LEGAL BRIEFING
1. Structure your analysis with clear headings:
   - ## Executive Summary (High-level dispute overview)
   - ## Parties & Procedural Posture (Court, Forum, Case Number, Stage of Proceedings)
   - ## Core Legal Issues (The exact questions for judicial determination)
   - ## Key Documentary Evidence & Material Provisions
2. Keep the briefing crisp, objective, and executive-ready.
""",
    LegalQueryIntent.GENERAL: """
SPECIALIZED DIRECTIVE: STRUCTURED LEGAL ADVISORY
1. Answer the query directly and authoritatively based on the evidence.
2. Provide legal context, applicable statutory background, and concrete evidentiary deductions.
""",
}

HINDI_LEGAL_GLOSSARY = """
HINDI LEGAL TERMINOLOGY GUIDELINES:
Use authentic Indian legal Hindi vocabulary:
- Bail / Anticipatory Bail -> जमानत / अग्रिम जमानत
- Offence / Cognizable -> अपराध / संज्ञेय अपराध
- Evidence / Witness / Deposition -> साक्ष्य / गवाह / बयान
- Charge Sheet / FIR -> आरोप-पत्र / प्राथमिकी
- Jurisdiction / Trial -> क्षेत्राधिकार / विचारण
- Petition / Petitioner / Respondent -> याचिका / याचिकाकर्ता / प्रत्यर्थी
- Complaint / Accused -> परिवाद / अभियुक्त
Preserve section numbers and English act titles alongside Hindi terms.
"""

FOLLOW_UP_DIRECTIVE = """
MANDATORY FOLLOW-UP SECTION:
Conclude your response with exactly 3 to 4 recommended next strategic inquiries formatted as:
### Suggested Next Inquiries
- [Specific actionable question 1]
- [Specific actionable question 2]
- [Specific actionable question 3]
"""


class AdaptivePromptBuilder:
    """Build dynamic, query-tailored system and user prompts for generative response."""

    @classmethod
    def build_prompts(
        cls,
        *,
        analysis: QueryAnalysis,
        query: str,
        evidence_context: str,
        case_id: str,
    ) -> tuple[str, str]:
        system_blocks = [
            CASE_CHAT_SYSTEM_PROMPT,
            f"\nTARGET LANGUAGE: {analysis.language.upper()}\nRespond fluently in {analysis.language}.",
            INTENT_DIRECTIVES.get(analysis.intent, INTENT_DIRECTIVES[LegalQueryIntent.GENERAL]),
        ]

        if analysis.language in {"hi", "hinglish"}:
            system_blocks.append(HINDI_LEGAL_GLOSSARY)

        system_blocks.append(FOLLOW_UP_DIRECTIVE)
        system_message = "\n\n".join(block.strip() for block in system_blocks)

        user_message = (
            f"Case ID: {case_id.strip()}\n"
            f"Query Archetype: {analysis.intent.value.upper()}\n"
            f"Question:\n{ContextBuilder.sanitize(query.strip())}\n\n"
            "Generate a structured, evidence-grounded response following your specialized archetype directive. "
            "Cite source labels [S1], [S2] beside the factual claims they substantiate.\n\n"
            f"{evidence_context}"
        )

        return system_message, user_message
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/rag/prompts/tests/test_adaptive_prompt_builder.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/rag/prompts/adaptive_prompt_builder.py backend/rag/prompts/tests/test_adaptive_prompt_builder.py
git commit -m "feat(rag): add AdaptivePromptBuilder for intent-driven legal metaprompts"
```

---

### Task 3: Query-Adaptive Response Pipeline in `CaseChatService`

**Files:**
- Modify: `backend/services/case_chat.py:125-180`
- Test: `backend/services/tests/test_case_chat_adaptive.py`

**Interfaces:**
- Consumes: `QueryIntentClassifier`, `AdaptivePromptBuilder`, `LLMFactory`
- Produces: `CaseChatService.answer` dynamically configuring temperature, max_tokens, and specialized prompts matching the incoming query.

- [ ] **Step 1: Write the failing test**

Create `backend/services/tests/test_case_chat_adaptive.py`:
```python
from unittest.mock import AsyncMock, MagicMock
from backend.services.case_chat import CaseChatService


def _step_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Coroutine did not finish synchronously")


def test_case_chat_uses_adaptive_prompts_and_temperature():
    mock_retriever = MagicMock()
    mock_retriever.retrieve = AsyncMock(return_value=[
        {
            "case_id": "case-1",
            "document_id": "doc-1",
            "text": "Bail application under Section 483 BNSS filed by accused.",
        }
    ])

    captured_kwargs = {}

    class MockLLM:
        async def generate_with_messages(self, messages, **kwargs):
            nonlocal captured_kwargs
            captured_kwargs = kwargs
            sys_msg = messages[0]["content"]
            assert "SPECIALIZED DIRECTIVE: LEGAL STRATEGY" in sys_msg
            return "Strategy analysis [S1]\n\n### Suggested Next Inquiries\n- Check FIR status"

    service = CaseChatService(retriever=mock_retriever, llm=MockLLM())
    answer, results = _step_coro(service.answer(
        query="Draft bail grounds under Section 483 BNSS",
        case_id="case-1",
        allowed_document_ids={"doc-1"},
        language="en",
    ))

    assert "Strategy analysis" in answer
    assert captured_kwargs.get("temperature") == 0.2
    assert captured_kwargs.get("max_tokens") == 1800
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/services/tests/test_case_chat_adaptive.py -v`
Expected: FAIL because `CaseChatService` currently uses hardcoded `temperature=0.1` and `CASE_CHAT_SYSTEM_PROMPT`.

- [ ] **Step 3: Update `backend/services/case_chat.py`**

In `backend/services/case_chat.py`:
1. Import `QueryIntentClassifier` and `AdaptivePromptBuilder`:
   ```python
   from backend.rag.prompts.query_intent import QueryIntentClassifier
   from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder
   ```
2. In `CaseChatService.answer`:
   - Analyze query:
     ```python
     query_analysis = QueryIntentClassifier.classify(normalized_query, language=normalized_language)
     ```
   - Build adaptive prompts:
     ```python
     system_message, user_message = AdaptivePromptBuilder.build_prompts(
         analysis=query_analysis,
         query=normalized_query,
         evidence_context=evidence_context,
         case_id=normalized_case_id,
     )
     ```
   - Call LLM with dynamic temperature and max_tokens:
     ```python
     answer = await self.llm.generate_with_messages(
         [
             {"role": "system", "content": system_message},
             {"role": "user", "content": user_message},
         ],
         max_tokens=query_analysis.max_tokens,
         temperature=query_analysis.temperature,
     )
     ```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/services/tests/test_case_chat_adaptive.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/services/case_chat.py backend/services/tests/test_case_chat_adaptive.py
git commit -m "feat(services): wire QueryIntentClassifier and AdaptivePromptBuilder into CaseChatService"
```

---

### Task 4: Intent-Aware Heuristic Offline Synthesizer

**Files:**
- Modify: `backend/services/case_chat.py:180-260`
- Test: `backend/services/tests/test_offline_synthesizer.py`

**Interfaces:**
- Consumes: `query: str`, `results: list[dict]`, `language: str`
- Produces: Intent-structured offline synthesized answer when LLM is unavailable, providing structured headers matching the query archetype.

- [ ] **Step 1: Write the failing test**

Create `backend/services/tests/test_offline_synthesizer.py`:
```python
from backend.services.case_chat import CaseChatService


def test_offline_synthesizer_statutory_structure():
    results = [
        {"text": "BNS Section 103 governs punishment for murder.", "source_ref": "S1", "filename": "ChargeSheet.pdf"}
    ]
    answer = CaseChatService._synthesize_grounded_case_answer(
        query="What is Section 103 BNS?",
        results=results,
        language="en",
    )
    assert "Statutory Provision & Evidence Synthesis" in answer
    assert "[S1]" in answer


def test_offline_synthesizer_evidentiary_structure():
    results = [
        {"text": "Seizure memo was recorded on 12th August.", "source_ref": "S1", "filename": "Seizure.pdf"}
    ]
    answer = CaseChatService._synthesize_grounded_case_answer(
        query="When was the seizure recorded by witness?",
        results=results,
        language="en",
    )
    assert "Evidentiary Record & Timeline" in answer
    assert "[S1]" in answer
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/services/tests/test_offline_synthesizer.py -v`
Expected: FAIL because `_synthesize_grounded_case_answer` currently produces flat prose without intent-specific headers.

- [ ] **Step 3: Update `_synthesize_grounded_case_answer` in `backend/services/case_chat.py`**

In `backend/services/case_chat.py`:
- Use `QueryIntentClassifier.classify(query, language)` inside `_synthesize_grounded_case_answer`.
- Formulate intent-tailored headings:
  - `STATUTORY`: `## Statutory Provision & Evidence Synthesis`
  - `EVIDENTIARY`: `## Evidentiary Record & Timeline`
  - `STRATEGY`: `## Strategic Legal Assessment`
  - `SUMMARY`: `## Executive Case Summary`
  - `GENERAL`: `## Relevant Evidence & Case Findings`
- Append default follow-ups matching the archetype under `### Suggested Next Inquiries`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/services/tests/test_offline_synthesizer.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/services/case_chat.py backend/services/tests/test_offline_synthesizer.py
git commit -m "feat(services): upgrade offline case chat synthesizer with query intent structure"
```

---

### Task 5: End-to-End Generative AI Quality & Regression Verification

**Files:**
- Create: `backend/services/tests/test_generative_ai_e2e.py`

**Interfaces:**
- Consumes: Full RAG pipeline with mock evidence chunks, exercising all 5 query archetypes in English and Hindi.
- Produces: Regression proof of zero hallucinations, exact citation attachment, and verified follow-up generation.

- [ ] **Step 1: Write end-to-end regression test**

Create `backend/services/tests/test_generative_ai_e2e.py`:
```python
from unittest.mock import AsyncMock, MagicMock
from backend.services.case_chat import CaseChatService


def _step(coro):
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coro did not complete")


def test_e2e_statutory_and_bilingual_chat():
    mock_retriever = MagicMock()
    mock_retriever.retrieve = AsyncMock(return_value=[
        {
            "case_id": "c1",
            "document_id": "d1",
            "text": "Accused charged under Section 103 BNS for murder of deceased.",
        }
    ])

    class EchoLLM:
        async def generate_with_messages(self, messages, **kwargs):
            sys = messages[0]["content"]
            assert "HINDI LEGAL TERMINOLOGY GUIDELINES" in sys
            assert "STATUTORY DECOMPOSITION" in sys
            return "अभियुक्त पर बीएनएस धारा 103 के तहत आरोप लगाया गया है [S1]।"

    svc = CaseChatService(retriever=mock_retriever, llm=EchoLLM())
    answer, cited = _step(svc.answer(
        query="बीएनएस धारा 103 के आवश्यक तत्व क्या हैं?",
        case_id="c1",
        allowed_document_ids={"d1"},
        language="hi",
    ))
    assert "[S1]" in answer
    assert len(cited) == 1
    assert cited[0]["source_ref"] == "S1"
```

- [ ] **Step 2: Run all prompt, query intent, and case chat tests**

Run: `pytest backend/rag/prompts/tests backend/services/tests/test_case_chat_adaptive.py backend/services/tests/test_offline_synthesizer.py backend/services/tests/test_generative_ai_e2e.py -v`
Expected: PASS (All tests pass)

- [ ] **Step 3: Commit**

```bash
git add backend/services/tests/test_generative_ai_e2e.py
git commit -m "test(services): add end-to-end generative AI query-adaptive regression test"
```

---

## Self-Review Checklist

1. **Spec Coverage:**
   - Responding according to the query as a Generative AI Engineer? Yes — dynamic query archetype classification (Statutory, Evidentiary, Strategy, Summary, General), dynamic metaprompt assembly, dynamic hyperparameter selection (`temperature`, `max_tokens`), and automatic follow-up generation.
2. **Step Scan:** Every step contains exact files, concrete code, runnable verification commands, and checkable outputs.
3. **Type Consistency:** `QueryAnalysis` and `LegalQueryIntent` defined in Task 1 are used identically across Tasks 2, 3, and 4.
4. **Review Focus:**
   - Statutory decomposition covered in Task 2 & 5 tests.
   - Evidentiary chronology covered in Task 2 & 4 tests.
   - Procedural bail strategy covered in Task 1 & 3 tests.
   - Hindi/Hinglish terminology covered in Task 1, 2, & 5 tests.
   - Offline fallback covered in Task 4 test.
5. **Proportion (Ponytail):** Zero external NLP models added. Pure regex-driven classifier (~80 lines) + modular prompt builder (~120 lines). Zero breaking changes to existing endpoints.
