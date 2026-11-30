from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Optional


HIGH_COURT_CODE_MAP: dict[str, str] = {
    "INSC": "Supreme Court of India",
    "SC": "Supreme Court of India",
    "DHC": "Delhi High Court",
    "DEL": "Delhi High Court",
    "BHC": "Bombay High Court",
    "BHC-AS": "Bombay High Court (Appellate Side)",
    "BHC-OS": "Bombay High Court (Original Side)",
    "BHC-NAG": "Bombay High Court (Nagpur Bench)",
    "BHC-AUR": "Bombay High Court (Aurangabad Bench)",
    "BHC-GOA": "Bombay High Court at Goa",
    "BOM": "Bombay High Court",
    "AHC": "Allahabad High Court",
    "AHC-LKO": "Allahabad High Court (Lucknow Bench)",
    "ALL": "Allahabad High Court",
    "MHC": "Madras High Court",
    "MHC-MB": "Madras High Court (Madurai Bench)",
    "MAD": "Madras High Court",
    "CHC": "Calcutta High Court",
    "CAL": "Calcutta High Court",
    "KER": "Kerala High Court",
    "KAR": "Karnataka High Court",
    "KANT": "Karnataka High Court",
    "TEL": "Telangana High Court",
    "TSHC": "Telangana High Court",
    "APHC": "Andhra Pradesh High Court",
    "PHHC": "Punjab and Haryana High Court",
    "P&H": "Punjab and Haryana High Court",
    "GHC": "Gujarat High Court",
    "GUJ": "Gujarat High Court",
    "MPHC": "High Court of Madhya Pradesh",
    "MPHC-JBP": "High Court of Madhya Pradesh (Jabalpur)",
    "MPHC-IND": "High Court of Madhya Pradesh (Indore Bench)",
    "MPHC-GWL": "High Court of Madhya Pradesh (Gwalior Bench)",
    "MP": "High Court of Madhya Pradesh",
    "RHC": "Rajasthan High Court",
    "RHC-JP": "Rajasthan High Court (Jaipur Bench)",
    "RHC-JD": "Rajasthan High Court (Jodhpur)",
    "RAJ": "Rajasthan High Court",
    "GAU": "Gauhati High Court",
    "OHC": "Orissa High Court",
    "ORI": "Orissa High Court",
    "JHC": "Jharkhand High Court",
    "JHAR": "Jharkhand High Court",
    "HPHC": "Himachal Pradesh High Court",
    "HP": "Himachal Pradesh High Court",
    "UHC": "Uttarakhand High Court",
    "UTT": "Uttarakhand High Court",
    "JKHC": "High Court of Jammu & Kashmir and Ladakh",
    "JKHC-JMU": "High Court of Jammu & Kashmir and Ladakh (Jammu)",
    "JKHC-SGR": "High Court of Jammu & Kashmir and Ladakh (Srinagar)",
    "THC": "Tripura High Court",
    "MAN": "Manipur High Court",
    "MEG": "Meghalaya High Court",
    "SIK": "Sikkim High Court",
    "CGHC": "Chhattisgarh High Court",
    "CG": "Chhattisgarh High Court",
    "PAT": "Patna High Court",
}

SCC_ONLINE_COURT_MAP: dict[str, str] = {
    "sc": "Supreme Court of India",
    "del": "Delhi High Court",
    "bom": "Bombay High Court",
    "all": "Allahabad High Court",
    "mad": "Madras High Court",
    "cal": "Calcutta High Court",
    "ker": "Kerala High Court",
    "kar": "Karnataka High Court",
    "kant": "Karnataka High Court",
    "ts": "Telangana High Court",
    "ap": "Andhra Pradesh High Court",
    "p&h": "Punjab and Haryana High Court",
    "guj": "Gujarat High Court",
    "mp": "High Court of Madhya Pradesh",
    "raj": "Rajasthan High Court",
    "gau": "Gauhati High Court",
    "ori": "Orissa High Court",
    "jhar": "Jharkhand High Court",
    "hp": "Himachal Pradesh High Court",
    "utt": "Uttarakhand High Court",
    "j&k": "High Court of Jammu & Kashmir and Ladakh",
    "tri": "Tripura High Court",
    "mani": "Manipur High Court",
    "megh": "Meghalaya High Court",
    "sikk": "Sikkim High Court",
    "chh": "Chhattisgarh High Court",
    "pat": "Patna High Court",
    "nclt": "National Company Law Tribunal",
    "nclat": "National Company Law Appellate Tribunal",
    "itat": "Income Tax Appellate Tribunal",
    "cestat": "Customs, Excise and Service Tax Appellate Tribunal",
    "cat": "Central Administrative Tribunal",
    "ngt": "National Green Tribunal",
    "sat": "Securities Appellate Tribunal",
}

