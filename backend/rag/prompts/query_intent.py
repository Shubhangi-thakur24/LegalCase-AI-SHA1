from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class LegalQueryIntent(str, Enum):
    STATUTORY = "statutory"
    EVIDENTIARY = "evidentiary"
    STRATEGY = "strategy"
    SUMMARY = "summary"
    DRAFTING = "drafting"
    GENERAL = "general"


@dataclass(frozen=True)
class QueryAnalysis:
    intent: LegalQueryIntent
    language: str
    temperature: float
    max_tokens: int
    suggested_structure: list[str]
    is_focused: bool = False


class QueryIntentClassifier:
    _STATUTORY_RE = re.compile(
        r"\b(section|sec|article|art|bns|bnss|bsa|ipc|crpc|cpc|iea|amendment|ingredient|penalty|punishment|offence|cognizable|bailable)\b|"
        r"(धारा|अनुच्छेद|सज़ा|अपराध|बीएनएस|आईपीसी)",
        re.IGNORECASE,
    )
    _EVIDENTIARY_RE = re.compile(
        r"\b(witness|statement|cross[- ]examination|fir|panchnama|recovery|timeline|exhibit|deposite|testimony|inquest|post[- ]mortem|gawah|bayan)\b|"
        r"(गवाह|बयान|साक्ष्य|पंचनामा|पोस्टमार्टम)",
        re.IGNORECASE,
    )
    _STRATEGY_RE = re.compile(
        r"\b(bail|anticipatory|quash|discharge|maintainab|ground|relief|prayer|interim|stay|appeal|revision|zamanat)\b|"
        r"(जमानत|खारिज|याचिका|रणनीति|अपील)",
        re.IGNORECASE,
    )
    _DRAFTING_RE = re.compile(
        r"\b(template|format|petition|pleading|legal notice|affidavit|vakalatnama|plaint|written statement|draft contract|draft agreement|draft document)\b|"
        r"(प्रारूप|टेम्प्लेट|नोटिस प्रारूप|हलफनामा|याचिका प्रारूप)",
        re.IGNORECASE,
    )
    _SUMMARY_RE = re.compile(
        r"\b(summar|overview|gist|brief|background|parties|facts|timeline of events)\b|"
        r"(संक्षेप|सारांश|विवरण)",
        re.IGNORECASE,
    )
    _DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
    _HINGLISH_RE = re.compile(
        r"\b(kya|hai|hain|nahi|nahin|hoga|hogi|bayan|gawah|zamanat|aaropi|kanoon|mujhe|batao|sakte|sakta|mein|hum|unka|unke|isko|iske|karen|raha|rahi)\b",
        re.IGNORECASE,
    )

    @classmethod
    def classify(cls, query: str, language: str = "en") -> QueryAnalysis:
        text = query.strip()
        if cls._DEVANAGARI_RE.search(text):
            detected_lang = "hi"
        elif language in ("en", "mixed") and cls._HINGLISH_RE.search(text):
            detected_lang = "hinglish"
        else:
            detected_lang = language
        is_focused = len(text.split()) <= 10 and not any(
            w in text.lower() for w in (
                "draft", "petition", "strategy", "comprehensive", "detailed",
                "analyze all", "grounds", "arguments", "cross-examination plan",
                "complete", "all facts"
            )
        )

        # Order of precedence: Strategy/Bail -> Drafting -> Statutory -> Evidentiary -> Summary -> General
        if cls._STRATEGY_RE.search(text):
            return QueryAnalysis(
                intent=LegalQueryIntent.STRATEGY,
                language=detected_lang,
                temperature=0.2,
                max_tokens=1800,
                suggested_structure=["procedural_posture", "legal_contentions", "strategic_risks"],
                is_focused=is_focused,
            )
        if cls._DRAFTING_RE.search(text):
            return QueryAnalysis(
                intent=LegalQueryIntent.DRAFTING,
                language=detected_lang,
                temperature=0.25,
                max_tokens=2200,
                suggested_structure=["court_header", "parties_and_case_details", "synopsis_and_dates", "grounds_for_relief", "prayer_clause", "verification"],
                is_focused=False,
            )
        if cls._STATUTORY_RE.search(text):
            return QueryAnalysis(
                intent=LegalQueryIntent.STATUTORY,
                language=detected_lang,
                temperature=0.0,
                max_tokens=1500,
                suggested_structure=["statutory_crosswalk", "statutory_ingredients", "case_application"],
                is_focused=is_focused,
            )
        if cls._EVIDENTIARY_RE.search(text):
            return QueryAnalysis(
                intent=LegalQueryIntent.EVIDENTIARY,
                language=detected_lang,
                temperature=0.0,
                max_tokens=1500,
                suggested_structure=["chronological_timeline", "witness_depositions", "evidentiary_contradictions"],
                is_focused=is_focused,
            )
        if cls._SUMMARY_RE.search(text):
            return QueryAnalysis(
                intent=LegalQueryIntent.SUMMARY,
                language=detected_lang,
                temperature=0.1,
                max_tokens=1200,
                suggested_structure=["executive_brief", "key_parties", "core_allegations", "procedural_stage"],
                is_focused=is_focused,
            )

        return QueryAnalysis(
            intent=LegalQueryIntent.GENERAL,
            language=detected_lang,
            temperature=0.1,
            max_tokens=1200,
            suggested_structure=["direct_answer", "case_evidence_analysis", "conclusions"],
            is_focused=is_focused,
        )
