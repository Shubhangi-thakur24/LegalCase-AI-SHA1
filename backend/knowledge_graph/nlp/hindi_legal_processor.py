"""Native Hindi Legal Document Ingestion & Entity Processor.

Extracts legal NER (sections, courts, police stations, dates, parties)
and classifies Devanagari Hindi legal documents (FIRs, bail petitions, charge sheets).
"""

from dataclasses import dataclass, field
import re

from backend.legal_sources.statutory_crosswalk import resolve_provision, StatutoryEra


@dataclass
class SectionEntity:
    raw_mention: str
    statute_inferred: str
    section_number: str
    bns_equivalent: str | None = None


@dataclass
class HindiLegalEntities:
    sections: list[SectionEntity] = field(default_factory=list)
    courts: list[str] = field(default_factory=list)
    police_station: str | None = None
    complainant: str | None = None
    accused: str | None = None
    case_number: str | None = None
    dates: list[str] = field(default_factory=list)


@dataclass
class HindiProcessingResult:
    has_hindi_content: bool
    document_type: str
    document_type_hindi: str
    entities: HindiLegalEntities
    predicted_bns_sections: list[str]
    summary_hindi: str


def is_devanagari_text(text: str) -> bool:
    """Detect if text contains meaningful Devanagari characters."""
    devanagari_chars = len(re.findall(r"[\u0900-\u097F]", text))
    return devanagari_chars >= 15


def classify_hindi_document_type(text: str) -> str:
    """Classify document type from Hindi keywords."""
    t = text.lower()

    # 1. Judgments & Orders take precedence over procedural history mentions
    if any(k in t for k in ["निर्णय\n", "\nनिर्णय", "दोषमुक्त", "दोषसिद्ध", "निर्णय एवं आदेश"]):
        return "JUDGMENT"
    if any(k in t for k in ["न्यायिक आदेश", "आदेश दिया जाता है", "आदेश हुआ कि"]):
        return "ORDER"

    # 2. Specific criminal and constitutional pleadings
    if any(k in t for k in ["जमानत प्रार्थना पत्र", "जमानत याचिका", "अग्रिम जमानत", "नियमित जमानत", "जमानत आवेदन", "धारा 482", "धारा 438", "धारा 439", "धारा 480", "धारा 483"]):
        return "BAIL_APPLICATION"
    if any(k in t for k in ["प्रथम सूचना रिपोर्ट", "प्राथमिकी", "एफआईआर"]):
        return "FIRST_INFORMATION_REPORT"
    if any(k in t for k in ["आरोप पत्र", "अन्वेषण रिपोर्ट", "चालान"]):
        return "CHARGE_SHEET"
    if any(k in t for k in ["रिट याचिका", "अनुच्छेद 226", "अनुच्छेद 32", "बंदी प्रत्यक्षीकरण"]):
        return "WRIT_PETITION"
    if any(k in t for k in ["लिखित कथन", "जवाब दावा"]):
        return "WRITTEN_STATEMENT"
    if any(k in t for k in ["शपथ पत्र", "प्रतिज्ञा पत्र", "सत्यनिष्ठापूर्वक प्रतिज्ञान", "शपथपूर्वक"]):
        return "AFFIDAVIT"
    if any(k in t for k in ["अनुबंध पत्र", "अनुबंध", "संविदा"]):
        return "CONTRACT"
    if any(k in t for k in ["सहमति पत्र", "करारनामा", "समझौता ज्ञापन", "समझौता"]):
        return "AGREEMENT"
    if any(k in t for k in ["विधिक सूचना", "कानूनी नोटिस", "वकील सूचना", "कारण बताओ"]):
        return "LEGAL_NOTICE"
    if any(k in t for k in ["विधिक परामर्श", "कानूनी राय", "सलाह"]):
        return "LEGAL_OPINION"
    if any(k in t for k in ["निर्णय", "न्यायिक दंडाधिकारी"]):
        return "JUDGMENT"
    if any(k in t for k in ["आदेश"]):
        return "ORDER"
    if any(k in t for k in ["याचिका", "प्रार्थना पत्र", "विशेष अनुमति याचिका", "जमानत"]):
        return "LEGAL_PETITION"

    return "LEGAL_DOCUMENT"


def get_hindi_type_label(doc_type: str) -> str:
    labels = {
        "BAIL_APPLICATION": "जमानत प्रार्थना पत्र",
        "FIRST_INFORMATION_REPORT": "प्रथम सूचना रिपोर्ट (प्राथमिकी)",
        "CHARGE_SHEET": "आरोप पत्र (चार्जशीट)",
        "WRIT_PETITION": "रिट याचिका",
        "WRITTEN_STATEMENT": "लिखित कथन / जवाब दावा",
        "AFFIDAVIT": "शपथ पत्र (Affidavit)",
        "CONTRACT": "अनुबंध / संविदा (Contract)",
        "AGREEMENT": "सहमति पत्र / करारनामा (Agreement)",
        "LEGAL_NOTICE": "विधिक सूचना (Legal Notice)",
        "LEGAL_OPINION": "विधिक परामर्श (Legal Opinion)",
        "JUDGMENT": "निर्णय (Judgment)",
        "ORDER": "न्यायिक आदेश (Order)",
        "JUDGMENT_ORDER": "न्यायिक आदेश / निर्णय",
        "LEGAL_PETITION": "विधिक याचिका",
        "LEGAL_DOCUMENT": "विधिक दस्तावेज",
    }
    return labels.get(doc_type, "विधिक दस्तावेज")


