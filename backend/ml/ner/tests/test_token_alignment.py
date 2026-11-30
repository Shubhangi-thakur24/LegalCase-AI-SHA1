import pytest

from backend.ml.ner.training.token_alignment import (
    IGNORE_INDEX,
    align_token_offsets,
    build_bio_label_ids,
    tokenize_document_windows,
)


LABELS = ["COURT", "JUDGE"]


def test_builds_deterministic_bio_ids():
    assert build_bio_label_ids(LABELS) == {
        "O": 0,
        "B-COURT": 1,
        "I-COURT": 2,
        "B-JUDGE": 3,
        "I-JUDGE": 4,
    }


def test_rejects_duplicate_application_labels():
    with pytest.raises(ValueError, match="unique"):
        build_bio_label_ids(["COURT", "COURT"])


def test_aligns_single_token_entity():
    result = align_token_offsets(
        text="Court spoke",
        spans=[{"start": 0, "end": 5, "label": "COURT", "text": "Court"}],
        offsets=[(0, 0), (0, 5), (6, 11), (0, 0)],
        special_tokens_mask=[1, 0, 0, 1],
        application_labels=LABELS,
    )

    assert result["bio_tags"] == ["IGNORE", "B-COURT", "O", "IGNORE"]
    assert result["labels"] == [IGNORE_INDEX, 1, 0, IGNORE_INDEX]


def test_aligns_multi_subword_entity():
    result = align_token_offsets(
        text="Court",
        spans=[{"start": 0, "end": 5, "label": "COURT"}],
        offsets=[(0, 2), (2, 5)],
        special_tokens_mask=[0, 0],
        application_labels=LABELS,
    )

    assert result["bio_tags"] == ["B-COURT", "I-COURT"]


def test_rejects_entity_not_aligned_to_token_boundaries():
    with pytest.raises(ValueError, match="token boundaries"):
        align_token_offsets(
            text="Court",
            spans=[{"start": 1, "end": 5, "label": "COURT"}],
            offsets=[(0, 2), (2, 5)],
            special_tokens_mask=[0, 0],
            application_labels=LABELS,
        )


def test_ignores_entity_fragment_at_window_boundary():
    result = align_token_offsets(
        text="Court",
        spans=[{"start": 0, "end": 5, "label": "COURT"}],
        offsets=[(2, 5)],
        special_tokens_mask=[0],
        application_labels=LABELS,
    )

    assert result["bio_tags"] == ["IGNORE"]
    assert result["labels"] == [IGNORE_INDEX]


def test_rejects_overlapping_entities():
    with pytest.raises(ValueError, match="Overlapping"):
        align_token_offsets(
            text="Court Judge",
            spans=[
                {"start": 0, "end": 7, "label": "COURT"},
                {"start": 6, "end": 11, "label": "JUDGE"},
            ],
            offsets=[(0, 7), (6, 11)],
            special_tokens_mask=[0, 0],
            application_labels=LABELS,
        )


def test_rejects_unknown_application_label():
    with pytest.raises(ValueError, match="Unknown application label"):
        align_token_offsets(
            text="Court",
            spans=[{"start": 0, "end": 5, "label": "UNKNOWN"}],
            offsets=[(0, 5)],
            special_tokens_mask=[0],
            application_labels=LABELS,
        )


class FakeTokenizer:
    def __call__(self, text, **kwargs):
        assert kwargs["return_offsets_mapping"] is True
        assert kwargs["return_overflowing_tokens"] is True

        return {
            "input_ids": [[0, 11, 12, 2]],
            "attention_mask": [[1, 1, 1, 1]],
            "offset_mapping": [[(0, 0), (0, 5), (6, 11), (0, 0)]],
            "special_tokens_mask": [[1, 0, 0, 1]],
        }


def test_tokenizes_and_aligns_document():
    result = tokenize_document_windows(
        tokenizer=FakeTokenizer(),
        text="Court spoke",
        spans=[{"start": 0, "end": 5, "label": "COURT"}],
        application_labels=LABELS,
        max_length=8,
        stride=2,
    )

    assert len(result) == 1
    assert result[0]["input_ids"] == [0, 11, 12, 2]
    assert result[0]["bio_tags"] == [
        "IGNORE", "B-COURT", "O", "IGNORE"
    ]


def test_rejects_invalid_stride():
    with pytest.raises(ValueError, match="stride"):
        tokenize_document_windows(
            tokenizer=FakeTokenizer(),
            text="Court spoke",
            spans=[],
            application_labels=LABELS,
            max_length=8,
            stride=8,
        )


def test_rejects_mismatched_tokenizer_output_lengths():
    class InvalidTokenizer:
        def __call__(self, text, **kwargs):
            return {
                "input_ids": [[0, 11]],
                "attention_mask": [[1, 1]],
                "offset_mapping": [[(0, 0)]],
                "special_tokens_mask": [[1, 0]],
            }

    with pytest.raises(ValueError, match="lengths differ"):
        tokenize_document_windows(
            tokenizer=InvalidTokenizer(),
            text="Court",
            spans=[],
            application_labels=LABELS,
            max_length=8,
            stride=2,
        )
