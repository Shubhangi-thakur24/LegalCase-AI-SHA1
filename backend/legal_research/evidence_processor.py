"""Evidence processor for deduplication."""

from typing import Any


class EvidenceProcessor:
    def process(self, evidence: list[dict]) -> list[dict]:
        seen_ids = set()
        seen_texts = set()
        processed = []
        for item in evidence:
            chunk_id = item.get("chunk_id")
            if chunk_id and chunk_id in seen_ids:
                continue
            text = (item.get("text") or item.get("source_text") or "").strip().lower()
            if text and text in seen_texts:
                continue
            if chunk_id:
                seen_ids.add(chunk_id)
            if text:
                seen_texts.add(text)
            processed.append(item)
        return processed