def extract_hindi_legal_entities(text: str) -> HindiLegalEntities:
    entities = HindiLegalEntities()

    # Police station (थाना)
    thana_match = re.search(r"थाना[:\s]+([^\n,]+)", text, re.IGNORECASE)
    if thana_match:
        entities.police_station = thana_match.group(1).strip()

    # Case / Crime Number (मुकदमा अपराध संख्या / मु.अ.सं.)
    case_num_match = re.search(r"(?:मुकदमा\s*अपराध\s*संख्या|मु\.अ\.सं\.|अपराध\s*संख्या|सत्र\s*वाद\s*संख्या)[:\s]+([^\n,]+)", text, re.IGNORECASE)
    if case_num_match:
        entities.case_number = case_num_match.group(1).strip()

    # Complainant (प्रार्थी / वादी)
    complainant_match = re.search(r"(?:प्रार्थी|वादी|आवेदक)[:\s]+([^\n,]+)", text, re.IGNORECASE)
    if complainant_match:
        entities.complainant = complainant_match.group(1).strip()

    # Accused (अभियुक्त / आरोपी)
    accused_match = re.search(r"(?:अभियुक्त|आरोपी|प्रतिवादी)[:\s]+([^\n,]+)", text, re.IGNORECASE)
    if accused_match:
        entities.accused = accused_match.group(1).strip()

    # Courts
    court_matches = re.findall(r"(?:माननीय\s+)?([^\n,]+(?:सत्र\s+न्यायालय|उच्च\s+न्यायालय|सर्वोच्च\s+न्यायालय|जिला\s+न्यायालय|न्यायाधीश))", text)
    entities.courts = [c.strip() for c in court_matches if len(c.strip()) > 3][:3]

    # Dates (DD/MM/YYYY or DD-MM-YYYY)
    date_matches = re.findall(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", text)
    entities.dates = list(dict.fromkeys(date_matches))

    # Sections extraction
    # Pattern e.g. "धारा 302", "धारा 109", "धाराएं: ...", "धारा 115(2)"
    section_patterns = re.findall(r"धारा\s+([0-9A-Za-z()]+(?:[,\s]+[0-9A-Za-z()]+)*)", text)
    found_nums: set[str] = set()

    for pat in section_patterns:
        nums = re.findall(r"\b\d+[A-Za-z]*(?:\(\d+\))?\b", pat)
        for num in nums:
            found_nums.add(num)

    for num in found_nums:
        # Check if mapped to BNS or IPC
        bns_eq: str | None = None
        # Try resolving as IPC -> BNS
        resolved = resolve_provision("IPC", num, StatutoryEra.NEW_2023)
        if resolved:
            bns_eq = f"BNS §{resolved.target_section}"
            statute_inferred = "IPC"
        else:
            # Check CrPC -> BNSS
            crpc_res = resolve_provision("CrPC", num, StatutoryEra.NEW_2023)
            if crpc_res:
                bns_eq = f"BNSS §{crpc_res.target_section}"
                statute_inferred = "CrPC"
            else:
                statute_inferred = "BNS / Statute"

        entities.sections.append(
            SectionEntity(
                raw_mention=f"धारा {num}",
                statute_inferred=statute_inferred,
                section_number=num,
                bns_equivalent=bns_eq,
            )
        )

    return entities


def process_hindi_legal_document(text: str) -> HindiProcessingResult:
    has_hindi = is_devanagari_text(text)
    doc_type = classify_hindi_document_type(text)
    entities = extract_hindi_legal_entities(text)

    predicted_bns: list[str] = []
    for s in entities.sections:
        if s.bns_equivalent:
            predicted_bns.append(s.bns_equivalent)

    summary = (
        f"दस्तावेज प्रकार: {get_hindi_type_label(doc_type)}। "
        f"पहचानी गई धाराएं: {', '.join([s.section_number for s in entities.sections]) if entities.sections else 'सामान्य'}। "
        f"{f'थाना: {entities.police_station}।' if entities.police_station else ''}"
    )

    return HindiProcessingResult(
        has_hindi_content=has_hindi,
        document_type=doc_type,
        document_type_hindi=get_hindi_type_label(doc_type),
        entities=entities,
        predicted_bns_sections=predicted_bns,
        summary_hindi=summary,
    )
