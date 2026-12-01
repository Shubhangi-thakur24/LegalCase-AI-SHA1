"""Legal evidence reranker using lexical relevance, citation alignment, and diversity."""

from __future__ import annotations

import math
import re
from typing import Any

_TOKEN_RE = re.compile(r"\w+")
_LEGAL_TERM_RE = re.compile(r"\b(\d+[a-z]?|bns|bnss|ipc|crpc|bsa|iea|art(?:icle)?|sec(?:tion)?|fir)\b", re.IGNORECASE)


class Reranker:
    """Rerank retrieved evidence candidates using multi-signal legal scoring."""

    def __init__(self, weights: dict[str, float] | None = None) -> None:
        self.weights = weights or {
            "base_score": 0.40,
            "term_overlap": 0.35,
            "legal_entity_boost": 0.25,
        }

    def _tokenize(self, text: str) -> list[str]:
        return _TOKEN_RE.findall((text or "").lower())

    def _compute_relevance(self, query: str, text: str, base_score: float) -> float:
        if not query or not text:
            return float(base_score)

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return float(base_score)

        text_tokens = set(self._tokenize(text))
        matched = sum(1 for token in query_tokens if token in text_tokens)
        overlap = matched / len(query_tokens)

        # Boost exact legal terms (sections, statutes, codes)
        legal_terms = set(_LEGAL_TERM_RE.findall(query.lower()))
        legal_boost = 0.0
        if legal_terms:
            legal_matches = sum(1 for term in legal_terms if term in text_tokens)
            legal_boost = legal_matches / len(legal_terms)

        normalized_base = min(1.0, max(0.0, float(base_score)))
        final_score = (
            self.weights["base_score"] * normalized_base
            + self.weights["term_overlap"] * overlap
            + self.weights["legal_entity_boost"] * legal_boost
        )
        return round(final_score, 4)

    def rerank(
        self,
        evidence: list[dict[str, Any]],
        top_k: int = 5,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        """Rerank evidence candidates and return the top-K most relevant, non-duplicate items."""
        if not evidence:
            return []

        if top_k < 1:
            return []

        scored_candidates: list[dict[str, Any]] = []
        seen_texts: set[str] = set()

        for item in evidence:
            if not isinstance(item, dict):
                continue

            text = (item.get("text") or item.get("source_text") or "").strip()
            if not text:
                continue

            # Deduplicate near-identical snippets
            norm_key = " ".join(text.lower().split()[:30])
            if norm_key in seen_texts:
                continue
            seen_texts.add(norm_key)

            base_score = float(item.get("score") or item.get("fusion_score") or 0.5)
            rerank_score = self._compute_relevance(query or "", text, base_score) if query else base_score

            candidate = dict(item)
            candidate["rerank_score"] = rerank_score
            scored_candidates.append(candidate)

        # Sort descending by rerank_score, breaking ties with original rank/score
        scored_candidates.sort(
            key=lambda c: (c.get("rerank_score", 0.0), c.get("score", 0.0)),
            reverse=True,
        )

        final_evidence: list[dict[str, Any]] = []
        for rank, item in enumerate(scored_candidates[:top_k], start=1):
            item["rank"] = rank
            final_evidence.append(item)

        return final_evidence
