from __future__ import annotations
import hashlib
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_RENDER_DPI = 96


@dataclass
class ColPaliPageEmbedding:
    document_id: str
    page_number: int
    page_image_hash: str
    model_id: str
    embedding_version: str
    vectors: list[list[float]]  # multi-vector patch embeddings
    render_dpi: int
    preprocessing_config: dict = None
    persisted: bool = False
    warnings: list[str] = None
    errors: list[str] = None

    def __post_init__(self):
        if self.preprocessing_config is None:
            self.preprocessing_config = {}
        if self.warnings is None:
            self.warnings = []
        if self.errors is None:
            self.errors = []


class ColPaliModel:
    """Lazy ColPali visual embedding model.

    Available only when colpali_enabled is true and a local checkpoint is
    present. Otherwise all calls return a disabled result with an explicit
    error. Never reports successful embedding generation if inference or
    persistence failed.
    """

    def __init__(self, settings: Any | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = bool(getattr(self.settings, "colpali_enabled", False))
        self.model_id = getattr(self.settings, "colpali_model_id", None)
        self.cache_dir = getattr(self.settings, "colpali_cache_dir", None)
        self.render_dpi = int(getattr(self.settings, "colpali_render_dpi", DEFAULT_RENDER_DPI))
        self._processor = None
        self._model = None
        self._loaded = False
        self.embedding_version = "colpali-v1"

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
            logger.info("ColPali disabled: no local checkpoint found.")
            return False
        try:
            import transformers
            self._processor = transformers.AutoProcessor.from_pretrained(str(path), local_files_only=True)
            self._model = transformers.AutoModel.from_pretrained(str(path), local_files_only=True)
            self._model.eval()
            self._loaded = True
            logger.info("ColPali loaded from %s", path)
            return True
        except Exception as exc:
            logger.exception("ColPali could not be loaded from %s", path)
            self._loaded = True
            self._model = None
            return False

    def embed_page(
        self,
        *,
        document_id: str,
        page_number: int,
        page_image_bytes: bytes,
        render_dpi: int | None = None,
    ) -> ColPaliPageEmbedding:
        dpi = render_dpi or self.render_dpi
        page_image_hash = hashlib.sha256(page_image_bytes).hexdigest()

        if not self.is_available():
            return ColPaliPageEmbedding(
                document_id=document_id,
                page_number=page_number,
                page_image_hash=page_image_hash,
                model_id=self.model_id or "unavailable",
                embedding_version=self.embedding_version,
                vectors=[],
                render_dpi=dpi,
                preprocessing_config={"dpi": dpi, "colorspace": "grayscale"},
                errors=["ColPali is not available."],
            )

        assert self._processor is not None and self._model is not None

        try:
            import io
            import torch
            from PIL import Image

            image = Image.open(io.BytesIO(page_image_bytes)).convert("RGB")
            inputs = self._processor(images=image, return_tensors="pt")
            with torch.no_grad():
                outputs = self._model(**inputs)
            patch_embeddings = outputs.last_hidden_state[0]
            vectors = patch_embeddings.float().tolist()
            return ColPaliPageEmbedding(
                document_id=document_id,
                page_number=page_number,
                page_image_hash=page_image_hash,
                model_id=self.model_id or "colpali",
                embedding_version=self.embedding_version,
                vectors=vectors,
                render_dpi=dpi,
                preprocessing_config={"dpi": dpi, "colorspace": "grayscale"},
            )
        except Exception as exc:
            logger.exception("ColPali embedding failed for page %s", page_number)
            return ColPaliPageEmbedding(
                document_id=document_id,
                page_number=page_number,
                page_image_hash=page_image_hash,
                model_id=self.model_id or "colpali",
                embedding_version=self.embedding_version,
                vectors=[],
                render_dpi=dpi,
                preprocessing_config={"dpi": dpi, "colorspace": "grayscale"},
                errors=[f"ColPali inference failed: {exc}"],
            )

    def to_storage_dict(self, embedding: ColPaliPageEmbedding) -> dict[str, Any]:
        return {
            "document_id": embedding.document_id,
            "page_number": embedding.page_number,
            "page_image_hash": embedding.page_image_hash,
            "model_id": embedding.model_id,
            "embedding_version": embedding.embedding_version,
            "render_dpi": embedding.render_dpi,
            "preprocessing_config": embedding.preprocessing_config,
            "persisted": embedding.persisted,
            "warnings": embedding.warnings,
            "errors": embedding.errors,
            # Multi-vector representation is kept as-is; never flattened
            # into a single vector unless the retrieval design calls for it.
            "vector_count": len(embedding.vectors),
            "vector_dim": len(embedding.vectors[0]) if embedding.vectors else 0,
        }


__all__ = ["ColPaliModel", "ColPaliPageEmbedding"]

