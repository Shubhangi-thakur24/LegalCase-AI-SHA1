"""Multilingual embedding service for LegalCase AI."""

from __future__ import annotations

import os
from typing import Optional

# Transformers checks this during import; set it before importing the library.
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer


class EmbeddingService:
    """Generate normalized dense embeddings for legal documents and queries."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        max_length: int = 8192,
        batch_size: int = 16,
        query_instruction: Optional[str] = None,
        device: Optional[str] = None,
    ) -> None:
        if max_length < 1:
            raise ValueError("max_length must be positive.")
        if batch_size < 1:
            raise ValueError("batch_size must be positive.")

        self._model_name = (
            model_name
            or os.getenv("EMBEDDING_MODEL")
            or "intfloat/multilingual-e5-small"
        )
        self._is_e5 = "multilingual-e5" in self._model_name.lower()
        self.max_length = max_length
        self.batch_size = batch_size
        self.query_instruction = (
            query_instruction
            if query_instruction is not None
            else os.getenv("EMBEDDING_QUERY_INSTRUCTION", "")
        )

        configured_device = device or os.getenv("EMBEDDING_DEVICE")
        if configured_device:
            self.device = torch.device(configured_device)
        else:
            self.device = torch.device(
                "cuda" if torch.cuda.is_available() else "cpu"
            )

        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self._model_name, local_files_only=True)
            self.model = AutoModel.from_pretrained(self._model_name, local_files_only=True)
        except OSError:
            self.tokenizer = AutoTokenizer.from_pretrained(self._model_name)
            self.model = AutoModel.from_pretrained(self._model_name)
        self.model.to(self.device)
        self.model.eval()

        self._dimension = int(self.model.config.hidden_size)
        if self._is_e5:
            self.max_length = min(
                max_length,
                int(getattr(self.model.config, "max_position_embeddings", 512)),
                int(getattr(self.tokenizer, "model_max_length", 512)),
            )

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return self._dimension

    @property
    def model_name(self) -> str:
        """Return the configured model identifier."""
        return self._model_name

    def _validate_text(self, text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Text must be a non-empty string.")
        return text.strip()

    def _format_text(self, text: str, is_query: bool) -> str:
        if self._is_e5:
            prefix = "query: " if is_query else "passage: "
            if text.lower().startswith(prefix):
                return text
            instruction = self.query_instruction if is_query else ""
            return f"{prefix}{instruction}{text}"
        if is_query and self.query_instruction:
            return f"{self.query_instruction}{text}"
        return text

    def _encode_batch(
        self,
        texts: list[str],
        *,
        is_query: bool,
    ) -> list[list[float]]:
        if not texts:
            return []

        formatted_texts = [
            self._format_text(self._validate_text(text), is_query)
            for text in texts
        ]

        embeddings: list[list[float]] = []

        self.model.eval()
        with torch.inference_mode():
            for start in range(0, len(formatted_texts), self.batch_size):
                batch = formatted_texts[
                    start : start + self.batch_size
                ]

                inputs = self.tokenizer(
                    batch,
                    padding=True,
                    truncation=True,
                    max_length=self.max_length,
                    return_tensors="pt",
                ).to(self.device)

                outputs = self.model(**inputs)

                if self._is_e5:
                    mask = inputs["attention_mask"].unsqueeze(-1)
                    pooled = (outputs.last_hidden_state * mask).sum(dim=1)
                    pooled = pooled / mask.sum(dim=1).clamp(min=1)
                else:
                    pooled = outputs.last_hidden_state[:, 0]
                normalized = F.normalize(pooled, p=2, dim=1)

                embeddings.extend(normalized.cpu().tolist())

        return embeddings

    def embed(
        self,
        texts: list[str],
        is_query: bool = False,
    ) -> list[list[float]]:
        """Embed a batch of texts."""
        if not isinstance(texts, list):
            raise TypeError("texts must be a list of strings.")

        return self._encode_batch(texts, is_query=is_query)

    def embed_single(
        self,
        text: str,
        is_query: bool = False,
    ) -> list[float]:
        """Embed one document or search query."""
        validated_text = self._validate_text(text)
        return self._encode_batch(
            [validated_text],
            is_query=is_query,
        )[0]

    def embed_text(self, text: str) -> list[float]:
        """Embed a single document chunk."""
        return self.embed_single(text, is_query=False)

    def embed_query(self, query: str) -> list[float]:
        """Embed a search query."""
        return self.embed_single(query, is_query=True)

    def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Embed document chunks in batches."""
        return self.embed(texts, is_query=False)

    def embed_texts(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Compatibility alias for document embedding."""
        return self.embed_documents(texts)