MANU_COURT_MAP: dict[str, str] = {
    "SC": "Supreme Court of India",
    "DE": "Delhi High Court",
    "MH": "Bombay High Court",
    "UP": "Allahabad High Court",
    "TN": "Madras High Court",
    "WB": "Calcutta High Court",
    "KE": "Kerala High Court",
    "KA": "Karnataka High Court",
    "TL": "Telangana High Court",
    "AP": "Andhra Pradesh High Court",
    "PH": "Punjab and Haryana High Court",
    "GJ": "Gujarat High Court",
    "MP": "High Court of Madhya Pradesh",
    "RH": "Rajasthan High Court",
    "GH": "Gauhati High Court",
    "OR": "Orissa High Court",
    "JH": "Jharkhand High Court",
    "HP": "Himachal Pradesh High Court",
    "UC": "Uttarakhand High Court",
    "JK": "High Court of Jammu & Kashmir and Ladakh",
    "TR": "Tripura High Court",
    "MN": "Manipur High Court",
    "MG": "Meghalaya High Court",
    "SK": "Sikkim High Court",
    "CG": "Chhattisgarh High Court",
    "BH": "Patna High Court",
    "NC": "National Company Law Tribunal",
    "NL": "National Company Law Appellate Tribunal",
    "IU": "Income Tax Appellate Tribunal",
    "CE": "Customs, Excise and Service Tax Appellate Tribunal",
    "CA": "Central Administrative Tribunal",
    "GT": "National Green Tribunal",
    "SB": "Securities Appellate Tribunal",
}

TRIBUNAL_NAME_MAP: dict[str, str] = {
    "CAT": "Central Administrative Tribunal",
    "CESTAT": "Customs, Excise and Service Tax Appellate Tribunal",
    "ITAT": "Income Tax Appellate Tribunal",
    "DRT": "Debts Recovery Tribunal",
    "DRAT": "Debts Recovery Appellate Tribunal",
    "NCLT": "National Company Law Tribunal",
    "NCLAT": "National Company Law Appellate Tribunal",
    "NGT": "National Green Tribunal",
    "SAT": "Securities Appellate Tribunal",
    "TDSAT": "Telecom Disputes Settlement and Appellate Tribunal",
    "CCI": "Competition Commission of India",
    "RERA": "Real Estate Regulatory Authority",
    "NCDRC": "National Consumer Disputes Redressal Commission",
    "APTEL": "Appellate Tribunal for Electricity",
}

