

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Set

import logging

rag_logger = logging.getLogger("rag")

_TOKEN_RE = re.compile(r"\w+")


class KeywordSearch:

    K1 = 1.5
    B = 0.75

    def __init__(
        self,
        chunks: Optional[List[Dict[str, Any]]] = None,
        backend_retriever: Optional[Any] = None,
    ) -> None:
        self._chunks: Dict[str, Dict[str, Any]] = {}
        self._doc_freq: Dict[str, int] = {}
        self._doc_len: Dict[str, int] = {}
        self._total_len = 0
        self._backend = backend_retriever

        if chunks:
            self.index_chunks(chunks)

    def _tokenize(self, text: str) -> List[str]:
        return _TOKEN_RE.findall((text or "").lower())

    def _avgdl(self) -> float:
        if not self._doc_len:
            return 0.0
        return self._total_len / len(self._doc_len)

    def _retract(self, chunk: Dict[str, Any]) -> None:
        chunk_id = str(chunk.get("chunk_id", ""))
        self._total_len -= self._doc_len.pop(chunk_id, 0)

        for token in set(self._tokenize(str(chunk.get("text", "")))):
            remaining = self._doc_freq.get(token, 0) - 1
            if remaining <= 0:
                self._doc_freq.pop(token, None)
            else:
                self._doc_freq[token] = remaining

    def index_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """Add or replace chunks in the in-memory BM25 index."""
        indexed = 0

        for chunk in chunks:
            if not isinstance(chunk, dict):
                continue

            chunk_id = str(chunk.get("chunk_id", ""))
            text = chunk.get("text")

            if not chunk_id or not isinstance(text, str) or not text.strip():
                continue

            if chunk_id in self._chunks:
                self._retract(self._chunks[chunk_id])

            normalized = dict(chunk)
            normalized["chunk_id"] = chunk_id
            normalized["text"] = text.strip()

            tokens = self._tokenize(text)
            self._chunks[chunk_id] = normalized
            self._doc_len[chunk_id] = len(tokens)
            self._total_len += len(tokens)

            # Document frequency counts a term once per chunk.
            for token in set(tokens):
                self._doc_freq[token] = self._doc_freq.get(token, 0) + 1

            indexed += 1

        rag_logger.info(
            "Keyword chunks indexed",
            extra={"operation": "keyword_index", "count": indexed},
        )
        return indexed

    
    def remove_document(self, document_id: str) -> int:
        """Remove all indexed chunks belonging to a document."""
        target_document_id = str(document_id)

        chunk_ids = [
            chunk_id
            for chunk_id, chunk in self._chunks.items()
            if str(chunk.get("document_id", "")) == target_document_id
        ]

        for chunk_id in chunk_ids:
            chunk = self._chunks.pop(chunk_id)
            self._retract(chunk)

        if chunk_ids:
            rag_logger.info(
                "Keyword document chunks removed",
                extra={
                    "operation": "keyword_index_remove",
                    "document_id": target_document_id,
                    "count": len(chunk_ids),
                },
            )

        return len(chunk_ids)


    def _bm25(self, query_tokens: List[str], chunk_id: str) -> float:
        total_docs = len(self._doc_len)
        average_length = self._avgdl()

        if not total_docs or average_length <= 0:
            return 0.0

        chunk = self._chunks[chunk_id]
        tokens = self._tokenize(str(chunk.get("text", "")))

        frequencies: Dict[str, int] = {}
        for token in tokens:
            frequencies[token] = frequencies.get(token, 0) + 1

        length = self._doc_len.get(chunk_id, len(tokens))
        score = 0.0

        for token in set(query_tokens):
            df = self._doc_freq.get(token, 0)
            frequency = frequencies.get(token, 0)

            if df == 0 or frequency == 0:
                continue

            inverse_frequency = math.log(
                1 + (total_docs - df + 0.5) / (df + 0.5)
            )

            denominator = frequency + self.K1 * (
                1 - self.B + self.B * length / average_length
            )

            score += inverse_frequency * (
                frequency * (self.K1 + 1)
            ) / denominator

        return score

    @staticmethod
    def _matches_scope(
        chunk: Dict[str, Any],
        *,
        case_id: Optional[str],
        document_id: Optional[str],
        page: Optional[int],
        language: Optional[str],
        document_type: Optional[str],
        tenant_id: Optional[str],
        workspace_id: Optional[str],
        allowed_document_ids: Optional[Set[str]],
    ) -> bool:
        if case_id is not None and str(chunk.get("case_id", "")) != case_id:
            return False

        if document_id is not None:
            if str(chunk.get("document_id", "")) != document_id:
                return False

        if allowed_document_ids is not None:
            if str(chunk.get("document_id", "")) not in allowed_document_ids:
                return False

        if page is not None and chunk.get("page_number") != page:
            return False

        if language is not None and chunk.get("language") != language:
            return False

        if tenant_id is not None:
            if str(chunk.get("tenant_id", "")) != tenant_id:
                return False

        if workspace_id is not None:
            if str(chunk.get("workspace_id", "")) != workspace_id:
                return False

        if document_type is not None:
            actual_type = chunk.get("document_type")
            metadata = chunk.get("metadata") or {}
            if actual_type is None and isinstance(metadata, dict):
                actual_type = metadata.get("document_type")
            if actual_type != document_type:
                return False

        return True

    def search(
        self,
        query: str,
        case_id: Optional[str] = None,
        document_id: Optional[str] = None,
        page: Optional[int] = None,
        language: Optional[str] = None,
        document_type: Optional[str] = None,
        tenant_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        top_k: int = 5,
        allowed_document_ids: Optional[Set[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Return BM25-ranked chunks matching all supplied scope filters."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        if allowed_document_ids is not None and not allowed_document_ids:
            return []

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        scored: List[tuple[float, Dict[str, Any]]] = []

        for chunk_id, chunk in self._chunks.items():
            if not self._matches_scope(
                chunk,
                case_id=case_id,
                document_id=document_id,
                page=page,
                language=language,
                document_type=document_type,
                tenant_id=tenant_id,
                workspace_id=workspace_id,
                allowed_document_ids=allowed_document_ids,
            ):
                continue

            score = self._bm25(query_tokens, chunk_id)
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda pair: pair[0], reverse=True)

        results: List[Dict[str, Any]] = []
        for rank, (score, chunk) in enumerate(scored[:top_k], start=1):
            results.append(
                {
                    **chunk,
                    "score": round(score, 4),
                    "rank": rank,
                    "page_number": chunk.get("page_number", 1),
                    "paragraph_index": chunk.get("paragraph_index"),
                }
            )

        return results
