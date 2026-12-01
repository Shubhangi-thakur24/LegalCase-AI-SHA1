"""Text normalizer wrapper using existing implementation."""

from backend.documents.normalizer import normalize_text


class TextNormalizer:
    """Normalize text."""

    def normalize(self, text: str) -> str:
        return normalize_text(text)
