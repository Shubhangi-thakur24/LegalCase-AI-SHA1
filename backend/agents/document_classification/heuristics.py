from __future__ import annotations

import re
from typing import Dict, Tuple
from backend.agents.document_classification.taxonomy import BILINGUAL_KEYWORDS, LegalDocumentCategory


def classify_by_heuristics(text: str) -> Tuple[LegalDocumentCategory, float, Dict[str, str]]:
    lowered = text.lower()
    scores: Dict[LegalDocumentCategory, int] = {}

    for category, keywords in BILINGUAL_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > 0:
            scores[category] = hits

    extracted_meta: Dict[str, str] = {}
    case_no_match = re.search(
        r"\b(?:W\.P\.|Cr\.A\.|SLP|FIR\s*No\.?|Case\s*No\.?|प्रकरण\s*क्रमांक)\s*[:\-]?\s*([A-Za-z0-9/\-]+)",
        text,
        re.IGNORECASE,
    )
    if case_no_match:
        extracted_meta["case_or_fir_number"] = case_no_match.group(1)

    date_match = re.search(r"\b(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})\b", text)
    if date_match:
        extracted_meta["detected_date"] = date_match.group(1)

    if not scores:
        return LegalDocumentCategory.OTHER, 0.35, extracted_meta

    best_cat = max(scores, key=lambda c: scores[c])
    hit_count = scores[best_cat]
    confidence = min(0.95, 0.60 + (hit_count * 0.12))
    return best_cat, round(confidence, 3), extracted_meta