"""Align character-level legal entities with tokenizer output."""

from collections.abc import Mapping, Sequence
from typing import Any


IGNORE_INDEX = -100


def build_bio_label_ids(
    application_labels: Sequence[str],
) -> dict[str, int]:
    """Build a deterministic BIO tag-to-ID mapping."""
    labels = list(application_labels)

    if not labels or any(
        not isinstance(label, str) or not label.strip()
        for label in labels
    ):
        raise ValueError("Application labels must be non-empty strings")

    if len(set(labels)) != len(labels):
        raise ValueError("Application labels must be unique")

    tags = ["O"]
    for label in labels:
        tags.extend([f"B-{label}", f"I-{label}"])

    return {tag: index for index, tag in enumerate(tags)}


def align_token_offsets(
    text: str,
    spans: Sequence[Mapping[str, Any]],
    offsets: Sequence[Sequence[int]],
    special_tokens_mask: Sequence[int],
    application_labels: Sequence[str],
) -> dict[str, Any]:
    """Align validated character spans to one tokenizer window.

    Partial entities at window boundaries are ignored for loss calculation
    rather than assigned incorrect BIO labels.
    """
    if not isinstance(text, str) or not text:
        raise ValueError("Text must be a non-empty string")

    if len(offsets) != len(special_tokens_mask):
        raise ValueError("Offsets and special-token mask lengths must match")

    label_to_id = build_bio_label_ids(application_labels)
    allowed_labels = set(application_labels)

    bio_tags = ["O"] * len(offsets)
    labels = [label_to_id["O"]] * len(offsets)

    token_offsets: list[tuple[int, int]] = []
    for index, offset in enumerate(offsets):
        if len(offset) != 2:
            raise ValueError(f"Invalid token offset at index {index}")

        start, end = offset
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
            or start < 0
            or end < start
            or end > len(text)
        ):
            raise ValueError(f"Invalid token offset at index {index}")

        token_offsets.append((start, end))

    previous_end = 0
    normalized_spans = sorted(
        spans, key=lambda span: (span["start"], span["end"])
    )

    for index, span in enumerate(normalized_spans):
        start = span.get("start")
        end = span.get("end")
        label = span.get("label")

        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
            or start < 0
            or end <= start
            or end > len(text)
        ):
            raise ValueError(f"Invalid entity span at index {index}")

        if label not in allowed_labels:
            raise ValueError(
                f"Unknown application label at span {index}: {label!r}"
            )

        if index > 0 and start < previous_end:
            raise ValueError("Overlapping entity spans are not supported")

        if span.get("text", text[start:end]) != text[start:end]:
            raise ValueError(f"Entity text mismatch at span {index}")

        previous_end = end

    visible_indices = [
        i
        for i, ((start, end), special) in enumerate(
            zip(token_offsets, special_tokens_mask)
        )
        if not special and end > start
    ]

    if any(
        special not in (0, 1, False, True)
        for special in special_tokens_mask
    ):
        raise ValueError("Special-token mask values must be 0 or 1")

    if not visible_indices:
        for i in range(len(offsets)):
            labels[i] = IGNORE_INDEX
        return {"bio_tags": bio_tags, "labels": labels}

    window_start = min(token_offsets[i][0] for i in visible_indices)
    window_end = max(token_offsets[i][1] for i in visible_indices)

    for span_index, span in enumerate(normalized_spans):
        entity_start = span["start"]
        entity_end = span["end"]
        entity_label = span["label"]

        overlapping_tokens = [
            i
            for i in visible_indices
            if token_offsets[i][0] < entity_end
            and token_offsets[i][1] > entity_start
        ]

        if not overlapping_tokens:
            continue

        fully_inside = (
            entity_start >= window_start and entity_end <= window_end
        )

        if not fully_inside:
            # The entity crosses a window boundary. Exclude its visible
            # fragments from the loss to avoid incorrect partial labels.
            for i in overlapping_tokens:
                labels[i] = IGNORE_INDEX
                bio_tags[i] = "IGNORE"
            continue

        first_token = overlapping_tokens[0]
        last_token = overlapping_tokens[-1]

        if (
            token_offsets[first_token][0] != entity_start
            or token_offsets[last_token][1] != entity_end
        ):
            raise ValueError(
                f"Entity span {span_index} does not align with token boundaries"
            )

        for token_position, i in enumerate(overlapping_tokens):
            prefix = "B" if token_position == 0 else "I"
            tag = f"{prefix}-{entity_label}"
            bio_tags[i] = tag
            labels[i] = label_to_id[tag]

    for i, special in enumerate(special_tokens_mask):
        if special:
            labels[i] = IGNORE_INDEX
            bio_tags[i] = "IGNORE"

    return {"bio_tags": bio_tags, "labels": labels}


