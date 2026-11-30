import pytest

from backend.ml.common.model_metadata import ModelMetadata


def test_valid_model_metadata():
    metadata = ModelMetadata(
        task="ner",
        model_name="legal-ner",
        model_version="1.0.0",
        base_model="xlm-roberta-base",
        artifact_format="huggingface",
        labels=("COURT", "PERSON"),
        languages=("en", "hi"),
    )

    assert metadata.task == "ner"
    assert metadata.labels == ("COURT", "PERSON")


def test_empty_model_name_is_rejected():
    with pytest.raises(ValueError, match="model_name"):
        ModelMetadata(
            task="ner",
            model_name=" ",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
        )


def test_duplicate_labels_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        ModelMetadata(
            task="ner",
            model_name="legal-ner",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
            labels=("COURT", "COURT"),
        )


def test_blank_labels_are_rejected():
    with pytest.raises(ValueError, match="must not be empty"):
        ModelMetadata(
            task="ner",
            model_name="legal-ner",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
            labels=("COURT", " "),
        )


def test_duplicate_languages_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        ModelMetadata(
            task="ner",
            model_name="legal-ner",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
            languages=("en", "en"),
        )


def test_blank_languages_are_rejected():
    with pytest.raises(ValueError, match="must not be empty"):
        ModelMetadata(
            task="ner",
            model_name="legal-ner",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
            languages=("en", " "),
        )


def test_labels_must_be_a_tuple():
    with pytest.raises(ValueError, match="labels must be a tuple"):
        ModelMetadata(
            task="ner",
            model_name="legal-ner",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
            labels=["COURT", "PERSON"],  # type: ignore[arg-type]
        )



def test_languages_must_contain_only_strings():
    with pytest.raises(
        ValueError,
        match="languages must contain only strings",
    ):
        ModelMetadata(
            task="ner",
            model_name="legal-ner",
            model_version="1.0.0",
            base_model="xlm-roberta-base",
            artifact_format="huggingface",
            languages=("en", 123),  # type: ignore[arg-type]
        )


def test_metadata_is_immutable():
    metadata = ModelMetadata(
        task="ner",
        model_name="legal-ner",
        model_version="1.0.0",
        base_model="xlm-roberta-base",
        artifact_format="huggingface",
    )

    with pytest.raises(AttributeError):
        setattr(metadata, "model_name", "updated-model")

