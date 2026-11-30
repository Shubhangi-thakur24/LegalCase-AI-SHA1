"""Language detector wrapper using existing implementation."""

from backend.documents.language_detector import detect_language


class LanguageDetector:
    """Detect language of text."""

    def detect(self, text: str) -> str:
        result = detect_language(text)
        if result is None:
            return "unknown"
        return result
