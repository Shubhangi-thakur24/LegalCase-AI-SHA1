"""Bilingual legal document classifier for document intelligence pipeline."""

from __future__ import annotations

import re
from backend.documents.normalizer import normalize_text
from backend.document_intelligence.schemas import DocumentType


class LegalDocumentClassifier:
    """Classify legal documents into canonical DocumentType values."""

    def __init__(self) -> None:
        self.processor = None

    def classify(self, text: str) -> str:
        if not text or not isinstance(text, str):
            return DocumentType.OTHER.value

        normalized = normalize_text(text)
        if not normalized.strip():
            return DocumentType.OTHER.value

        t = normalized.lower()

        # Check high-specificity categories first (Writ, Bail, FIR before generic Petition)
        if any(kw in t for kw in ["writ petition", "writ of mandamus", "writ of certiorari", "writ of habeas corpus", "रिट याचिका", "बंदी प्रत्यक्षीकरण"]):
            return DocumentType.WRIT.value

        if any(kw in t for kw in ["affidavit", "solemnly affirm", "sworn statement", "deponent", "शपथ पत्र", "प्रतिज्ञा पत्र", "सत्यनिष्ठापूर्वक प्रतिज्ञान"]):
            return DocumentType.AFFIDAVIT.value

        if any(kw in t for kw in ["legal notice", "show cause notice", "notice under section", "demand notice", "first information report", "वकील सूचना", "विधिक सूचना", "कानूनी नोटिस", "प्रथम सूचना रिपोर्ट", "प्राथमिकी"]):
            return DocumentType.NOTICE.value

        if any(kw in t for kw in ["legal opinion", "opinion of counsel", "we advise", "विधिक परामर्श", "कानूनी राय"]):
            return DocumentType.LEGAL_OPINION.value

        if any(kw in t for kw in ["delivered the following judgment", "delivered judgment", "final judgment", "निर्णय", "न्यायालय का निर्णय", "दंडाधिकारी"]):
            return DocumentType.JUDGMENT.value

        if any(kw in t for kw in ["interim order", "final order", "order dated", "court order", "आदेश", "न्यायिक आदेश"]):
            return DocumentType.ORDER.value

        if any(kw in t for kw in ["memorandum of understanding", "memorandum of agreement", "agreement dated", "agreement to sell", "सहमति पत्र", "करारनामा", "समझौता"]):
            return DocumentType.AGREEMENT.value

        if any(kw in t for kw in ["contract agreement", "the parties hereto agree", "in witness whereof", "terms and conditions", "अनुबंध", "संविदा"]):
            return DocumentType.CONTRACT.value

        # Generic petition and judgment fallbacks
        if any(kw in t for kw in ["petition", "special leave petition", "bail application", "written statement", "याचिका", "प्रार्थना पत्र", "जमानत", "लिखित कथन", "जवाब दावा"]):
            return DocumentType.PETITION.value

        if any(kw in t for kw in ["judgment", "judgement", "decided", "disposed of"]):
            return DocumentType.JUDGMENT.value

        if any(kw in t for kw in ["order"]):
            return DocumentType.ORDER.value

        if any(kw in t for kw in ["agreement", "contract"]):
            return DocumentType.CONTRACT.value

        return DocumentType.OTHER.value