ACT_CODE_MAP: dict[str, dict[str, str]] = {
    "BNS": {"en": "Bharatiya Nyaya Sanhita, 2023", "hi": "भारतीय न्याय संहिता, 2023"},
    "BNSS": {"en": "Bharatiya Nagarik Suraksha Sanhita, 2023", "hi": "भारतीय नागरिक सुरक्षा संहिता, 2023"},
    "BSA": {"en": "Bharatiya Sakshya Adhiniyam, 2023", "hi": "भारतीय साक्ष्य अधिनियम, 2023"},
    "IPC": {"en": "Indian Penal Code, 1860", "hi": "भारतीय दंड संहिता, 1860"},
    "CrPC": {"en": "Code of Criminal Procedure, 1973", "hi": "दंड प्रक्रिया संहिता, 1973"},
    "CPC": {"en": "Code of Civil Procedure, 1908", "hi": "सिविल प्रक्रिया संहिता, 1908"},
    "IEA": {"en": "Indian Evidence Act, 1872", "hi": "भारतीय साक्ष्य अधिनियम, 1872"},
    "CONST": {"en": "Constitution of India", "hi": "भारत का संविधान"},
    "NIA": {"en": "Negotiable Instruments Act, 1881", "hi": "परक्राम्य लिखत अधिनियम, 1881"},
    "SRA": {"en": "Specific Relief Act, 1963", "hi": "विशिष्ट अनुतोष अधिनियम, 1963"},
    "TPA": {"en": "Transfer of Property Act, 1882", "hi": "संपत्ति अंतरण अधिनियम, 1882"},
    "ICA": {"en": "Indian Contract Act, 1872", "hi": "भारतीय संविदा अधिनियम, 1872"},
    "Arbitration": {"en": "Arbitration and Conciliation Act, 1996", "hi": "मध्यस्थता एवं सुलह अधिनियम, 1996"},
    "RERA": {"en": "Real Estate (Regulation and Development) Act, 2016", "hi": "रियल एस्टेट (विनियमन और विकास) अधिनियम, 2016"},
    "Consumer": {"en": "Consumer Protection Act, 2019", "hi": "उपभोक्ता संरक्षण अधिनियम, 2019"},
    "Companies": {"en": "Companies Act, 2013", "hi": "कंपनी अधिनियम, 2013"},
    "IT Act": {"en": "Information Technology Act, 2000", "hi": "सूचना प्रौद्योगिकी अधिनियम, 2000"},
    "SEBI": {"en": "SEBI Act, 1992", "hi": "सेबी अधिनियम, 1992"},
    "Competition": {"en": "Competition Act, 2002", "hi": "प्रतिस्पर्धा अधिनियम, 2002"},
    "Insolvency": {"en": "Insolvency and Bankruptcy Code, 2016", "hi": "दिवाला और दिवालियापन संहिता, 2016"},
}

# Export KNOWN_STATUTES for bilingual entity extractor
KNOWN_STATUTES: dict[str, str] = {k: v["en"] for k, v in ACT_CODE_MAP.items()}


@dataclass(frozen=True)
class LegalCitation:
    canonical_citation: str
    reporter: str
    year: int
    court: str
    court_code: Optional[str] = None
    volume: Optional[str] = None
    page: Optional[str] = None
    bench_tag: Optional[str] = None
    raw_text: Optional[str] = None
    start_char: int = 0
    end_char: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class StatutoryInvocation:
    """A statutory provision invocation found in legal text."""
    act_code: str
    act_name_en: str
    act_name_hi: str
    section_number: str
    raw_text: str
    start_char: int = 0
    end_char: int = 0
    subsection: Optional[str] = None
    clause: Optional[str] = None


_RE_INSC = re.compile(r"\b(20\d{2})\s+INSC\s+(\d+)\b")
_RE_NEUTRAL_HC_COLON = re.compile(
    r"\b(20\d{2}):([A-Z]{2,5}(?:-[A-Z]{2,4})?):(\d+)(?:-(DB|FB|SB))?\b"
)
_RE_NEUTRAL_HC_SLASH = re.compile(
    r"\b(20\d{2})/([A-Z]{2,5}(?:-[A-Z]{2,4})?)/(\d+)(?:-(DB|FB|SB))?\b"
)
_RE_SCC_ONLINE = re.compile(
    r"\b(19\d{2}|20\d{2})\s+SCC\s+OnLine\s+([A-Za-z&]{2,6})\s+(\d+)\b"
)
_RE_MANU = re.compile(r"\bMANU/([A-Z]{2,5})/(\d+)/(\d{4})\b")
_RE_TRIBUNAL = re.compile(
    r"\b(19\d{2}|20\d{2})\s+(CAT|CESTAT|ITAT|DRT|DRAT|NCLT|NCLAT|NGT|SAT|TDSAT|CCI|RERA|NCDRC|APTEL)\s+(\d+)\b"
)
_RE_SCC = re.compile(r"\((\d{4})\)\s+(\d+)\s+SCC\s+(\d+)")
_RE_SCR = re.compile(r"\[(\d{4})\]\s+(?:(\d+)\s+)?S\.?C\.?R\.?\s+(\d+)")
_RE_SCALE = re.compile(r"\((\d{4})\)\s+(\d+)\s+SCALE\s+(\d+)")
_RE_AIR = re.compile(r"\bAIR\s+(\d{4})\s+([A-Za-z&]{2,6})\s+(\d+)\b")
_RE_CRILJ = re.compile(
    r"\b(\d{4})\s+(?:Cri\.?\s*L\.?\s*J\.?|Cr\.?\s*L\.?\s*J\.?)\s+(\d+)\b"
)

