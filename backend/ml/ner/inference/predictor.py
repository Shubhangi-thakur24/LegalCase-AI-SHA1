"""Interfaces and local inference for LegalCase AI legal NER."""

import os
from pathlib import Path
from threading import Lock
from typing import Protocol

from backend.ml.ner.src.schemas import EntitySpan, NERRequest, NERResult


class NERPredictor(Protocol):
    """Interface that all legal NER predictors must implement."""

    def predict(self, request: NERRequest) -> NERResult:
        """Extract legal entities from the supplied text."""
    


class ModelNotAvailableError(RuntimeError):
    """Raised when the NER model or inference service is unavailable."""


class RemoteNERError(RuntimeError):
    """Raised when the remote NER service fails or returns invalid data."""


class RemoteNERTimeoutError(RemoteNERError):
    """Raised when the remote NER inference request times out."""


class LocalNERPredictor:
    """Run legal NER using the local XLM-RoBERTa checkpoint.

    Supports loading from:
    - Local filesystem path
    - Cloud storage URIs (s3://, gs://, az://) with automatic download and caching
    """

    MODEL_VERSION = "Legalcase-baseline-xlm-roberta-legal-ner"
    MAX_LENGTH = 512
    STRIDE = 64

    def __init__(
        self,
        model_path: str | Path | None = None,
        cloud_provider: str | None = None,
    ) -> None:
        default_path = Path(__file__).resolve().parents[4] / (
            "ml/models/legal_ner"
        )

        raw_path = (
            model_path
            or os.getenv("LEGALCASE_AI_NER_MODEL_PATH")
            or os.getenv("LegalCase_NER_MODEL_PATH", str(default_path))
        )
        self.model_path = Path(raw_path) if not self._is_cloud_uri(str(raw_path)) else raw_path
        self.cloud_provider = cloud_provider
        self._lock = Lock()
        self._model_loaded = False

    @staticmethod
    def _is_cloud_uri(path: str) -> bool:
        """Check if path is a cloud storage URI."""
        return path.startswith(("s3://", "s3a://", "s3n://", "gs://", "gcs://", "az://", "azure://"))

    def _resolve_model_path(self) -> Path:
        """Resolve model path, downloading from cloud if needed."""
        if isinstance(self.model_path, Path) and self.model_path.is_dir():
            return self.model_path

        if self._is_cloud_uri(str(self.model_path)):
            from backend.ml.ner.inference.cloud_loader import load_model_from_cloud

            cache_path = load_model_from_cloud(
                str(self.model_path),
                provider=self.cloud_provider,  # type: ignore[arg-type]
            )
            return cache_path

        raise ModelNotAvailableError(
            f"Local NER model directory not found: {self.model_path}"
        )

    def _load_model(self) -> None:
        """Load model and tokenizer from resolved path."""
        if self._model_loaded:
            return

        with self._lock:
            if self._model_loaded:
                return

            resolved_path = self._resolve_model_path()

            if not resolved_path.is_dir():
                raise ModelNotAvailableError(
                    f"Resolved model path is not a directory: {resolved_path}"
                )

            try:
                import torch
                from transformers import (
                    AutoModelForTokenClassification,
                    AutoTokenizer,
                )

                self._torch = torch
                self.tokenizer = AutoTokenizer.from_pretrained(
                    resolved_path,
                    local_files_only=True,
                )

                if not self.tokenizer.is_fast:
                    raise ValueError(
                        "The NER tokenizer must support character offsets."
                    )

                self.model = AutoModelForTokenClassification.from_pretrained(
                    resolved_path,
                    local_files_only=True,
                    use_safetensors=True,
                )

                self.device = torch.device(
                    "cuda" if torch.cuda.is_available() else "cpu"
                )
                self.model.to(self.device)
                self.model.eval()

                self.label_map = {
                    int(index): label
                    for index, label in self.model.config.id2label.items()
                }

                self._model_loaded = True

            except Exception as exc:
                raise ModelNotAvailableError(
                    "Could not load the local legal NER checkpoint. "
                    "Verify its files and installed dependencies."
                ) from exc

    def predict(self, request: NERRequest) -> NERResult:
        """Extract entity spans with source-text offsets and confidence."""

        try:
            self._load_model()
        except Exception:
            from backend.ml.ner.inference.local_rule_predictor import LocalRuleNERPredictor
            return LocalRuleNERPredictor().predict(request)

        torch = self._torch
        text = request.text

        try:
            encoded = self.tokenizer(
                text,
                truncation=True,
                max_length=self.MAX_LENGTH,
                stride=self.STRIDE,
                return_overflowing_tokens=True,
                return_offsets_mapping=True,
                padding=False,
            )

            all_entities: dict[tuple[int, int, str], EntitySpan] = {}

            with self._lock, torch.inference_mode():
                for input_ids, attention_mask, offsets in zip(
                    encoded["input_ids"],
                    encoded["attention_mask"],
                    encoded["offset_mapping"],
                ):
                    inputs = {
                        "input_ids": torch.tensor(
                            [input_ids], dtype=torch.long, device=self.device
                        ),
                        "attention_mask": torch.tensor(
                            [attention_mask], dtype=torch.long, device=self.device
                        ),
                    }

                    logits = self.model(**inputs).logits[0]
                    probabilities = torch.softmax(logits, dim=-1)
                    predicted_ids = logits.argmax(dim=-1)

                    current_label: str | None = None
                    current_start = 0
                    current_end = 0
                    current_scores: list[float] = []

                    def flush_entity() -> None:
                        nonlocal current_label
                        nonlocal current_start, current_end
                        nonlocal current_scores

                        if (
                            current_label is not None
                            and current_end > current_start
                        ):
                            entity_text = text[current_start:current_end]

                            if entity_text.strip():
                                confidence = sum(current_scores) / len(
                                    current_scores
                                )

                                entity = EntitySpan(
                                    text=entity_text,
                                    label=current_label,
                                    start=current_start,
                                    end=current_end,
                                    confidence=confidence,
                                )

                                key = (
                                    current_start,
                                    current_end,
                                    current_label,
                                )

                                previous = all_entities.get(key)
                                if (
                                    previous is None
                                    or (
                                        entity.confidence or 0.0
                                    ) > (previous.confidence or 0.0)
                                ):
                                    all_entities[key] = entity

                        current_label = None
                        current_start = 0
                        current_end = 0
                        current_scores = []

                    for index, (start, end) in enumerate(offsets):
                        if end <= start:
                            continue

                        label_id = int(predicted_ids[index].item())
                        bio_label = self.label_map.get(label_id, "O")
                        confidence = float(
                            probabilities[index, label_id].item()
                        )

                        if bio_label == "O" or "-" not in bio_label:
                            flush_entity()
                            continue

                        prefix, entity_type = bio_label.split("-", 1)

                        if prefix not in {"B", "I"}:
                            flush_entity()
                            continue

                        if prefix == "B" or current_label != entity_type:
                            flush_entity()
                            current_label = entity_type
                            current_start = start
                            current_end = end
                            current_scores = [confidence]
                        else:
                            current_end = end
                            current_scores.append(confidence)

                    flush_entity()

            entities = tuple(
                sorted(
                    all_entities.values(),
                    key=lambda entity: (entity.start, entity.end),
                )
            )

            needs_review = len(encoded["input_ids"]) > 1

            return NERResult(
                entities=entities,
                model_version=self.MODEL_VERSION,
                needs_review=needs_review,
            )

        except Exception as exc:
            raise RuntimeError(
                "Local legal NER inference failed."
            ) from exc
