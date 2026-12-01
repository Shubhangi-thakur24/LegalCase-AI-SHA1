"""Evidence fusion: combines local RAG, graph, and live web results.

Preserves source IDs, URLs, titles, section numbers, court metadata,
passage boundaries, retrieval timestamps, and verification status.
Deduplicates by URL or chunk_id. Retains conflicting evidence rather than
silently choosing one source.
"""

from __future__ import annotations

from typing import Any


def fuse_results(
    *,
    local_passages: list[dict[str, Any]],
    web_results: list[dict[str, Any]],
    graph_entities: list[dict[str, Any]] | None = None,
    top_k: int = 20,
) -> dict[str, Any]:
    """Merge retrieval results into a single fused evidence set.

    Returns a dict with:
      - items: deduplicated, ranked evidence items with provenance
      - duplicates_removed: count
      - conflicts: list of conflicting evidence pairs
      - source_counts: per-source result counts
    """

    items: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    duplicates_removed = 0
    source_counts: dict[str, int] = {}

    def _add(
        item: dict[str, Any],
        source_label: str,
    ) -> None:
        nonlocal duplicates_removed

        source_counts[source_label] = source_counts.get(source_label, 0) + 1

        chunk_id = item.get("chunk_id")
        url = item.get("url") or item.get("source_url")
        text = (item.get("text") or item.get("snippet") or "").strip()

        if not text:
            return

        dedupe_key = str(chunk_id) if chunk_id else url
        if dedupe_key:
            if dedupe_key in seen_keys:
                duplicates_removed += 1
                return
            seen_keys.add(dedupe_key)
        elif text in seen_keys:
            duplicates_removed += 1
            return
        else:
            seen_keys.add(text)

        merged = dict(item)
        merged["source_label"] = source_label
        merged["retrieval_timestamp"] = merged.get(
            "retrieval_timestamp", _now_iso()
        )
        items.append(merged)

    for passage in local_passages:
        _add(passage, "local_rag")

    for result in web_results:
        _add(result, "web_search")

    if graph_entities:
        for entity in graph_entities:
            _add(entity, "knowledge_graph")

    # Rank: local RAG first (authoritative corpus), then web, then graph.
    # Within each source, preserve the original retrieval order.
    rank_order = {"local_rag": 0, "web_search": 1, "knowledge_graph": 2}
    items.sort(key=lambda it: rank_order.get(it.get("source_label", ""), 99))

    if len(items) > top_k:
        items = items[:top_k]

    # Conflicts: items from different sources with similar titles but
    # different text are flagged as potential conflicts.
    conflicts: list[dict[str, Any]] = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a.get("source_label") == b.get("source_label"):
                continue
            a_title = (a.get("title") or a.get("document_id") or "").strip()
            b_title = (b.get("title") or b.get("document_id") or "").strip()
            if a_title and a_title == b_title:
                conflicts.append(
                    {
                        "source_a": a.get("source_label"),
                        "source_b": b.get("source_label"),
                        "title": a_title,
                        "reason": "same title from different sources; verify agreement",
                    }
                )

    return {
        "items": items,
        "duplicates_removed": duplicates_removed,
        "conflicts": conflicts,
        "source_counts": source_counts,
        "total_items": len(items),
    }


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()
