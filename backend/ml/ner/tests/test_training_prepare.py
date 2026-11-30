import pytest

from backend.ml.ner.training.prepare import prepare_label_mapping


def test_training_preparation_rejects_empty_mapping():
    with pytest.raises(ValueError, match="Missing explicit mappings"):
        prepare_label_mapping(["JUDGE"])


def test_training_preparation_accepts_valid_explicit_mapping():
    result = prepare_label_mapping(
        ["JUDGE_SOURCE"],
        mapping={"JUDGE_SOURCE": "JUDGE"},
    )

    assert result == {"JUDGE_SOURCE": "JUDGE"}


def test_training_preparation_rejects_unknown_target():
    with pytest.raises(ValueError, match="Unsupported application labels"):
        prepare_label_mapping(
            ["JUDGE_SOURCE"],
            mapping={"JUDGE_SOURCE": "UNKNOWN"},
        )
