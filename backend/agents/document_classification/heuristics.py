from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple
from backend.agents.document_classification.taxonomy import BILINGUAL_KEYWORDS, LegalDocumentCategory


@dataclass(frozen=True)
class DocumentTypeMatch:
    """Structured heuristic classification candidate."""

    document_type: str
    score: float
    matched_cues: int


_STRUCTURAL_PATTERNS: Dict[str, Tuple[str, ...]] = {
    "writ": (
        r"\bwrit\s+petition\b",
        r"\bwrit\s+of\s+(?:mandamus|certiorari|habeas\s+corpus|prohibition|quo\s+warranto)\b",
        r"\barticle\s+(?:226|32)\b",
        r"रिट\s*याचिका",
        r"बंदी\s*प्रत्यक्षीकरण",
    ),
    "bail_application": (
        r"\b(?:anticipatory|regular)?\s*bail\s+application\b",
        r"\bsection\s+(?:438|439|482|483)\s*(?:cr\.?p\.?c\.?|bnss)?\b",
        r"जमानत\s*(?:याचिका|प्रार्थना\s*पत्र)",
        r"अग्रिम\s*जमानत",
    ),
    "fir": (
        r"\bfirst\s+information\s+report\b",
        r"\bf\.?i\.?r\.?\b",
        r"\bsection\s+(?:154|173)\s*(?:cr\.?p\.?c\.?|bnss)?\b",
        r"\bcase\s+crime\s+no\.?\b",
        r"प्रथम\s*सूचना\s*रिपोर्ट",
        r"प्राथमिकी",
    ),
    "charge_sheet": (
        r"\bcharge\s*sheet\b",
        r"\bsection\s+(?:173\(?2\)?|193)\s*(?:cr\.?p\.?c\.?|bnss)?\b",
        r"\bfinal\s+report\b",
        r"आरोप\s*पत्र",
    ),
    "order": (
        r"\b(?:interim|final|court)?\s*order\s+dated\b",
        r"\bit\s+is\s+ordered\s+that\b",
        r"\bstatus\s+quo\b",
        r"\bimpugned\s+order\b",
        r"न्यायिक\s*आदेश",
    ),
    "judgment": (
        r"\bdelivered\s+(?:the\s+following\s+)?judg(?:e)?ment\b",
        r"\bfinal\s+judg(?:e)?ment\b",
        r"\bappeal\s+(?:dismissed|allowed)\b",
        r"\bjudg(?:e)?ment\b",
        r"न्यायालय\s*का\s*निर्णय",
    ),
    "affidavit": (
        r"\baffidavit\b",
        r"\bsolemnly\s+affirm(?:s|ed)?\b",
        r"\bdeponent\b",
        r"\bsworn\s+statement\b",
        r"शपथ\s*पत्र",
    ),
    "notice": (
        r"\blegal\s+notice\b",
        r"\bshow\s+cause\s+notice\b",
        r"\bdemand\s+notice\b",
        r"\bsection\s+138\b",
        r"विधिक\s*सूचना",
        r"कानूनी\s*नोटिस",
    ),
    "contract": (
        r"\bcontract\s+agreement\b",
        r"\bin\s+witness\s+whereof\b",
        r"\bparties\s+hereto\s+agree\b",
        r"\bterms\s+and\s+conditions\b",
        r"अनुबंध\s*पत्र",
        r"संविदा",
    ),
    "agreement": (
        r"\bmemorandum\s+of\s+(?:agreement|understanding)\b",
        r"\bagreement\s+(?:dated|to\s+sell)\b",
        r"\bexecuted\s+on\b",
        r"सहमति\s*पत्र",
        r"करारनामा",
    ),
    "legal_opinion": (
        r"\blegal\s+opinion\b",
        r"\bopinion\s+of\s+counsel\b",
        r"\bwe\s+advise\b",
        r"विधिक\s*परामर्श",
        r"कानूनी\s*राय",
    ),
    "petition": (
        r"\bspecial\s+leave\s+petition\b",
        r"\bpetitioner\b",
        r"\bprayer\b",
        r"\bpetition\b",
        r"याचिका",
    ),
}


def predict_document_types(text: str) -> List[DocumentTypeMatch]:
    """Score all matching legal document types from structural and statutory cues."""
    if not isinstance(text, str) or not text.strip():
        return []

    matches: List[DocumentTypeMatch] = []
    for doc_type, patterns in _STRUCTURAL_PATTERNS.items():
        hits = sum(1 for pat in patterns if re.search(pat, text, re.IGNORECASE))
        if hits > 0:
            score = round(min(1.0, 0.45 + hits * 0.2), 3)
            matches.append(DocumentTypeMatch(document_type=doc_type, score=score, matched_cues=hits))

    matches.sort(key=lambda item: (-item.score, -item.matched_cues, item.document_type))
    return matches


def predict_document_type(text: str) -> Tuple[Optional[DocumentTypeMatch], List[DocumentTypeMatch]]:
    """Return top matching heuristic candidate along with all candidate matches."""
    matches = predict_document_types(text)
    return (matches[0], matches) if matches else (None, [])


def is_ambiguous(matches: List[DocumentTypeMatch], margin: float = 0.25) -> bool:
    """Return True when top competing document type candidates have close scores."""
    if len(matches) < 2:
        return False
    return abs(matches[0].score - matches[1].score) <= margin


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