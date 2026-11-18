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
