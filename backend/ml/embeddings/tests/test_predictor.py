
import pytest

from backend.ml.embeddings.inference.predictor import (
    EmbeddingPredictor,
    ModelNotAvailableError,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
    RemoteEmbeddingPredictor,
)


def test_predictor_is_an_abstract_interface():
    
    with pytest.raises(TypeError):
        EmbeddingPredictor()  # pyright: ignore[reportAbstractUsage]


def test_timeout_error_is_a_remote_inference_error():
    assert issubclass(
        RemoteInferenceTimeoutError,
        RemoteInferenceError,
    )


def test_model_unavailable_error_is_a_runtime_error():
    assert issubclass(
        ModelNotAvailableError,
        RuntimeError,
    )

