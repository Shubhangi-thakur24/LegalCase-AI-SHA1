import pytest

from backend.ml.ner.training.annotation_validator import (
    validate_annotation_record,
    validate_annotation_split,
    validate_bio_tags,
)


MAPPING = {
    "COURT_SOURCE": "COURT",
    "JUDGE_SOURCE": "JUDGE",
}
LABELS = ["COURT", "JUDGE"]


def test_valid_record_normalizes_and_sorts_spans():
    result = validate_annotation_record(
        {
            "text": "Judge spoke.",
            "spans": [
                {"start": 6, "end": 11, "label": "JUDGE_SOURCE"},
                {"start": 0, "end": 5, "label": "COURT_SOURCE"},
            ],
        },
        MAPPING,
        LABELS,
    )

    assert result["spans"] == [
        {"start": 0, "end": 5, "label": "COURT", "text": "Judge"},
        {"start": 6, "end": 11, "label": "JUDGE", "text": "spoke"},
    ]


def test_rejects_invalid_offsets():
    with pytest.raises(ValueError, match="invalid character offsets"):
        validate_annotation_record(
            {"text": "Court", "spans": [
                {"start": 0, "end": 8, "label": "COURT_SOURCE"}
            ]},
            MAPPING,
            LABELS,
        )


def test_rejects_boolean_offsets():
    with pytest.raises(ValueError, match="offsets must be integers"):
        validate_annotation_record(
            {"text": "Court", "spans": [
                {"start": True, "end": 5, "label": "COURT_SOURCE"}
            ]},
            MAPPING,
            LABELS,
        )


def test_rejects_mismatched_supplied_span_text():
    with pytest.raises(ValueError, match="does not match"):
        validate_annotation_record(
            {"text": "Court", "spans": [
                {
                    "start": 0,
                    "end": 5,
                    "label": "COURT_SOURCE",
                    "text": "Judge",
                }
            ]},
            MAPPING,
            LABELS,
        )


def test_rejects_unmapped_source_label():
    with pytest.raises(ValueError, match="Unmapped source label"):
        validate_annotation_record(
            {"text": "Court", "spans": [
                {"start": 0, "end": 5, "label": "UNKNOWN"}
            ]},
            MAPPING,
            LABELS,
        )


def test_rejects_overlapping_spans():
    with pytest.raises(ValueError, match="Overlapping"):
        validate_annotation_record(
            {"text": "Court Judge", "spans": [
                {"start": 0, "end": 7, "label": "COURT_SOURCE"},
                {"start": 5, "end": 11, "label": "JUDGE_SOURCE"},
            ]},
            MAPPING,
            LABELS,
        )


def test_accepts_empty_span_list():
    result = validate_annotation_record(
        {"text": "No entities here.", "spans": []},
        MAPPING,
        LABELS,
    )
    assert result["spans"] == []


def test_split_reports_record_index():
    records = [
        {"text": "Court", "spans": []},
        {"text": "Judge", "spans": [
            {"start": 0, "end": 5, "label": "UNKNOWN"}
        ]},
    ]

    with pytest.raises(ValueError, match="record at index 1"):
        validate_annotation_split(records, MAPPING, LABELS)


def test_valid_bio_tags():
    tags = ["B-COURT", "I-COURT", "O", "B-JUDGE"]
    assert validate_bio_tags(tags, LABELS) == tags


def test_rejects_bio_sequence_starting_with_inside_tag():
    with pytest.raises(ValueError, match="Invalid BIO transition"):
        validate_bio_tags(["I-COURT"], LABELS)


def test_rejects_inside_tag_after_different_entity():
    with pytest.raises(ValueError, match="Invalid BIO transition"):
        validate_bio_tags(["B-COURT", "I-JUDGE"], LABELS)


def test_rejects_unknown_bio_label():
    with pytest.raises(ValueError, match="Invalid BIO tag"):
        validate_bio_tags(["B-UNKNOWN"], LABELS)


def test_rejects_empty_mapping():
    with pytest.raises(ValueError, match="explicit, non-empty"):
        validate_annotation_record(
            {"text": "Court", "spans": []},
            {},
            LABELS,
        )
