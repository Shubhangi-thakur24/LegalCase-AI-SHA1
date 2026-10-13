
"""Load and validate the legal NER configuration."""

import json
from pathlib import Path

from pydantic import ValidationError

from backend.ml.ner.configs.config_schema import NERConfig


DEFAULT_CONFIG_PATH = Path(__file__).with_name("ner.json")


def load_ner_config(
    path: str | Path | None = None,
) -> NERConfig:
    """Load NER configuration from JSON and validate its schema.

    Args:
        path: Optional custom configuration path. Defaults to ner.json
              located beside this module.

    Returns:
        A validated NERConfig instance.

    Raises:
        FileNotFoundError: The configuration file does not exist.
        ValueError: The file contains invalid JSON.
        ValidationError: The JSON does not match the NER schema.
    """
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH

    try:
        with config_path.open("r", encoding="utf-8") as config_file:
            raw_config = json.load(config_file)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"NER configuration file not found: {config_path}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in NER configuration {config_path}: "
            f"line {exc.lineno}, column {exc.colno}"
        ) from exc

    if not isinstance(raw_config, dict):
        raise ValueError("NER configuration root must be a JSON object")

    return NERConfig.model_validate(raw_config)
