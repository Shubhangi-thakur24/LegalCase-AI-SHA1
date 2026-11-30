"""Query analyzer for legal research."""

from backend.documents.language_detector import detect_language


class QueryAnalyzer:
    def analyze(self, query: str) -> dict:
        if not isinstance(query, str) or not query.strip():
            return {"language": "unknown", "detected_lang": None}
        lang = detect_language(query)
        return {
            "language": lang if lang else "unknown",
            "detected_lang": lang,
            "original": query.strip(),
        }
