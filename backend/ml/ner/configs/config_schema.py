
"""Pydantic schemas for validating the legal NER configuration."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictConfigModel(BaseModel):
    """Base schema that rejects unexpected configuration fields."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelConfig(StrictConfigModel):
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    base_model: str = Field(min_length=1)
    artifact_format: Literal["huggingface_token_classification"]
    model_source: Literal["remote", "local"]
    model_id: str | None = None
    load_weights_locally: bool


class LanguageConfig(StrictConfigModel):
    supported: list[str] = Field(min_length=1)
    default: str | None = None
    notes: str = ""

    @model_validator(mode="after")
    def validate_languages(self):
        if any(not language.strip() for language in self.supported):
            raise ValueError("Supported languages must not be empty")

        if len(set(self.supported)) != len(self.supported):
            raise ValueError("Supported languages must be unique")

        if self.default is not None and self.default not in self.supported:
            raise ValueError("Default language must be supported")

        return self


class LabelConfig(StrictConfigModel):
    scheme: Literal["BIO"]
    application_labels: list[str] = Field(min_length=1)
    dataset_label_mapping: dict[str, str]
    require_explicit_mapping: bool

    @model_validator(mode="after")
    def validate_labels(self):
        if any(not label.strip() for label in self.application_labels):
            raise ValueError("Application labels must not be empty")

        if len(set(self.application_labels)) != len(self.application_labels):
            raise ValueError("Application labels must be unique")

        if any(
            not source.strip() or not target.strip()
            for source, target in self.dataset_label_mapping.items()
        ):
            raise ValueError("Dataset label mappings must not be empty")

        if any(
            target not in self.application_labels
            for target in self.dataset_label_mapping.values()
        ):
            raise ValueError(
                "Mapped labels must exist in application_labels"
            )

        if self.require_explicit_mapping and not self.dataset_label_mapping:
            # An empty mapping is permitted before the dataset is inspected.
            return self

        return self


class TokenizationConfig(StrictConfigModel):
    truncation: bool
    max_length: int = Field(gt=0, le=8192)
    stride: int = Field(ge=0)
    return_offsets_mapping: bool

    @model_validator(mode="after")
    def validate_stride(self):
        if self.stride >= self.max_length:
            raise ValueError("stride must be smaller than max_length")
        return self


class InferenceConfig(StrictConfigModel):
    environment_variable: str = Field(min_length=1)
    timeout_seconds: float = Field(gt=0, le=300)
    max_input_characters: int = Field(gt=0, le=1_000_000)
    return_confidence: bool
    return_character_offsets: bool
    preserve_original_text: bool


class ReviewConfig(StrictConfigModel):
    enabled: bool
    low_confidence_threshold: float | None = Field(
        default=None, ge=0.0, le=1.0
    )
    threshold_requires_validation: bool


class TrainingConfig(StrictConfigModel):
    environment: Literal["google_colab"]
    local_training_enabled: bool
    save_tokenizer: bool
    save_label_mapping: bool
    save_model_metadata: bool


class EvaluationConfig(StrictConfigModel):
    primary_metric: Literal["entity_level_f1"]
    additional_metrics: list[str]
    report_per_label_metrics: bool


class NERConfig(StrictConfigModel):
    schema_version: str = Field(min_length=1)
    task: Literal["named_entity_recognition"]
    model: ModelConfig
    languages: LanguageConfig
    labels: LabelConfig
    tokenization: TokenizationConfig
    inference: InferenceConfig
    review: ReviewConfig
    training: TrainingConfig
    evaluation: EvaluationConfig

    @model_validator(mode="after")
    def validate_model_source(self):
        if self.model.model_source == "remote":
            if self.model.load_weights_locally:
                raise ValueError(
                    "Remote model source cannot enable local weight loading"
                )
        elif not self.model.model_id:
            raise ValueError(
                "model_id is required when model_source is local"
            )

        if self.inference.environment_variable != "NER_INFERENCE_URL":
            raise ValueError(
                "inference.environment_variable must be NER_INFERENCE_URL"
            )

        return self
