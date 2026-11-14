"""High-precision deterministic Indian legal citation and statutory provision parser.

Extracts reported case citations (AIR, SCC, SCR, INSC, SCALE) and statutory
section invocations across English and Hindi texts without hallucination.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class LegalCitation:
    """A formal judicial precedent citation (e.g., AIR 1973 SC 1461, (2018) 10 SCC 1)."""

    raw_text: str
    canonical_citation: str
    reporter: str
    year: int
    court: str = "Supreme Court of India"
    volume: Optional[str] = None
    page: Optional[str] = None


@dataclass(frozen=True)
class StatutoryInvocation:
    """A statutory provision invocation (e.g., Section 302 IPC / धारा 302 भा.दं.सं.)."""

    raw_text: str
    act_code: str
    act_name_en: str
    act_name_hi: str
    section_number: str
    language: str = "en"
    order_rule: Optional[str] = None


# Known major Indian statutes mapping
KNOWN_STATUTES = {
    "IPC": {
        "en": "Indian Penal Code, 1860",
        "hi": "भारतीय दंड संहिता, 1860",
        "aliases_en": ["ipc", "indian penal code"],
        "aliases_hi": ["भा.दं.सं.", "भारतीय दंड संहिता", "आईपीसी"],
    },
    "CrPC": {
        "en": "Code of Criminal Procedure, 1973",
        "hi": "दंड प्रक्रिया संहिता, 1973",
        "aliases_en": ["crpc", "cr.p.c.", "code of criminal procedure"],
        "aliases_hi": ["दं.प्र.सं.", "दंड प्रक्रिया संहिता", "सीआरपीसी"],
    },
    "CPC": {
        "en": "Code of Civil Procedure, 1908",
        "hi": "सिविल प्रक्रिया संहिता, 1908",
        "aliases_en": ["cpc", "c.p.c.", "civil procedure code", "code of civil procedure"],
        "aliases_hi": ["सि.प्र.सं.", "सिविल प्रक्रिया संहिता", "सीपीसी"],
    },
    "IEA": {
        "en": "Indian Evidence Act, 1872",
        "hi": "भारतीय साक्ष्य अधिनियम, 1872",
        "aliases_en": ["evidence act", "indian evidence act"],
        "aliases_hi": ["साक्ष्य अधिनियम", "भारतीय साक्ष्य अधिनियम"],
    },
    "CONST": {
        "en": "Constitution of India, 1950",
        "hi": "भारत का संविधान, 1950",
        "aliases_en": ["constitution", "constitution of india"],
        "aliases_hi": ["संविधान", "भारत का संविधान"],
    },
    "NIA": {
        "en": "Negotiable Instruments Act, 1881",
        "hi": "परक्राम्य लिखत अधिनियम, 1881",
        "aliases_en": ["ni act", "n.i. act", "negotiable instruments act"],
        "aliases_hi": ["परक्राम्य लिखत अधिनियम", "एनआई एक्ट", "एन.आई. एक्ट"],
    },
    "BNS": {
        "en": "Bharatiya Nyaya Sanhita, 2023",
        "hi": "भारतीय न्याय संहिता, 2023",
        "aliases_en": ["bns", "bharatiya nyaya sanhita"],
        "aliases_hi": ["बीएनएस", "भारतीय न्याय संहिता"],
    },
    "BNSS": {
        "en": "Bharatiya Nagarik Suraksha Sanhita, 2023",
        "hi": "भारतीय नागरिक सुरक्षा संहिता, 2023",
        "aliases_en": ["bnss", "bharatiya nagarik suraksha sanhita"],
        "aliases_hi": ["बीएनएसएस", "भारतीय नागरिक सुरक्षा संहिता"],
    },
    "BSA": {
        "en": "Bharatiya Sakshya Adhiniyam, 2023",
        "hi": "भारतीय साक्ष्य अधिनियम, 2023",
        "aliases_en": ["bsa", "bharatiya sakshya adhiniyam"],
        "aliases_hi": ["बीएसए", "भारतीय साक्ष्य अधिनियम"],
    },
}

# Regex patterns for judicial citations
_AIR_PATTERN = re.compile(
    r"\bAIR\s+(\d{4})\s+([A-Z]{2,10})\s+(\d+)\b",
    re.IGNORECASE,
)
_SCC_PATTERN = re.compile(
    r"(?:\((\d{4})\)|\b(\d{4})\b)\s+(\d+)?\s*SCC(?:\s*\(Cri\)|\s*\(L&S\))?\s+(\d+)\b",
    re.IGNORECASE,
)
_SCR_PATTERN = re.compile(
    r"(?:\[(\d{4})\]|\((\d{4})\)|\b(\d{4})\b)\s*(\d+)?\s*SCR\s+(\d+)\b",
    re.IGNORECASE,
)
_INSC_PATTERN = re.compile(
    r"\b(\d{4})\s+INSC\s+(\d+)\b",
    re.IGNORECASE,
)
_SCALE_PATTERN = re.compile(
    r"(?:\((\d{4})\)|\b(\d{4})\b)\s+(\d+)?\s*SCALE\s+(\d+)\b",
    re.IGNORECASE,
)

# Build optimized alias patterns
_ALIASES_EN = sorted(
    [alias for meta in KNOWN_STATUTES.values() for alias in meta["aliases_en"]],
    key=len,
    reverse=True,
)
_ALIASES_HI = sorted(
    [alias for meta in KNOWN_STATUTES.values() for alias in meta["aliases_hi"]],
    key=len,
    reverse=True,
)

# Regex patterns for statutory invocations (English)
_EN_SECTION_PATTERN = re.compile(
    r"\b(?:Section|Sec\.?|u/s|under section)\s+(\d+[A-Z]?)(?:\s*(?:of\s+the|of|,)?\s*("
    + "|".join(re.escape(a) for a in _ALIASES_EN)
    + r"))\b",
    re.IGNORECASE,
)
_EN_ARTICLE_PATTERN = re.compile(
    r"\b(?:Article|Art\.?)\s+(\d+[A-Z]?)(?:\s*(?:of\s+the\s+Constitution(?:\s+of\s+India)?|\b))",
    re.IGNORECASE,
)

# Regex patterns for statutory invocations (Hindi)
# 1. धारा 302 भा.दं.सं.
_HI_SECTION_POST_PATTERN = re.compile(
    r"(?:धारा|अनुभाग)\s*(\d+[A-Zक-ह]?)(?:\s*(?:के\s+तहत|के\s+अधीन|के\s+अनुसार)?\s*(?:का|के|की)?\s*("
    + "|".join(re.escape(a) for a in _ALIASES_HI)
    + r"))",
)
# 2. भारतीय दंड संहिता की धारा 302
_HI_SECTION_PRE_PATTERN = re.compile(
    r"("
    + "|".join(re.escape(a) for a in _ALIASES_HI)
    + r")\s*(?:की|के|का)?\s*(?:धारा|अनुभाग)\s*(\d+[A-Zक-ह]?)",
)
_HI_ARTICLE_PATTERN = re.compile(
    r"(?:अनुच्छेद)\s*(\d+[A-Zक-ह]?)(?:\s*(?:संविधान|भारत\s+का\s+संविधान)?)",
)


def extract_judicial_citations(text: str) -> list[LegalCitation]:
    """Extract formal judicial precedent citations from text."""
    if not text:
        return []

    citations: list[LegalCitation] = []
    seen: set[str] = set()

    # 1. AIR
    for m in _AIR_PATTERN.finditer(text):
        year, court_code, page = int(m.group(1)), m.group(2).upper(), m.group(3)
        court = "Supreme Court of India" if court_code == "SC" else f"{court_code} High Court"
        canon = f"AIR {year} {court_code} {page}"
        if canon not in seen:
            seen.add(canon)
            citations.append(
                LegalCitation(
                    raw_text=m.group(0),
                    canonical_citation=canon,
                    reporter="AIR",
                    year=year,
                    court=court,
                    page=page,
                )
            )

    # 2. SCC
    for m in _SCC_PATTERN.finditer(text):
        year = int(m.group(1) or m.group(2))
        vol = m.group(3) or "1"
        page = m.group(4)
        canon = f"({year}) {vol} SCC {page}"
        if canon not in seen:
            seen.add(canon)
            citations.append(
                LegalCitation(
                    raw_text=m.group(0),
                    canonical_citation=canon,
                    reporter="SCC",
                    year=year,
                    court="Supreme Court of India",
                    volume=vol,
                    page=page,
                )
            )

    # 3. SCR
    for m in _SCR_PATTERN.finditer(text):
        year = int(m.group(1) or m.group(2) or m.group(3))
        vol = m.group(4) or "1"
        page = m.group(5)
        canon = f"[{year}] {vol} SCR {page}"
        if canon not in seen:
            seen.add(canon)
            citations.append(
                LegalCitation(
                    raw_text=m.group(0),
                    canonical_citation=canon,
                    reporter="SCR",
                    year=year,
                    court="Supreme Court of India",
                    volume=vol,
                    page=page,
                )
            )

    # 4. INSC
    for m in _INSC_PATTERN.finditer(text):
        year = int(m.group(1))
        num = m.group(2)
        canon = f"{year} INSC {num}"
        if canon not in seen:
            seen.add(canon)
            citations.append(
                LegalCitation(
                    raw_text=m.group(0),
                    canonical_citation=canon,
                    reporter="INSC",
                    year=year,
                    court="Supreme Court of India",
                    page=num,
                )
            )

    # 5. SCALE
    for m in _SCALE_PATTERN.finditer(text):
        year = int(m.group(1) or m.group(2))
        vol = m.group(3) or "1"
        page = m.group(4)
        canon = f"({year}) {vol} SCALE {page}"
        if canon not in seen:
            seen.add(canon)
            citations.append(
                LegalCitation(
                    raw_text=m.group(0),
                    canonical_citation=canon,
                    reporter="SCALE",
                    year=year,
                    court="Supreme Court of India",
                    volume=vol,
                    page=page,
                )
            )

    return citations


def _match_act_code(act_str: str) -> Optional[str]:
    """Identify standardized act code from an act mention."""
    norm = act_str.strip().lower()
    for code, meta in KNOWN_STATUTES.items():
        if any(alias in norm for alias in meta["aliases_en"]):
            return code
        if any(alias in act_str for alias in meta["aliases_hi"]):
            return code
    return None


def extract_statutory_invocations(text: str) -> list[StatutoryInvocation]:
    """Extract statutory provision invocations in English and Hindi."""
    if not text:
        return []

    invocations: list[StatutoryInvocation] = []
    seen: set[str] = set()

    # 1. English Articles (Constitution)
    for m in _EN_ARTICLE_PATTERN.finditer(text):
        sec_num = m.group(1).upper()
        canon = f"CONST:Art_{sec_num}"
        if canon not in seen:
            seen.add(canon)
            invocations.append(
                StatutoryInvocation(
                    raw_text=m.group(0),
                    act_code="CONST",
                    act_name_en=KNOWN_STATUTES["CONST"]["en"],
                    act_name_hi=KNOWN_STATUTES["CONST"]["hi"],
                    section_number=f"Article {sec_num}",
                    language="en",
                )
            )

    # 2. English Sections
    for m in _EN_SECTION_PATTERN.finditer(text):
        sec_num = m.group(1).upper()
        act_candidate = m.group(2)
        code = _match_act_code(act_candidate)
        if code:
            canon = f"{code}:Sec_{sec_num}"
            if canon not in seen:
                seen.add(canon)
                invocations.append(
                    StatutoryInvocation(
                        raw_text=m.group(0),
                        act_code=code,
                        act_name_en=KNOWN_STATUTES[code]["en"],
                        act_name_hi=KNOWN_STATUTES[code]["hi"],
                        section_number=f"Section {sec_num}",
                        language="en",
                    )
                )

    # 3. Hindi Articles
    for m in _HI_ARTICLE_PATTERN.finditer(text):
        sec_num = m.group(1)
        canon = f"CONST:Art_{sec_num}"
        if canon not in seen:
            seen.add(canon)
            invocations.append(
                StatutoryInvocation(
                    raw_text=m.group(0),
                    act_code="CONST",
                    act_name_en=KNOWN_STATUTES["CONST"]["en"],
                    act_name_hi=KNOWN_STATUTES["CONST"]["hi"],
                    section_number=f"अनुच्छेद {sec_num}",
                    language="hi",
                )
            )

    # 4. Hindi Sections (Pre-order: भारतीय दंड संहिता की धारा 302)
    for m in _HI_SECTION_PRE_PATTERN.finditer(text):
        act_candidate = m.group(1)
        sec_num = m.group(2)
        code = _match_act_code(act_candidate)
        if code:
            canon = f"{code}:Sec_{sec_num}"
            if canon not in seen:
                seen.add(canon)
                invocations.append(
                    StatutoryInvocation(
                        raw_text=m.group(0),
                        act_code=code,
                        act_name_en=KNOWN_STATUTES[code]["en"],
                        act_name_hi=KNOWN_STATUTES[code]["hi"],
                        section_number=f"धारा {sec_num}",
                        language="hi",
                    )
                )

    # 5. Hindi Sections (Post-order: धारा 302 भा.दं.सं.)
    for m in _HI_SECTION_POST_PATTERN.finditer(text):
        sec_num = m.group(1)
        act_candidate = m.group(2)
        code = _match_act_code(act_candidate)
        if code:
            canon = f"{code}:Sec_{sec_num}"
            if canon not in seen:
                seen.add(canon)
                invocations.append(
                    StatutoryInvocation(
                        raw_text=m.group(0),
                        act_code=code,
                        act_name_en=KNOWN_STATUTES[code]["en"],
                        act_name_hi=KNOWN_STATUTES[code]["hi"],
                        section_number=f"धारा {sec_num}",
                        language="hi",
                    )
                )

    return invocations
