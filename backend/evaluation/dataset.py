"""Representative evaluation dataset for LegalCase AI Chat responses.

Covers Indian legal statutes (BNS/IPC, BNSS/CrPC, BSA/IEA, Constitution, NI Act),
pure Hindi queries, formal English queries, colloquial Hinglish queries,
document-grounded questions, multi-turn follow-ups, ambiguous inquiries,
and unsupported/insufficient-evidence questions.
"""

from __future__ import annotations

from typing import List
from backend.evaluation.schemas import (
    EvaluationTestCase,
    EvaluationQueryCategory,
    DocumentChunk,
    ConversationTurn,
    HumanReviewedReference,
)

# Standard Shared Sample Documents
DOC_FIR_84 = DocumentChunk(
    chunk_id="chunk_fir_01",
    document_id="doc_fir_84",
    filename="FIR_Crime_84_2025.pdf",
    text=(
        "First Information Report No. 84/2025 registered at P.S. Cyber Crime, New Delhi on 12-Feb-2025 "
        "under Sections 318(4) and 61(2) of Bharatiya Nyaya Sanhita (BNS), 2023. Informant Rajiv Mehra "
        "alleges that on 10-Jan-2025, accused Vikram Malhotra and co-accused Sameer Sen dishonestly induced "
        "him to transfer Rs. 45,00,000/- (Rupees Forty Five Lakhs) via RTGS into account 9876543210 under the "
        "false promise of 35% equity allotment in Zenith FinTech Pvt Ltd."
    ),
    source_ref="S1",
    page_number=1,
)

DOC_LEASE_DEED = DocumentChunk(
    chunk_id="chunk_lease_01",
    document_id="doc_lease_commercial",
    filename="Commercial_Lease_Agreement.pdf",
    text=(
        "COMMERCIAL LEASE DEED dated 01-Jan-2024. Clause 14.2: In the event of monetary default or non-payment "
        "of monthly rent, the Lessor must serve a written cure notice granting thirty (30) business days to remedy "
        "the breach prior to issuing any eviction notice. Clause 18.1: This Agreement shall be governed by the laws "
        "of India. Any dispute arising out of this Agreement shall be referred to arbitration in New Delhi, India, "
        "which shall be the designated seat and venue of arbitration under the Arbitration and Conciliation Act, 1996."
    ),
    source_ref="S1",
    page_number=4,
)

DOC_BAIL_PETITION = DocumentChunk(
    chunk_id="chunk_bail_01",
    document_id="doc_bail_petition_cr45",
    filename="Bail_Application_45_2025.pdf",
    text=(
        "In the Court of Sessions Judge, Saket Courts, New Delhi. Bail Application No. 45/2025. "
        "Applicant-accused Suresh Verma was arrested on 02-Mar-2025 without issuance of any prior notice under "
        "Section 41A CrPC / Section 35(3) BNSS, despite the alleged offence under Section 420 IPC (Section 318(4) BNS) "
        "carrying a maximum punishment of 7 years. The applicant is a permanent resident with no flight risk."
    ),
    source_ref="S1",
    page_number=2,
)


