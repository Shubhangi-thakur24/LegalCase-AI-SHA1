
from backend.ml.ner.configs.dependencies import get_ner_config
from backend.ml.ner.configs.config_schema import NERConfig


def test_get_ner_config_returns_validated_config():
    get_ner_config.cache_clear()

    config = get_ner_config()

    assert isinstance(config, NERConfig)
    assert config.task == "named_entity_recognition"
    assert config.model.base_model == "xlm-roberta-base"


def test_get_ner_config_is_cached():
    get_ner_config.cache_clear()

    first = get_ner_config()
    second = get_ner_config()

    assert first is second

    get_ner_config.cache_clear()
