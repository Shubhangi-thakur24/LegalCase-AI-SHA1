"""Validate legal NER annotations before tokenization and training."""

from collections.abc import Iterable, Mapping
from typing import Any


def validate_annotation_record(
    record: Mapping[str, Any],
    label_mapping: Mapping[str, str],
    application_labels: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Validate one record and return normalized, sorted entity spans.

    Expected record format:
        {
            "text": "The court...",
            "spans": [
                {"start": 0, "end": 5, "label": "COURT_SOURCE"}
            ]
        }

    Character offsets use Python's half-open convention: [start, end).
    The optional span "text" field, if supplied, must match the source text.
    """
    if not isinstance(record, Mapping):
        raise ValueError("Annotation record must be a mapping")

    text = record.get("text")
    spans = record.get("spans")

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Record text must be a non-empty string")

    if not isinstance(spans, list):
        raise ValueError("Record spans must be a list")

    if not isinstance(label_mapping, Mapping) or not label_mapping:
        raise ValueError("An explicit, non-empty label mapping is required")

    if any(
        not isinstance(source, str)
        or not source.strip()
        or not isinstance(target, str)
        or not target.strip()
        for source, target in label_mapping.items()
    ):
        raise ValueError("Label mapping keys and values must be non-empty strings")

    allowed_labels = (
        set(application_labels)
        if application_labels is not None
        else set(label_mapping.values())
    )

    if not allowed_labels or any(
        not isinstance(label, str) or not label.strip()
        for label in allowed_labels
    ):
        raise ValueError("Application labels must be non-empty strings")

    invalid_targets = set(label_mapping.values()) - allowed_labels
    if invalid_targets:
        raise ValueError(
            f"Unsupported mapping targets: {sorted(invalid_targets)}"
        )

    normalized_spans: list[dict[str, Any]] = []

    for index, span in enumerate(spans):
        if not isinstance(span, Mapping):
            raise ValueError(f"Span {index} must be a mapping")

        start = span.get("start")
        end = span.get("end")
        source_label = span.get("label")

        # bool is a subclass of int, so reject it explicitly.
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
        ):
            raise ValueError(f"Span {index} offsets must be integers")

        if start < 0 or end <= start or end > len(text):
            raise ValueError(f"Span {index} has invalid character offsets")

        if not isinstance(source_label, str) or not source_label.strip():
            raise ValueError(f"Span {index} must have a non-empty label")

        if source_label not in label_mapping:
            raise ValueError(
                f"Unmapped source label in span {index}: {source_label!r}"
            )

        canonical_label = label_mapping[source_label]
        if canonical_label not in allowed_labels:
            raise ValueError(
                f"Unsupported application label in span {index}: "
                f"{canonical_label!r}"
            )

        actual_text = text[start:end]
        if not actual_text.strip():
            raise ValueError(f"Span {index} points to empty or whitespace text")

        supplied_text = span.get("text")
        if supplied_text is not None and supplied_text != actual_text:
            raise ValueError(
                f"Span {index} text does not match text[start:end]"
            )

        normalized_spans.append(
            {
                "start": start,
                "end": end,
                "label": canonical_label,
                "text": actual_text,
            }
        )

    normalized_spans.sort(key=lambda item: (item["start"], item["end"]))

    previous_end = 0
    for index, span in enumerate(normalized_spans):
        if index > 0 and span["start"] < previous_end:
            raise ValueError("Overlapping entity spans are not supported")
        previous_end = span["end"]

    return {"text": text, "spans": normalized_spans}


def validate_annotation_split(
    records: Iterable[Mapping[str, Any]],
    label_mapping: Mapping[str, str],
    application_labels: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Validate all records in one dataset split."""
    validated_records = []

    for index, record in enumerate(records):
        try:
            validated_records.append(
                validate_annotation_record(
                    record=record,
                    label_mapping=label_mapping,
                    application_labels=application_labels,
                )
            )
        except (ValueError, TypeError) as exc:
            raise ValueError(
                f"Invalid annotation record at index {index}: {exc}"
            ) from exc

    return validated_records


def validate_bio_tags(
    tags: Iterable[str],
    application_labels: Iterable[str],
) -> list[str]:
    """Validate token-level BIO tags and return them as a list.

    This validates tags after tokenization; it does not tokenize text
    or generate BIO tags from character spans.
    """
    tag_list = list(tags)
    allowed_labels = set(application_labels)
    previous_prefix = "O"
    previous_label: str | None = None

    for index, tag in enumerate(tag_list):
        if not isinstance(tag, str):
            raise ValueError(f"BIO tag at index {index} must be a string")

        if tag == "O":
            previous_prefix = "O"
            previous_label = None
            continue

        if "-" not in tag:
            raise ValueError(f"Invalid BIO tag at index {index}: {tag!r}")

        prefix, label = tag.split("-", 1)

        if prefix not in {"B", "I"} or label not in allowed_labels:
            raise ValueError(f"Invalid BIO tag at index {index}: {tag!r}")

        if prefix == "I" and not (
            previous_prefix in {"B", "I"} and previous_label == label
        ):
            raise ValueError(
                f"Invalid BIO transition at index {index}: {tag!r}"
            )

        previous_prefix = prefix
        previous_label = label

    return tag_list
