"""Validate legal NER labels before training-data preparation."""

from collections.abc import Iterable, Mapping

from backend.ml.ner.configs.config_loader import load_ner_config
from backend.ml.ner.training.label_mapping import (
    validate_dataset_label_mapping,
)


def prepare_label_mapping(
    source_labels: Iterable[str],
    mapping: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Load NER configuration and validate the dataset label mapping.

    This function validates labels only; it does not tokenize documents
    or convert annotations to BIO tags.
    """
    config = load_ner_config()
    effective_mapping = (
        config.labels.dataset_label_mapping if mapping is None else mapping
    )

    return validate_dataset_label_mapping(
        source_labels=source_labels,
        mapping=effective_mapping,
        application_labels=config.labels.application_labels,
        require_explicit_mapping=config.labels.require_explicit_mapping,
    )
