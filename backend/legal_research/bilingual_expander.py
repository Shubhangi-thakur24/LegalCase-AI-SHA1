from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

from backend.documents.language_detector import detect_language

_BILINGUAL_CONCEPT_MAP: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("हत्या", "murder", "culpable homicide", "302", "103"),
        ("murder", "हत्या", "IPC 302", "BNS 103(1)", "Section 302 IPC", "Section 103 BNS"),
    ),
    (
        ("हत्या का प्रयास", "attempt to murder", "307", "109"),
        ("attempt to murder", "हत्या का प्रयास", "IPC 307", "BNS 109"),
    ),
    (
        ("धोखाधड़ी", "छल", "cheating", "fraud", "420", "318"),
        ("cheating", "धोखाधड़ी", "IPC 420", "BNS 318(4)", "dishonest inducement"),
    ),
    (
        ("चोरी", "theft", "378", "303"),
        ("theft", "चोरी", "IPC 378", "BNS 303"),
    ),
    (
        ("मानहानि", "defamation", "499", "356"),
        ("defamation", "मानहानि", "IPC 499", "BNS 356"),
    ),
    (
        ("जमानत", "अग्रिम जमानत", "bail", "anticipatory bail", "438", "439", "482", "483"),
        ("bail", "जमानत", "anticipatory bail", "CrPC 438", "CrPC 439", "BNSS 482", "BNSS 483", "Satender Kumar Antil", "Sushila Aggarwal"),
    ),
    (
        ("गिरफ्तारी", "arrest", "41a", "35"),
        ("arrest", "गिरफ्तारी", "CrPC 41A", "BNSS 35", "Arnesh Kumar"),
    ),
    (
        ("निजता", "गोपनीयता", "privacy", "puttaswamy"),
        ("privacy", "निजता", "Article 21", "K.S. Puttaswamy", "(2017) 10 SCC 1"),
    ),
    (
        ("मौलिक अधिकार", "मूल अधिकार", "fundamental rights", "संविधान", "constitution"),
        ("fundamental rights", "Constitution of India", "Article 14", "Article 19", "Article 21", "Basic Structure", "Kesavananda Bharati"),
    ),
    (
        ("समानता", "equality", "article 14", "अनुच्छेद 14"),
        ("equality", "Article 14", "Maneka Gandhi", "अनुच्छेद 14"),
    ),
    (
        ("प्राण एवं दैहिक स्वतंत्रता", "जीवन और व्यक्तिगत स्वतंत्रता", "personal liberty", "article 21", "अनुच्छेद 21"),
        ("personal liberty", "Article 21", "Maneka Gandhi", "Puttaswamy", "अनुच्छेद 21"),
    ),
    (
        ("एफआईआर", "प्रथम सूचना रिपोर्ट", "fir", "154", "173", "quashing", "482", "528"),
        ("FIR", "एफआईआर", "CrPC 154", "BNSS 173", "Lalita Kumari", "Bhajan Lal", "Section 482 CrPC", "Section 528 BNSS"),
    ),
    (
        ("मध्यस्थता", "arbitration", "arbitral", "interim", "vidya drolia", "perkins"),
        ("arbitration", "मध्यस्थता", "Arbitration and Conciliation Act", "Section 9", "Section 11", "Vidya Drolia", "Perkins Eastman"),
    ),
    (
        ("किराया", "किरायेदार", "बेदखली", "tenancy", "eviction", "lease", "106"),
        ("tenancy", "eviction", "किराया", "Transfer of Property Act", "Section 106"),
    ),
    (
        ("चेक बाउंस", "cheque", "dishonour", "138", "139", "rangappa"),
        ("cheque", "Section 138 NI Act", "Section 139 NI Act", "Rangappa", "Negotiable Instruments Act"),
    ),
    (
        ("भरण पोषण", "गुजारा भत्ता", "maintenance", "125", "144", "rajnesh"),
        ("maintenance", "भरण पोषण", "CrPC 125", "BNSS 144", "Rajnesh v. Neha"),
    ),
    (
        ("रेरा", "rera", "real estate", "allottee", "newtech"),
        ("RERA", "Section 18 RERA", "Newtech Promoters", "Real Estate"),
    ),
    (
        ("भूमि अधिग्रहण", "land acquisition", "compensation", "rfctlarr"),
        ("land acquisition", "RFCTLARR", "compensation"),
    ),
    (
        ("साक्ष्य", "इलेक्ट्रॉनिक साक्ष्य", "evidence", "electronic", "65b", "63"),
        ("electronic evidence", "IEA 65B", "BSA 63", "Indian Evidence Act", "Bharatiya Sakshya Adhiniyam"),
    ),
)

_TOKEN_RE = re.compile(r"[a-zA-Z0-9\u0900-\u097F]+")


@dataclass
class BilingualQueryExpansion:
    original_query: str
    detected_language: str  # "en" | "hi" | "mixed" | "unknown"
    expanded_terms: List[str]
    expanded_query: str
    tokens: set[str]


def tokenize_bilingual(text: str) -> set[str]:
    """Tokenize preserving both Latin alphanumeric and Devanagari words."""
    return {t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) >= 2}


def expand_bilingual_query(query: str) -> BilingualQueryExpansion:
    """Detect query language and produce bilingual legal expansion terms."""
    clean = (query or "").strip()
    detected = detect_language(clean) or "unknown"
    q_low = clean.lower()

    expansions: List[str] = []
    seen: set[str] = set()

    for triggers, targets in _BILINGUAL_CONCEPT_MAP:
        if any(trig in q_low for trig in triggers):
            for term in targets:
                t_low = term.lower()
                if t_low not in seen and t_low not in q_low:
                    seen.add(t_low)
                    expansions.append(term)

    expanded_query = clean if not expansions else f"{clean} {' '.join(expansions[:8])}"
    tokens = tokenize_bilingual(expanded_query)

    return BilingualQueryExpansion(
        original_query=clean,
        detected_language=detected,
        expanded_terms=expansions[:10],
        expanded_query=expanded_query,
        tokens=tokens,
    )
