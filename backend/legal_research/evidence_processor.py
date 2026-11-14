"""Evidence processor for deduplication."""

from typing import Any


class EvidenceProcessor:
    def process(self, evidence: list[dict]) -> list[dict]:
        seen = set()
        processed = []
        for item in evidence:
            chunk_id = item.get("chunk_id")
            if chunk_id and chunk_id in seen:
                continue
            if chunk_id:
                seen.add(chunk_id)
            processed.append(item)
        return processed
