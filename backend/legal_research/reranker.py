"""Reranker interface."""


class Reranker:
    def rerank(self, evidence: list[dict], top_k: int = 5) -> list[dict]:
        return evidence[:top_k]
