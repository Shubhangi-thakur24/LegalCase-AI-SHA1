"""Query normalizer."""

from backend.documents.normalizer import normalize_text


class QueryNormalizer:
    def normalize(self, query: str) -> str:
        if not isinstance(query, str):
            return ""
        return normalize_text(query)