def _as_windows(value: Any, field: str) -> list[list[Any]]:
    """Normalize single-window and overflow-window tokenizer outputs."""
    if value is None:
        raise ValueError(f"Tokenizer did not return {field}")

    if len(value) == 0:
        return []

    if field == "offset_mapping":
        first = value[0]
        if (
            isinstance(first, (tuple, list))
            and len(first) == 2
            and all(isinstance(item, int) for item in first)
        ):
            return [list(value)]

    elif isinstance(value[0], int):
        return [list(value)]

    return [list(window) for window in value]


def tokenize_document_windows(
    tokenizer: Any,
    text: str,
    spans: Sequence[Mapping[str, Any]],
    application_labels: Sequence[str],
    max_length: int = 512,
    stride: int = 64,
) -> list[dict[str, Any]]:
    """Tokenize a document into overlapping windows and align BIO labels.

    Requires a fast tokenizer that supports offset mappings.
    Offsets must refer to the original input text.
    """
    if max_length <= 0:
        raise ValueError("max_length must be positive")

    if stride < 0 or stride >= max_length:
        raise ValueError("stride must be >= 0 and smaller than max_length")

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text must be a non-empty string")

    try:
        encoded = tokenizer(
            text,
            truncation=True,
            max_length=max_length,
            stride=stride,
            return_overflowing_tokens=True,
            return_offsets_mapping=True,
            return_special_tokens_mask=True,
            padding=False,
        )
    except (NotImplementedError, TypeError, ValueError) as exc:
        raise ValueError(
            "Tokenizer must support fast-tokenizer offset mappings "
            "and overflowing windows"
        ) from exc

    input_windows = _as_windows(encoded.get("input_ids"), "input_ids")
    offset_windows = _as_windows(
        encoded.get("offset_mapping"), "offset_mapping"
    )
    mask_windows = _as_windows(
        encoded.get("special_tokens_mask"), "special_tokens_mask"
    )
    attention_windows = _as_windows(
        encoded.get("attention_mask"), "attention_mask"
    )

    window_counts = {
        len(input_windows),
        len(offset_windows),
        len(mask_windows),
        len(attention_windows),
    }
    if len(window_counts) != 1 or not input_windows:
        raise ValueError("Tokenizer returned inconsistent or empty windows")

    results = []

    for window_index, (input_ids, offsets, special_mask, attention) in enumerate(
        zip(input_windows, offset_windows, mask_windows, attention_windows)
    ):
        if not (
            len(input_ids) == len(offsets) == len(special_mask) == len(attention)
        ):
            raise ValueError(
                f"Tokenizer output lengths differ in window {window_index}"
            )

        aligned = align_token_offsets(
            text=text,
            spans=spans,
            offsets=offsets,
            special_tokens_mask=special_mask,
            application_labels=application_labels,
        )

        results.append(
            {
                "input_ids": input_ids,
                "attention_mask": attention,
                "offset_mapping": offsets,
                "bio_tags": aligned["bio_tags"],
                "labels": aligned["labels"],
            }
        )

    return results
