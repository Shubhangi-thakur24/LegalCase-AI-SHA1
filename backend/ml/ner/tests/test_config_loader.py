
import json

import pytest
from pydantic import ValidationError

from backend.ml.ner.configs.config_loader import load_ner_config
from backend.ml.ner.configs.config_schema import NERConfig


def test_default_config_loads_successfully():
    config = load_ner_config()

    assert config.task == "named_entity_recognition"
    assert config.model.base_model == "xlm-roberta-base"
    assert config.inference.environment_variable == "NER_INFERENCE_URL"
    assert config.labels.scheme == "BIO"


def test_config_rejects_unknown_fields(tmp_path):
    config = load_ner_config().model_dump()
    config["unexpected_setting"] = True

    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_ner_config(path)


def test_config_rejects_invalid_stride(tmp_path):
    config = load_ner_config().model_dump()
    config["tokenization"]["stride"] = config["tokenization"]["max_length"]

    path = tmp_path / "invalid_stride.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_ner_config(path)


def test_config_rejects_invalid_label_mapping(tmp_path):
    config = load_ner_config().model_dump()
    config["labels"]["dataset_label_mapping"] = {
        "COURT": "UNKNOWN_LABEL"
    }

    path = tmp_path / "invalid_mapping.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_ner_config(path)


def test_missing_config_file_raises_error(tmp_path):
    missing_path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError, match="not found"):
        load_ner_config(missing_path)


def test_malformed_json_raises_error(tmp_path):
    path = tmp_path / "malformed.json"
    path.write_text('{"task": ', encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid JSON"):
        load_ner_config(path)


def test_config_schema_rejects_local_model_without_id(tmp_path):
    config = load_ner_config().model_dump()
    config["model"]["model_source"] = "local"
    config["model"]["model_id"] = None

    path = tmp_path / "invalid_model.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_ner_config(path)


def test_loaded_config_is_a_validated_model():
    config = load_ner_config()

    assert isinstance(config, NERConfig)
    assert config.training.local_training_enabled is False
    assert config.model.load_weights_locally is False
