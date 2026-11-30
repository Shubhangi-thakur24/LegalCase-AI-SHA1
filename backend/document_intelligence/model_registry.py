"""Model registry for document intelligence."""

from dataclasses import dataclass
from typing import Any


@dataclass
class ModelInfo:
    name: str
    version: str
    type: str
    provider: str
    endpoint: str | None = None
    available: bool = True


class ModelRegistry:
    """Registry of available models."""

    def __init__(self):
        self._models = {}

    def register(self, model_info: ModelInfo):
        self._models[model_info.name] = model_info

    def get(self, name: str) -> ModelInfo | None:
        return self._models.get(name)

    def list_models(self) -> list[ModelInfo]:
        return list(self._models.values())
