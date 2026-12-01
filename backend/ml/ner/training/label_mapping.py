
"""Validate dataset labels before legal NER training."""

from collections.abc import Iterable, Mapping


def validate_dataset_label_mapping(
    source_labels: Iterable[str],
    mapping: Mapping[str, str],
    application_labels: Iterable[str],
    require_explicit_mapping: bool = True,
) -> dict[str, str]:
    """Return a complete, validated mapping for the dataset labels.

    Raises:
        ValueError: If labels are invalid, missing, unsupported,
            or unrelated mapping entries are present.
    """
    labels = list(source_labels)
    allowed_labels = set(application_labels)

    if not labels:
        raise ValueError("Source dataset labels must not be empty")

    if not allowed_labels or any(
        not isinstance(label, str) or not label.strip()
        for label in allowed_labels
    ):
        raise ValueError("Application labels must not be empty")

    if any(not isinstance(label, str) or not label.strip() for label in labels):
        raise ValueError("Source dataset labels must not be empty")

    if any(
        not isinstance(source, str)
        or not source.strip()
        or not isinstance(target, str)
        or not target.strip()
        for source, target in mapping.items()
    ):
        raise ValueError("Dataset label mappings must not be empty")

    source_label_set = set(labels)

    unexpected = set(mapping) - source_label_set
    if unexpected:
        raise ValueError(
            f"Mappings contain labels absent from the dataset: "
            f"{sorted(unexpected)}"
        )

    invalid_targets = set(mapping.values()) - allowed_labels
    if invalid_targets:
        raise ValueError(
            f"Unsupported application labels: {sorted(invalid_targets)}"
        )

    resolved: dict[str, str] = {}

    for source in labels:
        if source in mapping:
            resolved[source] = mapping[source]
        elif not require_explicit_mapping and source in allowed_labels:
            resolved[source] = source
        else:
            resolved[source] = ""

    missing = sorted(
        source for source, target in resolved.items() if not target
    )
    if missing:
        raise ValueError(
            f"Missing explicit mappings for dataset labels: {missing}"
        )

    return resolved
