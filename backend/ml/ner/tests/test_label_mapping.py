
import pytest

from backend.ml.ner.training.label_mapping import (
    validate_dataset_label_mapping,
)


APPLICATION_LABELS = ["JUDGE", "COURT", "DATE"]


def test_valid_mapping():
    result = validate_dataset_label_mapping(
        source_labels=["JUDGE_SRC", "COURT_SRC"],
        mapping={
            "JUDGE_SRC": "JUDGE",
            "COURT_SRC": "COURT",
        },
        application_labels=APPLICATION_LABELS,
    )

    assert result == {
        "JUDGE_SRC": "JUDGE",
        "COURT_SRC": "COURT",
    }


def test_rejects_missing_mapping():
    with pytest.raises(ValueError, match="Missing explicit mappings"):
        validate_dataset_label_mapping(
            source_labels=["JUDGE_SRC", "COURT_SRC"],
            mapping={"JUDGE_SRC": "JUDGE"},
            application_labels=APPLICATION_LABELS,
        )


def test_rejects_unsupported_target():
    with pytest.raises(ValueError, match="Unsupported application labels"):
        validate_dataset_label_mapping(
            source_labels=["JUDGE_SRC"],
            mapping={"JUDGE_SRC": "UNKNOWN"},
            application_labels=APPLICATION_LABELS,
        )


def test_rejects_mapping_for_unknown_source():
    with pytest.raises(ValueError, match="absent from the dataset"):
        validate_dataset_label_mapping(
            source_labels=["JUDGE_SRC"],
            mapping={
                "JUDGE_SRC": "JUDGE",
                "OLD_LABEL": "COURT",
            },
            application_labels=APPLICATION_LABELS,
        )


def test_empty_mapping_is_rejected_for_training():
    with pytest.raises(ValueError, match="Missing explicit mappings"):
        validate_dataset_label_mapping(
            source_labels=["JUDGE"],
            mapping={},
            application_labels=APPLICATION_LABELS,
        )


def test_identity_mapping_only_when_explicit_mapping_is_disabled():
    result = validate_dataset_label_mapping(
        source_labels=["JUDGE", "COURT"],
        mapping={},
        application_labels=APPLICATION_LABELS,
        require_explicit_mapping=False,
    )

    assert result == {"JUDGE": "JUDGE", "COURT": "COURT"}


def test_rejects_empty_source_inventory():
    with pytest.raises(ValueError, match="Source dataset labels"):
        validate_dataset_label_mapping(
            source_labels=[],
            mapping={},
            application_labels=APPLICATION_LABELS,
        )
