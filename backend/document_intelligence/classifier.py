from backend.documents.processor import process_document


class LegalDocumentClassifier:
    """Classify legal documents into types."""

    def __init__(self):
        self.processor = None

    def classify(self, text: str) -> str:
        if not text:
            return "other"

        text_lower = text.lower()

        keywords = {
            "petition": ["petition", "writ petition"],
            "judgment": ["judgment", "order", "decided", "disposed"],
            "contract": ["agreement", "contract", "party", "parties", "whereas"],
            "affidavit": ["affidavit", "sworn", "solemnly affirm"],
            "notice": ["notice", "legal notice", "advocate"],
            "writ": ["writ petition", "mandamus", "certiorari"],
        }

        for doc_type, kw_list in keywords.items():
            if any(kw in text_lower for kw in kw_list):
                return doc_type

        return "other"
