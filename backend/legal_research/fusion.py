"""Hybrid fusion using RRF."""

from typing import Any


class FusionEngine:
    RRF_K = 60

    def fuse(self, vector_results: list[dict], graph_results: list[dict], top_k: int = 5) -> list[dict]:
        scores = {}
        items = {}

        sources = [(vector_results, 0.7), (graph_results, 0.3)]

        for results, weight in sources:
            for rank, item in enumerate(results, start=1):
                chunk_id = item.get("chunk_id") or item.get("evidence_id")
                if not chunk_id:
                    continue
                key = str(chunk_id)
                items.setdefault(key, item)
                scores[key] = scores.get(key, 0.0) + weight / (self.RRF_K + rank)

        ordered = sorted(scores.keys(), key=lambda k: scores[k], reverse=True)
        fused = []
        for rank, key in enumerate(ordered[:top_k], start=1):
            result = dict(items[key])
            result["score"] = scores[key]
            result["rank"] = rank
            result["fusion_score"] = scores[key]
            fused.append(result)
        return fused
