
import pytest

from backend.ml.embeddings.src.schemas import (
    EmbeddingRequest,
    EmbeddingResult,
)


def test_valid_embedding_request():
    request = EmbeddingRequest(
        text="Supreme Court judgment",
        language="en",
    )

    assert request.text == "Supreme Court judgment"
    assert request.language == "en"


def test_empty_embedding_text_is_rejected():
    with pytest.raises(ValueError, match="text must not be empty"):
        EmbeddingRequest(text="   ")


def test_empty_language_is_rejected():
    with pytest.raises(ValueError, match="language"):
        EmbeddingRequest(text="Legal document", language=" ")


def test_valid_embedding_result():
    result = EmbeddingResult(
        vector=(0.1, -0.2, 0.3),
        model_name="legal-embedding-model",
        model_version="1.0.0",
    )

    assert result.vector == (0.1, -0.2, 0.3)
    assert result.model_name == "legal-embedding-model"


def test_empty_vector_is_rejected():
    with pytest.raises(ValueError, match="vector must not be empty"):
        EmbeddingResult(
            vector=(),
            model_name="legal-embedding-model",
            model_version="1.0.0",
        )


@pytest.mark.parametrize("invalid_value", [float("nan"), float("inf"), float("-inf"), True])
def test_invalid_vector_values_are_rejected(invalid_value):
    with pytest.raises(ValueError, match="finite number"):
        EmbeddingResult(
            vector=(0.1, invalid_value),
            model_name="legal-embedding-model",
            model_version="1.0.0",
        )



def test_vector_must_be_a_tuple():
    with pytest.raises(
        ValueError,
        match="vector must be a tuple",
    ):
        EmbeddingResult(
            vector=[0.1, 0.2],  # type: ignore[arg-type]
            model_name="legal-embedding-model",
            model_version="1.0.0",
        )



def test_empty_model_version_is_rejected():
    with pytest.raises(ValueError, match="model_version"):
        EmbeddingResult(
            vector=(0.1, 0.2),
            model_name="legal-embedding-model",
            model_version=" ",
        )
