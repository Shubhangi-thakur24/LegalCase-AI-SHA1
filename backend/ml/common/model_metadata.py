
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelMetadata:
    task: str
    model_name: str
    model_version: str
    base_model: str
    artifact_format: str
    labels: tuple[str, ...] = ()
    languages: tuple[str, ...] = ("en", "hi", "hinglish")
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        required_fields = {
            "task": self.task,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "base_model": self.base_model,
            "artifact_format": self.artifact_format,
            "schema_version": self.schema_version,
        }

        for field_name, value in required_fields.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{field_name} must not be empty"
                )

        self._validate_string_tuple("labels", self.labels)
        self._validate_string_tuple("languages", self.languages)

        if len(set(self.labels)) != len(self.labels):
            raise ValueError("Model labels must be unique")

        if any(not label.strip() for label in self.labels):
            raise ValueError("Model labels must not be empty")

        if len(set(self.languages)) != len(self.languages):
            raise ValueError("Model languages must be unique")

        if any(not language.strip() for language in self.languages):
            raise ValueError("Model languages must not be empty")

    
    @staticmethod
    def _validate_string_tuple(
        field_name: str,
        value: tuple[str, ...],
    ) -> None:
        if not isinstance(value, tuple):
            raise ValueError(
                f"{field_name} must be a tuple of strings"
            )

        if any(not isinstance(item, str) for item in value):
            raise ValueError(
                f"{field_name} must contain only strings"
            )

        if any(not item.strip() for item in value):
            raise ValueError(f"{field_name} must not be empty")