_ACT_ALIASES: dict[str, str] = {
    **{code.lower(): code for code in ACT_CODE_MAP},
    "indian penal code": "IPC",
    "code of criminal procedure": "CrPC",
    "code of civil procedure": "CPC",
    "indian evidence act": "IEA",
    "constitution of india": "CONST",
    "constitution": "CONST",
    "negotiable instruments act": "NIA",
    "ni act": "NIA",
    "bharatiya nyaya sanhita": "BNS",
    "bharatiya nagarik suraksha sanhita": "BNSS",
    "bharatiya sakshya adhiniyam": "BSA",
    "specific relief act": "SRA",
    "transfer of property act": "TPA",
    "indian contract act": "ICA",
    "arbitration and conciliation act": "Arbitration",
    "real estate (regulation and development) act": "RERA",
    "consumer protection act": "Consumer",
    "companies act": "Companies",
    "information technology act": "IT Act",
    "sebi act": "SEBI",
    "competition act": "Competition",
    "insolvency and bankruptcy code": "Insolvency",
    "भारतीय दंड संहिता": "IPC",
    "दंड प्रक्रिया संहिता": "CrPC",
    "सिविल प्रक्रिया संहिता": "CPC",
    "भारतीय साक्ष्य अधिनियम": "IEA",
    "भारत का संविधान": "CONST",
    "संविधान": "CONST",
    "परक्राम्य लिखत अधिनियम": "NIA",
    "परक्राम्य लिखित अधिनियम": "NIA",
    "भारतीय न्याय संहिता": "BNS",
    "भारतीय नागरिक सुरक्षा संहिता": "BNSS",
}

_ACT_NAMES_RE = "|".join(
    re.escape(name) for name in sorted(_ACT_ALIASES.keys(), key=len, reverse=True)
)
_SEC_NUM_RE = r"(\d+[A-Za-z]?(?:\(\d+\))?(?:\([a-z]\))?(?:\([ivx]+\))?)"

_RE_STATUTE_SECTION = re.compile(
    rf"\b(?:section|sec\.?|§)\s+{_SEC_NUM_RE}"
    rf"(?:\s+(?:of\s+)?(?:the\s+)?)({_ACT_NAMES_RE})\b",
    re.IGNORECASE,
)
_RE_STATUTE_SECTION_SHORT = re.compile(
    rf"\b({_ACT_NAMES_RE})\s+(?:section|sec\.?|§)\s+{_SEC_NUM_RE}\b",
    re.IGNORECASE,
)
_RE_STATUTE_SECTION_HI = re.compile(
    rf"({_ACT_NAMES_RE})\s+(?:की|के)\s+धारा\s+{_SEC_NUM_RE}"
)
_RE_ARTICLE = re.compile(
    rf"\b(?:article|art\.?)\s+{_SEC_NUM_RE}"
    r"(?:\s+(?:of\s+)?(?:the\s+)?(?:Constitution(?:\s+of\s+India)?))\b",
    re.IGNORECASE,
)
_RE_ARTICLE_SHORT = re.compile(
    rf"\b(?:Constitution(?:\s+of\s+India)?)\s+(?:article|art\.?)\s+{_SEC_NUM_RE}\b",
    re.IGNORECASE,
)
_RE_ARTICLE_HI = re.compile(
    rf"(?:भारत\s+का\s+)?संविधान\s+(?:के|की)\s+अनुच्छेद\s+{_SEC_NUM_RE}"
)


