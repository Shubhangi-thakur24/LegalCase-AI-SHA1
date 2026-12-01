"""Optional LayoutLMv3 integration.

LayoutLMv3 is an optional complementary model for token-level classification
and layout-aware entity detection. It is disabled by default and loads its
weights lazily only when a local checkpoint is present at the configured
cache path. No weights are downloaded automatically. Hindi legal NER is not
claimed to be reliable without evaluation.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.core.config import get_settings
from backend.document_intelligence.canonical_schema import Block, Language

logger = logging.getLogger(__name__)

LABEL_O = "O"


@dataclass
class LayoutLMv3Result:
    document_id: str
    page_number: int
    tokens: list[str]
    labels: list[str]
    boxes: list[list[float]]
    model_id: str
    provider: str = "layoutlmv3_local"
    needs_review: bool = True
    warnings: list[str] = None
    errors: list[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.errors is None:
            self.errors = []


class LayoutLMv3Model:
    """Lazy LayoutLMv3 token classifier.

    Available only when layoutlmv3_enabled is true and a local checkpoint
    directory exists at layoutlmv3_cache_dir or layoutlmv3_model_id points
    to an existing directory. Otherwise reports not available.
    """

    def __init__(self, settings: Any | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = bool(getattr(self.settings, "layoutlmv3_enabled", False))
        self.model_id = getattr(self.settings, "layoutlmv3_model_id", None)
        self.cache_dir = getattr(self.settings, "layoutlmv3_cache_dir", None)
        self.max_tokens = int(getattr(self.settings, "layoutlmv3_max_tokens", 512))
        self._processor = None
        self._model = None
        self._tokenizer = None
        self._loaded = False
        self._device = "cpu"

    def _resolve_path(self) -> Path | None:
        candidates = []
        if self.cache_dir:
            candidates.append(Path(self.cache_dir))
        if self.model_id:
            candidates.append(Path(self.model_id))
        for candidate in candidates:
            if candidate.is_dir():
                return candidate
        return None

    def is_available(self) -> bool:
        if not self.enabled:
            return False
        if self._loaded:
            return self._model is not None
        path = self._resolve_path()
        if path is None:
            logger.info("LayoutLMv3 disabled: no local checkpoint found.")
            return False
        try:
            import transformers
            self._processor = transformers.AutoProcessor.from_pretrained(str(path), local_files_only=True)
            self._model = transformers.AutoModelForTokenClassification.from_pretrained(str(path), local_files_only=True)
            self._model.eval()
            self._loaded = True
            logger.info("LayoutLMv3 loaded from %s", path)
            return True
        except Exception as exc:
            logger.exception("LayoutLMv3 could not be loaded from %s", path)
            self._loaded = True
            self._model = None
            return False

    def classify_tokens(
        self,
        *,
        document_id: str,
        page_number: int,
        words: list[str],
        boxes: list[list[float]],
    ) -> LayoutLMv3Result:
        if not self.is_available():
            return LayoutLMv3Result(
                document_id=document_id,
                page_number=page_number,
                tokens=[],
                labels=[],
                boxes=[],
                model_id=self.model_id or "unavailable",
                errors=["LayoutLMv3 is not available."],
            )
        assert self._processor is not None and self._model is not None

        try:
            import torch
            inputs = self._processor(
                words,
                boxes=boxes,
                truncation=True,
                max_length=self.max_tokens,
                return_tensors="pt",
            )
            with torch.no_grad():
                outputs = self._model(**inputs)
            logits = outputs.logits[0]
            predicted_ids = logits.argmax(dim=-1)
            id2label = self._model.config.id2label
            labels = [id2label.get(int(i), LABEL_O) for i in predicted_ids.tolist()]
            tokens = inputs.get("input_ids", [])
            return LayoutLMv3Result(
                document_id=document_id,
                page_number=page_number,
                tokens=words,
                labels=labels,
                boxes=boxes,
                model_id=self.model_id or "layoutlmv3",
            )
        except Exception as exc:
            logger.exception("LayoutLMv3 inference failed")
            return LayoutLMv3Result(
                document_id=document_id,
                page_number=page_number,
                tokens=words,
                labels=[],
                boxes=boxes,
                model_id=self.model_id or "layoutlmv3",
                errors=[f"LayoutLMv3 inference failed: {exc}"],
                needs_review=True,
            )

    def block_labels(
        self,
        *,
        document_id: str,
        page_number: int,
        blocks: list[Block],
    ) -> list[LayoutLMv3Result]:
        results: list[LayoutLMv3Result] = []
        for block in blocks:
            if block.bbox is None:
                continue
            words = block.text_original.split()
            if not words:
                continue
            box = block.bbox
            box_list = [[box.x0, box.y0, box.x1, box.y1] for _ in words]
            results.append(
                self.classify_tokens(
                    document_id=document_id,
                    page_number=page_number,
                    words=words,
                    boxes=box_list,
                )
            )
        return results


__all__ = ["LayoutLMv3Model", "LayoutLMv3Result", "LABEL_O"]

