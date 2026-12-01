
"""Dependencies for accessing validated NER configuration."""

from functools import lru_cache

from backend.ml.ner.configs.config_loader import load_ner_config
from backend.ml.ner.configs.config_schema import NERConfig


@lru_cache(maxsize=1)
def get_ner_config() -> NERConfig:
    """Return the validated NER configuration.

    The configuration is loaded once per process and cached.
    """
    return load_ner_config()
