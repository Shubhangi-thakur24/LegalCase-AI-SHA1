
from backend.services.important_facts import _to_fact


def test_exact_quote_returns_character_offsets_and_lines():
    text = (
        "Court: District Court\n"
        "The defendant paid Rs. 50,000 on 12-04-2024.\n"
        "Payment is disputed."
    )

    item = {
        "quote": "paid Rs. 50,000 on 12-04-2024",
        "category": "amount",
        "importance": "high",
        "explanation": "Identifies the claimed payment and date.",
    }

    result = _to_fact(text, item, 0)

    assert result is not None

    fact, next_cursor = result

    assert text[fact.start_char:fact.end_char] == fact.quote
    assert fact.line_start == 2
    assert fact.line_end == 2
    assert next_cursor == fact.end_char


def test_paraphrase_not_present_in_source_is_rejected():
    text = "The defendant paid Rs. 50,000."

    item = {
        "quote": "The defendant made a payment of Rs. 50,000.",
        "category": "amount",
        "importance": "high",
        "explanation": "Payment.",
    }

    assert _to_fact(text, item, 0) is None
