"""Verify that cited sources are actually referenced in the LLM answer.

A retrieved passage must only be presented as a citation when the answer
explicitly references its source label and the passage passes structural
verification checks.
"""

from __future__ import annotations

import re
from typing import Any

_SOURCE_LABEL_RE = re.compile(r"\[S(\d+)\]")


class CitationVerifier:
    """Keep only retrieval results that the answer actually cites."""

    @classmethod
    def cited_source_indices(cls, answer: str) -> list[int]:
        """Return source indices referenced in the answer, in order of appearance."""

        if not isinstance(answer, str) or not answer.strip():
            return []

        seen: set[int] = set()
        indices: list[int] = []

        for match in _SOURCE_LABEL_RE.finditer(answer):
            index = int(match.group(1))
            if index < 1 or index in seen:
                continue
            seen.add(index)
            indices.append(index)

        return indices

    @classmethod
    def verify(
        cls,
        answer: str,
        results: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Return only results cited by the answer that pass verification.

        Each returned item carries a ``source_ref`` key matching the original
        ``[S<n>]`` label so the API can preserve the label the answer used.
        """

        if not isinstance(results, list):
            return []

        cited_indices = cls.cited_source_indices(answer)
        verified: list[dict[str, Any]] = []

        for index in cited_indices:
            if index > len(results):
                # The answer references a source label that was not provided.
                continue

            item = results[index - 1]
            if not isinstance(item, dict):
                continue

            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                continue

            verified_item = dict(item)
            verified_item["source_ref"] = f"S{index}"
            verified.append(verified_item)

        return verified
