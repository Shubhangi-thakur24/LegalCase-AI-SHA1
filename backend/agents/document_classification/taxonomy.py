from enum import Enum
from typing import Dict, List


class LegalDocumentCategory(str, Enum):
    FIR_OR_COMPLAINT = "fir_or_complaint"
    CHARGE_SHEET = "charge_sheet"
    BAIL_APPLICATION = "bail_application"
    PLEADING_PETITION = "pleading_petition"
    WRITTEN_STATEMENT_REPLY = "written_statement_reply"
    COURT_ORDER_JUDGMENT = "court_order_judgment"
    WITNESS_DEPOSITION = "witness_deposition"
    EVIDENCE_FORENSIC_EXHIBIT = "evidence_forensic_exhibit"
    AFFIDAVIT_VAKALATNAMA = "affidavit_vakalatnama"
    LEGAL_NOTICE = "legal_notice"
    CLIENT_HANDWRITTEN_NOTE = "client_handwritten_note"
    STATUTE_OR_PRECEDENT = "statute_or_precedent"
    OTHER = "other"


BILINGUAL_KEYWORDS: Dict[LegalDocumentCategory, List[str]] = {
    LegalDocumentCategory.FIR_OR_COMPLAINT: [
        "first information report", "f.i.r", "section 173 bnss", "section 154 crpc",
        "प्रथम सूचना रिपोर्ट", "थाना", "शिकायत पत्र", "परिवाद",
    ],
    LegalDocumentCategory.CHARGE_SHEET: [
        "charge sheet", "final report", "section 193 bnss", "section 173(2) crpc",
        "आरोप पत्र", "अंतिम प्रतिवेदन", "चालान",
    ],
    LegalDocumentCategory.BAIL_APPLICATION: [
        "anticipatory bail", "regular bail", "section 482 bnss", "section 483 bnss",
        "section 438 crpc", "section 439 crpc", "जमानत याचिका", "अग्रिम जमानत",
    ],
    LegalDocumentCategory.PLEADING_PETITION: [
        "writ petition", "special leave petition", "civil suit", "plaint",
        "रिट याचिका", "वाद पत्र", "याचिकाकर्ता",
    ],
    LegalDocumentCategory.WRITTEN_STATEMENT_REPLY: [
        "written statement", "counter affidavit", "rejoinder", "reply on behalf of",
        "लिखित कथन", "प्रतिशपथ पत्र", "जवाब दावा",
    ],
    LegalDocumentCategory.COURT_ORDER_JUDGMENT: [
        "order", "judgment", "coram", "hon'ble justice", "disposed of",
        "आदेश", "निर्णय", "माननीय न्यायमूर्ति",
    ],
    LegalDocumentCategory.WITNESS_DEPOSITION: [
        "examination-in-chief", "cross-examination", "pw-", "dw-", "statement of witness",
        "मुख्य परीक्षण", "प्रतिपरीक्षण", "गवाह का बयान",
    ],
    LegalDocumentCategory.EVIDENCE_FORENSIC_EXHIBIT: [
        "forensic science laboratory", "fsl report", "post mortem", "panchnama",
        "section 63 bsa", "65b certificate", "पंचनामा", "विधि विज्ञान प्रयोगशाला",
    ],
    LegalDocumentCategory.AFFIDAVIT_VAKALATNAMA: [
        "affidavit", "vakalatnama", "solemnly affirm", "verification",
        "शपथ पत्र", "वकालतनामा", "सत्यापन",
    ],
    LegalDocumentCategory.LEGAL_NOTICE: [
        "legal notice", "cease and desist", "section 138", "demand notice",
        "विधिक सूचना", "कानूनी नोटिस",
    ],
}