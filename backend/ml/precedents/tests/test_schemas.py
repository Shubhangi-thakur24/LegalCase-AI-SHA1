
import pytest

from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResult,
    PrecedentResponse,
)


def test_valid_request():
    request = PrecedentRequest(
        query="Constitutional rights",
        language="en",
        top_k=5,
    )
    assert request.query == "Constitutional rights"
    assert request.top_k == 5


@pytest.mark.parametrize("query", ["", "   ", None, 123])
def test_invalid_query(query):
    with pytest.raises(ValueError):
        PrecedentRequest(query=query)


@pytest.mark.parametrize("top_k", [0, -1, True, 1.5, "5"])
def test_invalid_top_k(top_k):
    with pytest.raises(ValueError):
        PrecedentRequest(query="Legal query", top_k=top_k)


@pytest.mark.parametrize("language", ["", "   ", 123])
def test_invalid_language(language):
    with pytest.raises(ValueError):
        PrecedentRequest(query="Legal query", language=language)


def test_valid_precedent_result():
    result = PrecedentResult(
        case_id="case-001",
        title="Example judgment",
        relevance_score=0.8,
    )
    assert result.relevance_score == 0.8


@pytest.mark.parametrize("score", [-0.1, 1.1, float("nan"), float("inf"), True])
def test_invalid_relevance_score(score):
    with pytest.raises(ValueError):
        PrecedentResult(
            case_id="case-001",
            title="Example judgment",
            relevance_score=score,
        )


@pytest.mark.parametrize(
    "case_id,title",
    [("", "Valid title"), ("case-001", ""), (" ", "Valid title")],
)
def test_invalid_case_identity(case_id, title):
    with pytest.raises(ValueError):
        PrecedentResult(
            case_id=case_id,
            title=title,
            relevance_score=0.5,
        )


def test_response_requires_tuple():
    with pytest.raises(ValueError):
        PrecedentResponse(
            results=[],
            model_name="retriever",
            model_version="1.0",
        )


def test_response_requires_valid_metadata():
    with pytest.raises(ValueError):
        PrecedentResponse(
            results=(),
            model_name=" ",
            model_version="1.0",
        )


def test_response_rejects_wrong_result_type():
    with pytest.raises(ValueError):
        PrecedentResponse(
            results=("not a precedent",),
            model_name="retriever",
            model_version="1.0",
        )