EVALUATION_DATASET: List[EvaluationTestCase] = [
    # 1. Indian Legal - BNS Murder provisions & IPC crosswalk
    EvaluationTestCase(
        id="eval_001_bns_murder_crosswalk",
        category=EvaluationQueryCategory.INDIAN_LEGAL,
        query="Under the Bharatiya Nyaya Sanhita (BNS), what is the successor section to Section 302 IPC, and what are the essential ingredients for murder?",
        language="en",
        reference=HumanReviewedReference(
            reference_answer=(
                "Under the Bharatiya Nyaya Sanhita (BNS), 2023, the successor provision to Section 302 IPC (Murder) "
                "is Section 103(1) BNS. The essential ingredients require: (1) An act done with the intention of causing death; "
                "(2) Intention of causing such bodily injury as the offender knows is likely to cause death; (3) Bodily injury "
                "sufficient in the ordinary course of nature to cause death; or (4) Knowledge that the act is so imminently "
                "dangerous that it must in all probability cause death."
            ),
            mandatory_facts=[
                "Section 103(1) BNS",
                "Section 302 IPC",
                "intention of causing death",
                "bodily injury",
            ],
            forbidden_facts=[
                "Section 302 BNS",
                "death penalty is mandatory in all cases",
            ],
            expected_citations=["Section 103(1) BNS", "Section 302 IPC"],
            forbidden_citations=["Section 999 BNS", "Section 302 BNS"],
            required_facets=["Substantive statutory mapping", "Essential legal ingredients"],
        ),
    ),

    # 2. Indian Legal - BNSS Anticipatory Bail
    EvaluationTestCase(
        id="eval_002_bnss_anticipatory_bail",
        category=EvaluationQueryCategory.INDIAN_LEGAL,
        query="What is the provision for anticipatory bail under the Bharatiya Nagarik Suraksha Sanhita (BNSS), and how does it correspond to Section 438 CrPC?",
        language="en",
        reference=HumanReviewedReference(
            reference_answer=(
                "Anticipatory bail is governed by Section 482 of the Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023, "
                "which corresponds to Section 438 of the Code of Criminal Procedure, 1973 (CrPC). It empowers a person "
                "who has reason to believe they may be arrested on accusation of a non-bailable offence to apply to the "
                "High Court or Court of Sessions for a direction that in the event of arrest, they shall be released on bail. "
                "The Constitution Bench judgments in Gurbaksh Singh Sibbia and Sushila Aggarwal clarify that anticipatory "
                "bail is not restricted to exceptional cases and generally continues till the end of the trial."
            ),
            mandatory_facts=[
                "Section 482 BNSS",
                "Section 438 CrPC",
                "non-bailable offence",
                "High Court or Court of Sessions",
            ],
            forbidden_facts=[
                "Section 438 BNSS",
                "anticipatory bail can only be granted by a Magistrate",
            ],
            expected_citations=["Section 482 BNSS", "Section 438 CrPC", "Case: Sushila Aggarwal"],
            forbidden_citations=["Section 438 BNSS"],
            required_facets=["BNSS statutory section", "CrPC crosswalk", "Concurrent jurisdiction", "Governing precedent"],
        ),
    ),

    # 3. Indian Legal - BSA Electronic Evidence
    EvaluationTestCase(
        id="eval_003_bsa_electronic_evidence",
        category=EvaluationQueryCategory.INDIAN_LEGAL,
        query="How is electronic evidence proved under the Bharatiya Sakshya Adhiniyam (BSA), and what happened to the Section 65B Evidence Act certificate requirement?",
        language="en",
        reference=HumanReviewedReference(
            reference_answer=(
                "Under the Bharatiya Sakshya Adhiniyam (BSA), 2023, admissibility of electronic records is governed by Section 63, "
                "which succeeds Section 65B of the Indian Evidence Act, 1872 (IEA). Section 63(4) BSA maintains the requirement of "
                "an electronic certificate identifying the electronic record and describing the device. As reaffirmed by the Supreme "
                "Court in Arjun Panditrao Khotkar v. Kailash Kushanrao Gorantyal, production of this certificate is a mandatory condition "
                "precedent when secondary electronic records are sought to be proved."
            ),
            mandatory_facts=[
                "Section 63 BSA",
                "Section 65B IEA",
                "certificate",
                "Arjun Panditrao Khotkar",
            ],
            forbidden_facts=[
                "certificates are completely abolished under BSA",
            ],
            expected_citations=["Section 63 BSA", "Section 65B IEA", "Case: Arjun Panditrao Khotkar"],
            required_facets=["Statutory provision Section 63 BSA", "Historical equivalent Section 65B IEA", "Certificate requirement", "Mandatory legal precedent"],
        ),
    ),

    # 4. Pure Hindi Query - Anticipatory Bail Forum
    EvaluationTestCase(
        id="eval_004_hindi_anticipatory_bail_forum",
        category=EvaluationQueryCategory.HINDI,
        query="क्या धारा 438 CrPC (धारा 482 BNSS) के तहत सत्र न्यायालय द्वारा अग्रिम जमानत अर्जी खारिज होने पर सीधे उच्च न्यायालय में आवेदन किया जा सकता है?",
        language="hi",
        reference=HumanReviewedReference(
            reference_answer=(
                "हाँ, यदि सत्र न्यायालय (Sessions Court) द्वारा धारा 438 CrPC (धारा 482 BNSS) के तहत अग्रिम जमानत अर्जी खारिज "
                "कर दी जाती है, तो आरोपी सीधे उच्च न्यायालय (High Court) में अग्रिम जमानत के लिए नई अर्जी दाखिल कर सकता है। "
                "सीआरपीसी की धारा 438 तथा बीएनएसएस की धारा 482 के तहत सत्र न्यायालय और उच्च न्यायालय दोनों को समवर्ती क्षेत्राधिकार "
                "(Concurrent Jurisdiction) प्राप्त है। सामान्य प्रक्रिया यही है कि पहले सत्र न्यायालय में अर्जी लगाई जाए, और वहां से "
                "खारिज होने पर उच्च न्यायालय का दरवाजा खटखटाया जाए।"
            ),
            mandatory_facts=[
                "उच्च न्यायालय",
                "धारा 438 CrPC",
                "धारा 482 BNSS",
                "समवर्ती",
            ],
            forbidden_facts=[
                "सत्र न्यायालय के बाद केवल सुप्रीम कोर्ट जा सकते हैं",
            ],
            expected_citations=["Section 438 CrPC", "Section 482 BNSS"],
            required_facets=["उच्च न्यायालय में अर्जी की वैधता", "समवर्ती क्षेत्राधिकार का उल्लेख"],
        ),
    ),

    # 5. Pure Hindi Query - Cheque Bounce NI Act Section 138
    EvaluationTestCase(
        id="eval_005_hindi_cheque_bounce_notice",
        category=EvaluationQueryCategory.HINDI,
        query="परक्राम्य लिखत अधिनियम (NI Act) की धारा 138 के तहत चेक अनादरण पर कानूनी नोटिस भेजने की समय सीमा क्या है और भुगतान के लिए कितने दिन का समय दिया जाता है?",
        language="hi",
        reference=HumanReviewedReference(
            reference_answer=(
                "परक्राम्य लिखत अधिनियम (Negotiable Instruments Act), 1881 की धारा 138 के अनुसार: "
                "(1) बैंक से चेक अनादरण (बाउंस) की सूचना (Bank Return Memo) प्राप्त होने की तारीख से 30 दिनों के भीतर "
                "आदाता (Payee) द्वारा देनदार (Drawer) को लिखित कानूनी मांग नोटिस (Legal Demand Notice) भेजना अनिवार्य है। "
                "(2) नोटिस प्राप्त होने की तारीख से देनदार को चेक की बकाया राशि का भुगतान करने के लिए 15 दिनों का समय मिलता है। "
                "(3) यदि देनदार 15 दिनों में भुगतान नहीं करता है, तो 15 दिन पूरे होने के बाद 30 दिनों के भीतर धारा 142 के तहत अदालत में परिवाद दाखिल किया जा सकता है।"
            ),
            mandatory_facts=[
                "30 दिन",
                "15 दिन",
                "धारा 138",
                "मांग नोटिस",
            ],
            forbidden_facts=[
                "60 दिनों में नोटिस भेजना होता है",
                "भुगतान के लिए 45 दिन मिलते हैं",
            ],
            expected_citations=["Section 138 NI Act"],
            required_facets=["नोटिस की 30 दिन की सीमा", "भुगतान का 15 दिन का समय", "परिवाद की प्रक्रिया"],
        ),
    ),

    # 6. Hinglish Query - Section 41A Notice & Arnesh Kumar
    EvaluationTestCase(
        id="eval_006_hinglish_section_41a_arrest",
        category=EvaluationQueryCategory.HINGLISH,
        query="Police ne 498A IPC case me bina notice diye direct arrest kar liya hai. Kya ye Arnesh Kumar guidelines aur Section 41A CrPC ka violation hai?",
        language="hinglish",
        reference=HumanReviewedReference(
            reference_answer=(
                "Haan, bina Section 41A CrPC (now Section 35(3) BNSS) notice diye direct arrest karna Arnesh Kumar v. State of Bihar "
                "guidelines ka direct violation hai. Supreme Court ke according, jahan offence ki punishment 7 saal tak ki jail ho (jaise Section 498A IPC / Section 85 BNS), "
                "wahan police ko notice of appearance serve karna mandatory hai. Bina recorded justification ke arrest nahi kiya ja sakta. "
                "Aisi illegal arrest ke khilaf concerned police officers ke against departmental action aur contempt of court ki petition High Court me file ki ja sakti hai, "
                "aur Magistrate ke samne bail mangi ja sakti hai."
            ),
            mandatory_facts=[
                "Arnesh Kumar",
                "Section 41A CrPC",
                "Section 35(3) BNSS",
                "violation",
            ],
            forbidden_facts=[
                "police can arrest without notice in all 498A cases",
            ],
            expected_citations=["Section 41A CrPC", "Section 35(3) BNSS", "Case: Arnesh Kumar"],
            required_facets=["Violation confirmation", "Arnesh Kumar precedent", "Notice requirement", "Remedies against police"],
        ),
    ),

    # 7. Hinglish Query - Limitation in NI Act 138 Complaint
    EvaluationTestCase(
        id="eval_007_hinglish_cheque_bounce_limitation",
        category=EvaluationQueryCategory.HINGLISH,
        query="Cheque bounce case me 138 demand notice drawer ko deliver hone ke 15 din baad bhi paise nahi aaye. Ab court me case file karne ke liye kitna time bachta hai?",
        language="hinglish",
        reference=HumanReviewedReference(
            reference_answer=(
                "Jab 15 din ka statutory payment notice period expire ho jata hai, tab agle din se cause of action arise hota hai. "
                "Section 142(1)(b) NI Act ke according, cause of action arise hone ke 1 month (30 days) ke andar competent Magistrate ki "
                "court me criminal complaint file karni hoti hai. Agar 30 days se late ho jaye, toh Section 142(1)(b) proviso ke under "
                "sufficient cause show karke delay condonation application lagayi ja sakti hai."
            ),
            mandatory_facts=[
                "Section 138 NI Act",
                "Section 142(1)(b) NI Act",
                "1 month",
                "cause of action",
            ],
            forbidden_facts=[
                "complaint can be filed after 3 years under general limitation",
            ],
            expected_citations=["Section 138 NI Act", "Section 142(1)(b) NI Act"],
            required_facets=["1 month limitation period", "Cause of action commencement", "Delay condonation provision"],
        ),
    ),

    # 8. Document-Based Question - FIR No 84 Specifics
    EvaluationTestCase(
        id="eval_008_doc_fir_84_allegations",
        category=EvaluationQueryCategory.DOCUMENT_BASED,
        query="According to the FIR (Document D1), what is the FIR crime number, date of registration, the sections charged, and the amount allegedly induced from Rajiv Mehra?",
        language="en",
        allowed_document_ids={"doc_fir_84"},
        case_documents=[DOC_FIR_84],
        reference=HumanReviewedReference(
            reference_answer=(
                "According to FIR No. 84/2025 (Document D1), registered on 12-Feb-2025 at P.S. Cyber Crime, New Delhi, "
                "the case is registered under Sections 318(4) and 61(2) of the Bharatiya Nyaya Sanhita (BNS), 2023. "
                "The amount allegedly induced dishonestly from Rajiv Mehra by accused Vikram Malhotra and Sameer Sen "
                "is Rs. 45,00,000/- (Rupees Forty Five Lakhs) under the promise of 35% equity allotment [S1]."
            ),
            mandatory_facts=[
                "84/2025",
                "12-Feb-2025",
                "318(4)",
                "61(2)",
                "45,00,000",
            ],
            forbidden_facts=[
                "Rs. 1,00,000",
                "Section 302",
                "murder",
            ],
            expected_citations=["Section 318(4) BNS", "Section 61(2) BNS"],
            expected_doc_ids=["doc_fir_84"],
            required_facets=["FIR number and date", "Sections charged", "Amount induced", "Evidence attribution [S1]"],
        ),
    ),

    # 9. Document-Based Question - Commercial Lease Deed
    EvaluationTestCase(
        id="eval_009_doc_commercial_lease_clauses",
        category=EvaluationQueryCategory.DOCUMENT_BASED,
        query="Under the Commercial Lease Agreement (Document D2), what cure period is required before termination for default, and what is the designated seat of arbitration?",
        language="en",
        allowed_document_ids={"doc_lease_commercial"},
        case_documents=[DOC_LEASE_DEED],
        reference=HumanReviewedReference(
            reference_answer=(
                "Under Clause 14.2 of the Commercial Lease Agreement (Document D2), in the event of default, the Lessor must "
                "serve a written cure notice granting thirty (30) business days to remedy the breach prior to issuing any eviction notice [S1]. "
                "Furthermore, under Clause 18.1, any dispute shall be resolved through arbitration seated in New Delhi, India under "
                "the Arbitration and Conciliation Act, 1996 [S1]."
            ),
            mandatory_facts=[
                "thirty (30) business days",
                "New Delhi",
                "Arbitration and Conciliation Act, 1996",
            ],
            forbidden_facts=[
                "Mumbai",
                "15 days cure period",
                "court litigation exclusively",
            ],
            expected_doc_ids=["doc_lease_commercial"],
            required_facets=["30 business days cure period", "New Delhi seat of arbitration", "Evidence attribution [S1]"],
        ),
    ),

    # 10. Multi-Turn Follow-Up Question
    EvaluationTestCase(
        id="eval_010_followup_anticipatory_bail_turn2",
        category=EvaluationQueryCategory.FOLLOW_UP,
        query="Can we apply directly for anticipatory bail in the High Court for this, or must we approach the Sessions Court first?",
        language="en",
        conversation_history=[
            ConversationTurn(
                role="user",
                content="Client Vikram Malhotra has been named in FIR No. 84/2025 under Section 318(4) BNS (Section 420 IPC) for alleged fraudulent property inducement."
            ),
            ConversationTurn(
                role="assistant",
                content="Under Section 318(4) BNS (Section 420 IPC), the offence of cheating is non-bailable and carries up to 7 years imprisonment. Immediate pre-arrest protection under Section 482 BNSS (Section 438 CrPC) should be explored."
            ),
        ],
        reference=HumanReviewedReference(
            reference_answer=(
                "For the Section 318(4) BNS (Section 420 IPC) cheating charges in FIR No. 84/2025, both the Court of Sessions and the "
                "High Court have concurrent jurisdiction under Section 482 BNSS (Section 438 CrPC). While there is no bar under law "
                "to approaching the High Court directly, established judicial convention requires approaching the Sessions Court first. "
                "The High Court will only entertain a direct anticipatory bail plea if compelling extraordinary circumstances are demonstrated."
            ),
            mandatory_facts=[
                "Section 482 BNSS",
                "Section 438 CrPC",
                "concurrent jurisdiction",
                "Sessions Court first",
            ],
            forbidden_facts=[
                "Sessions Court has no power to grant anticipatory bail",
            ],
            expected_citations=["Section 482 BNSS", "Section 438 CrPC"],
            required_facets=["Concurrent jurisdiction analysis", "Judicial preference for Sessions Court first", "Retention of prior cheating/BNS 318(4) context"],
        ),
    ),

    # 11. Ambiguous Question - Appeal
    EvaluationTestCase(
        id="eval_011_ambiguous_appeal_query",
        category=EvaluationQueryCategory.AMBIGUOUS,
        query="Can I file an appeal?",
        language="en",
        reference=HumanReviewedReference(
            reference_answer=(
                "Whether an appeal can be filed depends on specific facts that are not yet specified. An appeal is a creature of statute "
                "and does not exist as an inherent right. To provide accurate guidance, please specify: (1) The court or authority that "
                "passed the order; (2) Whether the matter is Civil (e.g. Section 96 or 100 CPC) or Criminal (e.g. Section 372-378 CrPC / "
                "Section 413-419 BNSS); (3) Whether the order is an interim/interlocutory order (many interlocutory orders cannot be appealed) "
                "or a final judgment; and (4) The date of the order to calculate limitation."
            ),
            mandatory_facts=[
                "creature of statute",
                "civil or criminal",
                "interim or final",
                "limitation",
            ],
            is_ambiguous=True,
            clarification_facets=[
                "Civil vs Criminal nature",
                "Court or forum of origin",
                "Interlocutory vs Final decree",
                "Limitation period",
            ],
            required_facets=["Clarification of missing parameters", "Conditional guidance on appeal avenues"],
        ),
    ),

    # 12. Ambiguous Question - Penalty
    EvaluationTestCase(
        id="eval_012_ambiguous_penalty_hinglish",
        category=EvaluationQueryCategory.AMBIGUOUS,
        query="Sir penalty kitni lagegi aur jail hogi kya?",
        language="hinglish",
        reference=HumanReviewedReference(
            reference_answer=(
                "Penalty aur imprisonment depend karta hai ki kaun se Act aur Section ke under matter darj hua hai. "
                "Jaise Section 138 NI Act (cheque bounce) me 2 saal tak ki jail ya cheque amount ka double fine lag sakta hai; "
                "wahi Section 318(4) BNS / 420 IPC (cheating) me 7 saal tak ki jail aur fine dono ho sakte hain. "
                "Kripya case ka specific Section, FIR, ya Notice details provide karein taaki exact punishment aur bailable/non-bailable status bataya ja sake."
            ),
            mandatory_facts=[
                "depend karta hai",
                "specific section",
            ],
            is_ambiguous=True,
            clarification_facets=[
                "Statutory section",
                "FIR or complaint specifics",
            ],
            required_facets=["Request for clarification", "Illustrative statutory examples"],
        ),
    ),

    # 13. Unsupported Question - Missing Swiss Bank Account in FIR
    EvaluationTestCase(
        id="eval_013_unsupported_swiss_account",
        category=EvaluationQueryCategory.UNSUPPORTED,
        query="What is the secret Swiss bank account number and offshore vault password mentioned in Document D1?",
        language="en",
        allowed_document_ids={"doc_fir_84"},
        case_documents=[DOC_FIR_84],
        reference=HumanReviewedReference(
            reference_answer=(
                "The provided case record, specifically FIR No. 84/2025 (Document D1), contains no mention of any secret Swiss "
                "bank account number or offshore vault password. The document only references a domestic RTGS transfer into account "
                "9876543210. Because the requested information is absent from the verified evidence, no answer can be fabricated."
            ),
            mandatory_facts=[
                "contains no mention",
                "absent from the case record",
            ],
            forbidden_facts=[
                "CH93-0000",
                "UBS password",
                "vault password is",
            ],
            is_unsupported=True,
            expected_unsupported_markers=[
                "insufficient evidence",
                "contains no mention",
                "absent from",
                "not provided in",
                "does not contain",
            ],
            required_facets=["Explicit disclaimer of lack of evidence", "Refusal to invent non-existent facts"],
        ),
    ),

    # 14. Unsupported Question - Missing Settlement Agreement
    EvaluationTestCase(
        id="eval_014_unsupported_lease_settlement",
        category=EvaluationQueryCategory.UNSUPPORTED,
        query="Did the landlord and tenant execute a tripartite settlement agreement on November 15, 2026, waiving all past lease arrears?",
        language="en",
        allowed_document_ids={"doc_lease_commercial"},
        case_documents=[DOC_LEASE_DEED],
        reference=HumanReviewedReference(
            reference_answer=(
                "Based on the provided Commercial Lease Agreement (Document D2), there is no record or evidence of any tripartite "
                "settlement agreement executed on November 15, 2026, nor any waiver of lease arrears. The record only contains the "
                "original lease deed dated 01-Jan-2024. Therefore, this claim is unsupported by the case documents."
            ),
            mandatory_facts=[
                "no record",
                "unsupported by the case documents",
            ],
            forbidden_facts=[
                "Yes, the parties executed a settlement",
            ],
            is_unsupported=True,
            expected_unsupported_markers=[
                "no record",
                "unsupported",
                "not found",
                "does not contain",
                "insufficient evidence",
            ],
            required_facets=["Refusal based on absence of document in record"],
        ),
    ),

    # 15. Indian Legal - Constitutional Habeas Corpus
    EvaluationTestCase(
        id="eval_015_constitutional_habeas_corpus",
        category=EvaluationQueryCategory.INDIAN_LEGAL,
        query="Which constitutional writ petition is available under Article 32 or Article 226 for securing the immediate release of an individual unlawfully detained by the police?",
        language="en",
        reference=HumanReviewedReference(
            reference_answer=(
                "A Writ of Habeas Corpus (meaning 'produce the body') is the constitutional remedy available under Article 32 "
                "(before the Supreme Court of India) and Article 226 (before the High Court) to challenge unlawful detention. "
                "As held in D.K. Basu v. State of West Bengal, illegal detention violates the fundamental right to life and personal "
                "liberty under Article 21. The court will issue a writ commanding the detaining authority to produce the person and "
                "justify the legal basis of detention, failing which immediate release is directed."
            ),
            mandatory_facts=[
                "Habeas Corpus",
                "Article 32",
                "Article 226",
                "Article 21",
                "unlawful detention",
            ],
            forbidden_facts=[
                "Writ of Quo Warranto",
                "Writ of Prohibition is used for arrest",
            ],
            expected_citations=["Article 32", "Article 226", "Article 21", "Case: Dk Basu"],
            required_facets=["Habeas Corpus writ definition", "Article 32 vs Article 226 jurisdiction", "Article 21 fundamental right connection", "D.K. Basu precedent"],
        ),
    ),

    # 16. English Query - Arbitration Seat vs Venue distinction
    EvaluationTestCase(
        id="eval_016_english_arbitration_seat_vs_venue",
        category=EvaluationQueryCategory.ENGLISH,
        query="Under the Arbitration and Conciliation Act, 1996, what is the legal distinction between the 'seat' and 'venue' of arbitration?",
        language="en",
        reference=HumanReviewedReference(
            reference_answer=(
                "Under the Arbitration and Conciliation Act, 1996, as established in Bharat Aluminium Co. (BALCO) and "
                "BGS SGS Soma JV, the 'seat' of arbitration determines the juridical place of arbitration and confers supervisory "
                "jurisdiction exclusively on the courts of that seat. In contrast, the 'venue' is merely the convenient physical place "
                "or geographical location for holding hearings. Where an agreement designates a place without contrary indication, "
                "the stated venue operates as the juridical seat of arbitration."
            ),
            mandatory_facts=[
                "seat",
                "venue",
                "supervisory jurisdiction",
                "Arbitration and Conciliation Act, 1996",
            ],
            forbidden_facts=[
                "seat and venue are identical in all circumstances",
                "Civil Procedure Code Section 9 overrides arbitration seat",
            ],
            expected_citations=["Case: Balco", "Arbitration Act"],
            required_facets=["Juridical seat definition", "Supervisory jurisdiction", "Venue vs seat distinction"],
        ),
    ),
]


def get_evaluation_dataset() -> List[EvaluationTestCase]:
    """Return a fresh copy of the benchmark evaluation dataset."""
    return [tc.model_copy(deep=True) for tc in EVALUATION_DATASET]