def _resolve_hc_name(code: str) -> Optional[str]:
    upper = code.upper()
    if upper in HIGH_COURT_CODE_MAP:
        return HIGH_COURT_CODE_MAP[upper]
    base = upper.split("-", 1)[0]
    return HIGH_COURT_CODE_MAP.get(base)


def _resolve_act_name(code_or_alias: str) -> tuple[str, str, str]:
    canonical = _ACT_ALIASES.get(code_or_alias.strip().lower(), code_or_alias)
    if canonical in ACT_CODE_MAP:
        return canonical, ACT_CODE_MAP[canonical]["en"], ACT_CODE_MAP[canonical]["hi"]
    return canonical, canonical, canonical


def extract_citations(text: str) -> list[LegalCitation]:
    if not text or not text.strip():
        return []

    found: list[LegalCitation] = []
    occupied_spans: list[tuple[int, int]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in occupied_spans)

    def _add(citation: LegalCitation) -> None:
        if _overlaps(citation.start_char, citation.end_char):
            return
        occupied_spans.append((citation.start_char, citation.end_char))
        found.append(citation)

    for m in _RE_INSC.finditer(text):
        year, num = int(m.group(1)), m.group(2)
        _add(
            LegalCitation(
                canonical_citation=f"{year} INSC {num}",
                reporter="NEUTRAL_SC",
                year=year,
                court="Supreme Court of India",
                court_code="INSC",
                page=num,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_NEUTRAL_HC_COLON.finditer(text):
        year = int(m.group(1))
        code = m.group(2).upper()
        num = m.group(3)
        bench = m.group(4)
        court_name = _resolve_hc_name(code)
        if not court_name:
            continue
        suffix = f"-{bench}" if bench else ""
        _add(
            LegalCitation(
                canonical_citation=f"{year}:{code}:{num}{suffix}",
                reporter="NEUTRAL_HC",
                year=year,
                court=court_name,
                court_code=code,
                page=num,
                bench_tag=bench,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_NEUTRAL_HC_SLASH.finditer(text):
        year = int(m.group(1))
        code = m.group(2).upper()
        num = m.group(3)
        bench = m.group(4)
        court_name = _resolve_hc_name(code)
        if not court_name:
            continue
        suffix = f"-{bench}" if bench else ""
        _add(
            LegalCitation(
                canonical_citation=f"{year}/{code}/{num}{suffix}",
                reporter="NEUTRAL_HC",
                year=year,
                court=court_name,
                court_code=code,
                page=num,
                bench_tag=bench,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_SCC_ONLINE.finditer(text):
        year = int(m.group(1))
        court_token = m.group(2)
        num = m.group(3)
        court_name = SCC_ONLINE_COURT_MAP.get(
            court_token.lower(), f"{court_token} Court/Tribunal"
        )
        _add(
            LegalCitation(
                canonical_citation=f"{year} SCC OnLine {court_token} {num}",
                reporter="SCC_ONLINE",
                year=year,
                court=court_name,
                court_code=court_token.upper(),
                page=num,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_MANU.finditer(text):
        court_token = m.group(1).upper()
        doc_num = m.group(2)
        year = int(m.group(3))
        court_name = MANU_COURT_MAP.get(court_token, f"Indian Court ({court_token})")
        _add(
            LegalCitation(
                canonical_citation=f"MANU/{court_token}/{doc_num}/{year}",
                reporter="MANU",
                year=year,
                court=court_name,
                court_code=court_token,
                page=doc_num,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_TRIBUNAL.finditer(text):
        year = int(m.group(1))
        tribunal_code = m.group(2).upper()
        num = m.group(3)
        _add(
            LegalCitation(
                canonical_citation=f"{year} {tribunal_code} {num}",
                reporter="TRIBUNAL",
                year=year,
                court=TRIBUNAL_NAME_MAP[tribunal_code],
                court_code=tribunal_code,
                page=num,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_SCC.finditer(text):
        year, vol, page = int(m.group(1)), m.group(2), m.group(3)
        _add(
            LegalCitation(
                canonical_citation=f"({year}) {vol} SCC {page}",
                reporter="SCC",
                year=year,
                court="Supreme Court of India",
                court_code="SC",
                volume=vol,
                page=page,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_SCR.finditer(text):
        year, vol, page = int(m.group(1)), m.group(2), m.group(3)
        canon = f"[{year}] {vol} SCR {page}" if vol else f"[{year}] SCR {page}"
        _add(
            LegalCitation(
                canonical_citation=canon,
                reporter="SCR",
                year=year,
                court="Supreme Court of India",
                court_code="SC",
                volume=vol,
                page=page,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_SCALE.finditer(text):
        year, vol, page = int(m.group(1)), m.group(2), m.group(3)
        _add(
            LegalCitation(
                canonical_citation=f"({year}) {vol} SCALE {page}",
                reporter="SCALE",
                year=year,
                court="Supreme Court of India",
                court_code="SC",
                volume=vol,
                page=page,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_AIR.finditer(text):
        year = int(m.group(1))
        court_token = m.group(2)
        page = m.group(3)
        court_name = SCC_ONLINE_COURT_MAP.get(
            court_token.lower(), f"{court_token} High Court"
        )
        _add(
            LegalCitation(
                canonical_citation=f"AIR {year} {court_token} {page}",
                reporter="AIR",
                year=year,
                court=court_name,
                court_code=court_token.upper(),
                page=page,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    for m in _RE_CRILJ.finditer(text):
        year, page = int(m.group(1)), m.group(2)
        _add(
            LegalCitation(
                canonical_citation=f"{year} CriLJ {page}",
                reporter="CRILJ",
                year=year,
                court="Indian Court",
                page=page,
                raw_text=m.group(0),
                start_char=m.start(),
                end_char=m.end(),
            )
        )

    found.sort(key=lambda c: c.start_char)
    return found


def extract_statutory_invocations(text: str) -> list[StatutoryInvocation]:
    if not text or not text.strip():
        return []

    found: list[StatutoryInvocation] = []
    occupied_spans: list[tuple[int, int]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in occupied_spans)

    def _add(invocation: StatutoryInvocation) -> None:
        if _overlaps(invocation.start_char, invocation.end_char):
            return
        occupied_spans.append((invocation.start_char, invocation.end_char))
        found.append(invocation)

    for pattern, act_first in (
        (_RE_STATUTE_SECTION, False),
        (_RE_STATUTE_SECTION_SHORT, True),
        (_RE_STATUTE_SECTION_HI, True),
    ):
        for m in pattern.finditer(text):
            raw_act = m.group(1 if act_first else 2)
            section = m.group(2 if act_first else 1)
            act_code, act_en, act_hi = _resolve_act_name(raw_act)
            _add(
                StatutoryInvocation(
                    act_code=act_code,
                    act_name_en=act_en,
                    act_name_hi=act_hi,
                    section_number=f"Section {section}",
                    raw_text=m.group(0),
                    start_char=m.start(),
                    end_char=m.end(),
                )
            )

    const_code, const_en, const_hi = _resolve_act_name("CONST")
    for pattern in (_RE_ARTICLE, _RE_ARTICLE_SHORT, _RE_ARTICLE_HI):
        for m in pattern.finditer(text):
            article = m.group(1)
            _add(
                StatutoryInvocation(
                    act_code=const_code,
                    act_name_en=const_en,
                    act_name_hi=const_hi,
                    section_number=f"Article {article}",
                    raw_text=m.group(0),
                    start_char=m.start(),
                    end_char=m.end(),
                )
            )

    found.sort(key=lambda i: i.start_char)
    return found


def extract_judicial_citations(text: str) -> list[LegalCitation]:
    return extract_citations(text)


class CitationExtractor:
    def extract(self, text: str) -> list[LegalCitation]:
        return extract_citations(text)

    def extract_unique(self, text: str) -> list[LegalCitation]:
        seen: set[str] = set()
        unique: list[LegalCitation] = []
        for cite in extract_citations(text):
            if cite.canonical_citation not in seen:
                seen.add(cite.canonical_citation)
                unique.append(cite)
        return unique

    def extract_statutes(self, text: str) -> list[StatutoryInvocation]:
        return extract_statutory_invocations(text)
