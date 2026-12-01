from __future__ import annotations

from backend.services.pleadings.templates import (
    PleadingTemplate,
    Clause,
    ClauseType,
    PleadingType,
    PLEADING_TEMPLATES,
)

# =============================================================================
# WRITTEN STATEMENT (Order VIII CPC)
# =============================================================================

WRITTEN_STATEMENT_TEMPLATE = PleadingTemplate(
    pleading_type=PleadingType.WRITTEN_STATEMENT,
    name="Written Statement (Order VIII CPC)",
    description="Defendant's written statement in a civil suit under Order VIII CPC",
    court_types=["Civil Court", "District Court", "High Court (Original Side)"],
    mandatory_clauses=[
        ClauseType.CAUSE_TITLE,
        ClauseType.JURISDICTION,
        ClauseType.PARTIES,
        ClauseType.FACTS,
        ClauseType.GROUNDS,
        ClauseType.PRAYER,
        ClauseType.VERIFICATION,
    ],
    optional_clauses=[
        ClauseType.LIMITATION,
        ClauseType.ANNEXURES,
    ],
    clauses=[
        Clause(
            clause_type=ClauseType.CAUSE_TITLE,
            title="Cause Title",
            content=(
                "IN THE COURT OF ${court_name} AT ${court_location}\n"
                "Civil Suit No. ${suit_number} of ${year}\n\n"
                "${plaintiff_name} ... Plaintiff\n"
                "versus\n"
                "${defendant_name} ... Defendant"
            ),
            required=True,
            order=1,
            statutory_basis="Order VI Rule 1 CPC",
        ),
        Clause(
            clause_type=ClauseType.JURISDICTION,
            title="Jurisdiction & Valuation",
            content=(
                "The Plaintiff values the suit at Rs. ${valuation} for the purposes of "
                "jurisdiction and court fees.\n\n"
                "This Hon'ble Court has pecuniary jurisdiction as the suit value "
                "falls within its prescribed limits. Territorial jurisdiction lies as "
                "the cause of action arose at ${cause_location} and/or the Defendant "
                "resides/carries on business at ${defendant_address}."
            ),
            required=True,
            order=2,
            statutory_basis="Section 15-20 CPC; Court Fees Act",
        ),
        Clause(
            clause_type=ClauseType.PARTIES,
            title="Parties & Capacity",
            content=(
                "1. The Plaintiff, ${plaintiff_name}, aged about ${plaintiff_age} years, "
                "son/daughter of ${plaintiff_father}, residing at ${plaintiff_address}, "
                "is the lawful owner/possessor of the suit property.\n\n"
                "2. The Defendant, ${defendant_name}, aged about ${defendant_age} years, "
                "son/daughter of ${defendant_father}, residing at ${defendant_address}, "
                "is the person against whom the relief is claimed.\n\n"
                "Both parties are competent to sue and be sued under Order XXX CPC."
            ),
            required=True,
            order=3,
            statutory_basis="Order I Rule 1, Order XXX CPC",
        ),
        Clause(
            clause_type=ClauseType.FACTS,
            title="Facts of the Case",
            content=(
                "1. ${fact_1}\n"
                "2. ${fact_2}\n"
                "3. ${fact_3}\n"
                "4. ${fact_4}\n"
                "5. ${fact_5}\n"
                "[State all material facts concisely in numbered paragraphs]"
            ),
            required=True,
            order=5,
            statutory_basis="Order VI Rule 2 CPC",
        ),
        Clause(
            clause_type=ClauseType.GROUNDS,
            title="Grounds of Defence",
            content=(
                "A. PRELIMINARY OBJECTIONS\n"
                "1. The suit is barred by limitation under Article ${limitation_article} "
                "of the Schedule to the Limitation Act, 1963.\n"
                "2. The suit is not maintainable for want of jurisdiction - "
                "pecuniary/territorial/subject-matter.\n"
                "3. The Plaintiff has not exhausted alternative remedies.\n\n"
                "B. ON MERITS\n"
                "1. ${merit_ground_1}\n"
                "2. ${merit_ground_2}\n"
                "3. ${merit_ground_3}\n"
                "4. ${merit_ground_4}\n\n"
                "C. EQUITABLE DEFENCES\n"
                "1. Estoppel / Acquiescence / Laches\n"
                "2. The Plaintiff comes to court with unclean hands."
            ),
            required=True,
            order=6,
            statutory_basis="Order VIII Rule 2, 5 CPC; Limitation Act 1963",
        ),
        Clause(
            clause_type=ClauseType.PRAYER,
            title="Prayer",
            content=(
                "WHEREFORE, the Defendant most respectfully prays that this Hon'ble Court may be pleased to:\n\n"
                "(a) Dismiss the suit with costs.\n\n"
                "(b) In the alternative, pass such other order(s) as this Hon'ble Court "
                "may deem fit and proper in the facts and circumstances of the case.\n\n"
                "AND FOR THIS ACT OF KINDNESS, THE DEFENDANT SHALL EVER PRAY."
            ),
            required=True,
            order=8,
            statutory_basis="Order VI Rule 17 CPC",
        ),
        Clause(
            clause_type=ClauseType.VERIFICATION,
            title="Verification",
            content=(
                "VERIFICATION\n\n"
                "I, ${defendant_name}, the Defendant above-named, do hereby verify that "
                "the contents of paragraphs 1 to ${last_para} of the above Written Statement "
                "are true to my personal knowledge and belief, and paragraphs ${hearsay_from} "
                "to ${hearsay_to} are based on information received from ${source} "
                "and I believe them to be true.\n\n"
                "Verified at ${place} on this ${date} day of ${month}, ${year}.\n\n"
                "DEPONENT\n"
                "(${defendant_name})\n\n"
                "Identified by me,\n"
                "Advocate for the Defendant"
            ),
            required=True,
            order=9,
            statutory_basis="Order VI Rule 15 CPC; Section 199 IPC",
        ),
        Clause(
            clause_type=ClauseType.ANNEXURES,
            title="List of Documents (Annexures)",
            content=(
                "LIST OF DOCUMENTS FILED ALONG WITH WRITTEN STATEMENT\n\n"
                "1. ${annexure_1}\n"
                "2. ${annexure_2}\n"
                "3. ${annexure_3}\n"
                "4. Certified copy of ${annexure_4}\n"
                "5. Any other document as may be permitted by this Hon'ble Court."
            ),
            required=False,
            order=10,
            statutory_basis="Order XIII CPC",
        ),
        Clause(
            clause_type=ClauseType.LIMITATION,
            title="Limitation",
            content=(
                "The cause of action arose on ${cause_date}. The present Written Statement "
                "is filed within the period of limitation prescribed under Article ${article} "
                "of the Schedule to the Limitation Act, 1963, i.e., within ${period} years "
                "from ${starting_point}. Hence, the suit is not time-barred."
            ),
            required=False,
            order=11,
            statutory_basis="Limitation Act, 1963",
        ),
    ],
)

# =============================================================================
# BAIL APPLICATION - REGULAR (BNSS 480/482)
# =============================================================================

BAIL_REGULAR_TEMPLATE = PleadingTemplate(
    pleading_type=PleadingType.BAIL_APPLICATION_REGULAR,
    name="Regular Bail Application (BNSS 480/482)",
    description="Application for regular bail under Sections 480/482 BNSS (formerly CrPC 437/439)",
    court_types=["Sessions Court", "High Court", "Magistrate Court"],
    mandatory_clauses=[
        ClauseType.CAUSE_TITLE,
        ClauseType.JURISDICTION,
        ClauseType.PARTIES,
        ClauseType.FACTS,
        ClauseType.GROUNDS,
        ClauseType.PRAYER,
        ClauseType.AFFIDAVIT_VERIFICATION,
    ],
    optional_clauses=[
        ClauseType.LIMITATION,
        ClauseType.ANNEXURES,
    ],
    clauses=[
        Clause(
            clause_type=ClauseType.CAUSE_TITLE,
            title="Cause Title",
            content=(
                "IN THE ${court_name} AT ${court_location}\n"
                "Bail Application No. ${bail_number} of ${year}\n"
                "Under Sections 480/482 of the Bharatiya Nagarik Suraksha Sanhita, 2023\n\n"
                "${applicant_name} ... Applicant/Accused\n"
                "versus\n"
                "State of ${state_name} ... Respondent\n"
                "Through the Station House Officer,\n"
                "${police_station}, ${district}"
            ),
            required=True,
            order=1,
            statutory_basis="BNSS 480/482 (CrPC 437/439)",
        ),
        Clause(
            clause_type=ClauseType.JURISDICTION,
            title="Jurisdiction & Offence Classification",
            content=(
                "1. The Applicant is accused in FIR No. ${fir_number}/${year} registered at "
                "${police_station} under Sections ${bns_sections} of the Bharatiya Nyaya Sanhita, 2023.\n\n"
                "2. The offence(s) alleged are punishable with ${max_punishment}.\n\n"
                "3. The maximum punishment for the alleged offence(s) is ${max_years} years. "
                "Therefore, this Hon'ble Court has jurisdiction to grant bail under "
                "Section 480 BNSS (offences up to 7 years) / Section 482 BNSS (offences "
                "exceeding 7 years - Sessions Court/High Court).\n\n"
                "4. The Applicant was arrested on ${arrest_date} and has been in judicial "
                "custody since ${custody_date}."
            ),
            required=True,
            order=2,
            statutory_basis="BNSS 480/482; Constitution Article 21",
        ),
        Clause(
            clause_type=ClauseType.PARTIES,
            title="Parties & Status",
            content=(
                "1. The Applicant, ${applicant_name}, aged ${age} years, son/daughter of "
                "${father_name}, resident of ${address}, is a ${occupation} with no prior "
                "criminal antecedents.\n\n"
                "2. The Respondent is the State of ${state_name} represented by the SHO, "
                "${police_station}, ${district}.\n\n"
                "3. Co-accused: ${co_accused_names} (${status_of_co_accused}).\n\n"
                "4. The Applicant is not a flight risk and has deep roots in the community "
                "(family, property, employment at ${employer})."
            ),
            required=True,
            order=3,
            statutory_basis="BNSS 480/482; Arnesh Kumar v. State of Bihar",
        ),
        Clause(
            clause_type=ClauseType.FACTS,
            title="Factual Background",
            content=(
                "1. On ${incident_date}, an alleged incident occurred at ${incident_location}.\n\n"
                "2. The FIR was registered on ${fir_date} at ${police_station} under "
                "Sections ${bns_sections} BNS.\n\n"
                "3. The Applicant was arrested on ${arrest_date} ${arrest_details}.\n\n"
                "4. The charge-sheet has been ${chargesheet_status} filed.\n\n"
                "5. The investigation is ${investigation_status}.\n\n"
                "6. The Applicant has been in judicial custody for ${custody_duration} days.\n\n"
                "7. Key facts in defence: ${defence_facts}"
            ),
            required=True,
            order=4,
            statutory_basis="BNSS 480/482",
        ),
        Clause(
            clause_type=ClauseType.GROUNDS,
            title="Grounds for Bail",
            content=(
                "A. STATUTORY GROUNDS\n"
                "1. The offence(s) are bailable / the Applicant is entitled to bail as "
                "a matter of right under Section 480(1) BNSS [offence punishable < 7 years].\n\n"
                "2. Even if non-bailable, the Applicant satisfies the triple test for bail "
                "under Section 482 BNSS:\n"
                "   (a) No likelihood of fleeing from justice;\n"
                "   (b) No likelihood of tampering with evidence/witnesses;\n"
                "   (c) No likelihood of committing similar offences.\n\n"
                "B. CONSTITUTIONAL & JUDICIAL PRECEDENTS\n"
                "3. Article 21: 'Bail is the rule, jail is the exception' - "
                "Satender Kumar Antil v. CBI (2022) 10 SCC 51.\n\n"
                "4. Doctrine of Parity: Co-accused ${co_accused_released} already released "
                "on bail - State of Haryana v. Bhajan Lal.\n\n"
                "5. Section 35(3) BNSS (formerly 41A CrPC) compliance: "
                "The Applicant was not served notice before arrest for offence < 7 years - "
                "Arnesh Kumar v. State of Bihar (2014) 8 SCC 273.\n\n"
                "6. Delay in FIR: ${delay_days} days - Lalita Kumari guidelines.\n\n"
                "7. No recovery from the Applicant; no direct evidence; case based on "
                "suspicion/conjecture.\n\n"
                "8. Medical grounds: ${medical_grounds}\n\n"
                "9. Prolonged incarceration: Trial unlikely to conclude soon - "
                "Hussainara Khatoon principle."
            ),
            required=True,
            order=5,
            statutory_basis="BNSS 480/482; Article 21 Constitution; Satender Kumar Antil",
        ),
        Clause(
            clause_type=ClauseType.PRAYER,
            title="Prayer",
            content=(
                "WHEREFORE, it is most respectfully prayed that this Hon'ble Court may be pleased to:\n\n"
                "(a) Enlarge the Applicant on bail in FIR No. ${fir_number}/${year} "
                "pending trial/investigation;\n\n"
                "(b) In the alternative, grant interim bail pending final disposal;\n\n"
                "(c) Direct the SHO, ${police_station} to release the Applicant forthwith "
                "on furnishing personal bond/surety to the satisfaction of this Court;\n\n"
                "(d) Pass such other order(s) as this Hon'ble Court may deem fit and proper "
                "in the facts and circumstances of the case.\n\n"
                "AND FOR THIS ACT OF KINDNESS, THE APPLICANT SHALL EVER PRAY."
            ),
            required=True,
            order=6,
            statutory_basis="BNSS 480/482",
        ),
        Clause(
            clause_type=ClauseType.AFFIDAVIT_VERIFICATION,
            title="Affidavit & Verification",
            content=(
                "AFFIDAVIT\n\n"
                "I, ${applicant_name}, aged ${age} years, son/daughter of ${father_name}, "
                "resident of ${address}, do hereby solemnly affirm and declare as under:\n\n"
                "1. That I am the Applicant in the above bail application and am well "
                "conversant with the facts of the case.\n\n"
                "2. That the statements made in paragraphs 1 to ${last_para} of the "
                "accompanying bail application are true to my personal knowledge and "
                "belief, and the legal submissions are made on the advice of my counsel "
                "which I believe to be correct.\n\n"
                "3. That I shall not tamper with evidence or influence witnesses.\n\n"
                "4. That I shall appear before the Court and the Investigating Officer "
                "as and when required.\n\n"
                "5. That I shall not leave the jurisdiction of this Court without permission.\n\n"
                "Verified at ${place} on this ${date} day of ${month}, ${year}.\n\n"
                "DEPONENT\n\n"
                "(${applicant_name})\n\n"
                "Identified by me,\n\n"
                "Advocate for the Applicant"
            ),
            required=True,
            order=7,
            statutory_basis="Section 199 IPC; Oaths Act, 1969",
        ),
        Clause(
            clause_type=ClauseType.ANNEXURES,
            title="Annexures",
            content=(
                "ANNEXURES FILED:\n\n"
                "A-1: Copy of FIR No. ${fir_number}/${year}\n"
                "A-2: Copy of Arrest Memo / Remand Order\n"
                "A-3: Medical Report (if any)\n"
                "A-4: Copy of Co-accused Bail Order (for parity)\n"
                "A-5: Proof of Residence / Roots in Community\n"
                "A-6: Vakalatnama\n"
                "A-7: Any other relevant document"
            ),
            required=False,
            order=8,
            statutory_basis="Practice Directions",
        ),
    ],
)

# =============================================================================
# LEGAL NOTICE
# =============================================================================

LEGAL_NOTICE_TEMPLATE = PleadingTemplate(
    pleading_type=PleadingType.LEGAL_NOTICE,
    name="Legal Notice (Pre-Litigation)",
    description="Statutory legal notice under Section 80 CPC / Section 138 NI Act / General",
    court_types=["Pre-litigation", "Any Court"],
    mandatory_clauses=[
        ClauseType.CAUSE_TITLE,
        ClauseType.PARTIES,
        ClauseType.FACTS,
        ClauseType.GROUNDS,
        ClauseType.PRAYER,
    ],
    optional_clauses=[
        ClauseType.LEGAL_PROVISIONS,
        ClauseType.ANNEXURES,
    ],
    clauses=[
        Clause(
            clause_type=ClauseType.CAUSE_TITLE,
            title="Cause Title",
            content=(
                "LEGAL NOTICE\n\n"
                "FROM:\n"
                "${sender_name}\n"
                "${sender_address}\n"
                "Through Advocate: ${advocate_name}\n"
                "${advocate_address}\n"
                "${advocate_enrollment}\n\n"
                "TO:\n"
                "${recipient_name}\n"
                "${recipient_address}\n"
            ),
            required=True,
            order=1,
            statutory_basis="Section 80 CPC; Section 138 NI Act",
        ),
        Clause(
            clause_type=ClauseType.PARTIES,
            title="Parties & Capacity",
            content=(
                "1. The Sender, ${sender_name}, is ${sender_capacity}.\n\n"
                "2. The Recipient, ${recipient_name}, is ${recipient_capacity}.\n\n"
                "3. The parties are known to each other in the capacity of "
                "${relationship}."
            ),
            required=True,
            order=2,
            statutory_basis="Section 80 CPC",
        ),
        Clause(
            clause_type=ClauseType.FACTS,
            title="Statement of Facts",
            content=(
                "1. ${fact_1}\n"
                "2. ${fact_2}\n"
                "3. ${fact_3}\n"
                "4. ${fact_4}\n"
                "5. Despite repeated requests, the Recipient has failed to: ${failure_details}.\n\n"
                "6. The cause of action arose on ${cause_date} at ${cause_location}."
            ),
            required=True,
            order=3,
            statutory_basis="Section 80 CPC; Section 138 NI Act",
        ),
        Clause(
            clause_type=ClauseType.GROUNDS,
            title="Legal Grounds & Demands",
            content=(
                "A. STATUTORY BASIS\n"
                "1. Section 80 CPC - Notice before suing Government/Public Officer.\n"
                "2. Section 138 NI Act - Notice within 30 days of dishonour (if applicable).\n"
                "3. ${other_statute} - ${statute_details}.\n\n"
                "B. CONTRACTUAL / LEGAL OBLIGATIONS\n"
                "4. The Recipient is legally bound to: ${obligation_details}.\n\n"
                "C. BREACH & CONSEQUENCES\n"
                "5. The Recipient has breached: ${breach_details}.\n\n"
                "6. The Sender has suffered damages of Rs. ${damages}.\n\n"
                "7. The Recipient is liable for: ${liability_details}."
            ),
            required=True,
            order=4,
            statutory_basis="Section 80 CPC; Section 138 NI Act; Contract Act",
        ),
        Clause(
            clause_type=ClauseType.PRAYER,
            title="Demand & Prayer",
            content=(
                "THEREFORE, the Sender hereby calls upon the Recipient to:\n\n"
                "(a) ${demand_1} within ${days_1} days of receipt of this notice;\n\n"
                "(b) ${demand_2} within ${days_2} days;\n\n"
                "(c) Pay Rs. ${amount} towards damages/costs;\n\n"
                "FAILING WHICH, the Sender shall be constrained to initiate appropriate "
                "legal proceedings (civil/criminal/both) against the Recipient in the "
                "competent court of law at ${court_location}, entirely at the Recipient's "
                "risk and cost.\n\n"
                "This notice is issued without prejudice to the Sender's rights and remedies "
                "under law. A copy of this notice is retained for record."
            ),
            required=True,
            order=5,
            statutory_basis="Section 80 CPC; Section 138 NI Act",
        ),
    ],
)


PLAINT_TEMPLATE = PleadingTemplate(
    pleading_type=PleadingType.PLAINT,
    name="Plaint (Order VII CPC)",
    description="Plaintiff's plaint in a civil suit under Order VII CPC",
    court_types=["Civil Court", "District Court", "High Court (Original Side)"],
    mandatory_clauses=[
        ClauseType.CAUSE_TITLE,
        ClauseType.JURISDICTION,
        ClauseType.PARTIES,
        ClauseType.FACTS,
        ClauseType.GROUNDS,
        ClauseType.PRAYER,
        ClauseType.VERIFICATION,
    ],
    optional_clauses=[
        ClauseType.VALUATION,
        ClauseType.LIMITATION,
        ClauseType.ANNEXURES,
        ClauseType.COURT_FEE,
    ],
    clauses=[
        Clause(
            clause_type=ClauseType.CAUSE_TITLE,
            title="Cause Title",
            content=(
                "IN THE COURT OF ${court_name} AT ${court_location}\n"
                "Civil Suit No. ${suit_number} of ${year}\n\n"
                "${plaintiff_name} ... Plaintiff\n"
                "versus\n"
                "${defendant_name} ... Defendant"
            ),
            required=True,
            order=1,
            statutory_basis="Order VI Rule 1 CPC",
        ),
        Clause(
            clause_type=ClauseType.JURISDICTION,
            title="Jurisdiction & Valuation",
            content=(
                "1. The Plaintiff values the suit at Rs. ${valuation} for jurisdiction "
                "and court fees.\n\n"
                "2. Pecuniary jurisdiction: This Court can entertain suits up to Rs. ${max_pecuniary}.\n\n"
                "3. Territorial jurisdiction: Cause of action arose at ${cause_location} / "
                "Defendant resides at ${defendant_address} / Property situated at ${property_location}.\n\n"
                "4. Subject-matter jurisdiction: This Court has jurisdiction over "
                "${subject_matter_type} disputes."
            ),
            required=True,
            order=2,
            statutory_basis="Sections 15-20 CPC; Court Fees Act",
        ),
        Clause(
            clause_type=ClauseType.PARTIES,
            title="Parties",
            content=(
                "1. The Plaintiff, ${plaintiff_name}, aged ${plaintiff_age}, "
                "s/o / d/o ${plaintiff_father}, resident of ${plaintiff_address}.\n\n"
                "2. The Defendant, ${defendant_name}, aged ${defendant_age}, "
                "s/o / d/o ${defendant_father}, resident of ${defendant_address}.\n\n"
                "3. The Plaintiff is the ${plaintiff_capacity} of the suit property/right.\n\n"
                "4. The Defendant is the ${defendant_capacity}."
            ),
            required=True,
            order=3,
            statutory_basis="Order I Rule 1 CPC",
        ),
        Clause(
            clause_type=ClauseType.FACTS,
            title="Material Facts",
            content=(
                "1. ${fact_1}\n"
                "2. ${fact_2}\n"
                "3. ${fact_3}\n"
                "4. ${fact_4}\n"
                "5. ${fact_5}\n"
                "6. Despite the Plaintiff's rights, the Defendant has: ${defendant_wrongful_act}.\n\n"
                "7. The cause of action arose on ${cause_date} at ${cause_location}."
            ),
            required=True,
            order=4,
            statutory_basis="Order VII Rule 1 CPC",
        ),
        Clause(
            clause_type=ClauseType.GROUNDS,
            title="Grounds for Relief",
            content=(
                "1. The Plaintiff has a clear legal right to: ${legal_right}.\n\n"
                "2. The Defendant is legally obligated to: ${defendant_obligation}.\n\n"
                "3. The Defendant has breached this obligation by: ${breach_details}.\n\n"
                "4. The Plaintiff is entitled to relief under:\n"
                "   (a) ${statute_1} - ${section_1}\n"
                "   (b) ${statute_2} - ${section_2}\n"
                "   (c) ${statute_3} - ${section_3}\n\n"
                "5. The suit is within limitation under Article ${article} Limitation Act.\n\n"
                "6. No previous suit/filing on the same cause of action (Section 11 CPC)."
            ),
            required=True,
            order=5,
            statutory_basis="Order VII Rule 1 CPC; Specific Relief Act",
        ),
        Clause(
            clause_type=ClauseType.PRAYER,
            title="Prayer",
            content=(
                "WHEREFORE, the Plaintiff most respectfully prays that this Hon'ble Court may be pleased to:\n\n"
                "(a) Pass a decree for ${relief_1};\n\n"
                "(b) Pass a decree for ${relief_2};\n\n"
                "(c) Award costs of this suit;\n\n"
                "(d) Grant such other and further relief(s) as this Hon'ble Court "
                "may deem fit and proper.\n\n"
                "AND FOR THIS ACT OF KINDNESS, THE PLAINTIFF SHALL EVER PRAY."
            ),
            required=True,
            order=6,
            statutory_basis="Order VII Rule 1 CPC",
        ),
        Clause(
            clause_type=ClauseType.VERIFICATION,
            title="Verification",
            content=(
                "VERIFICATION\n\n"
                "I, ${plaintiff_name}, the Plaintiff above-named, do hereby verify that "
                "the contents of paragraphs 1 to ${last_para} of the above Plaint are "
                "true to my personal knowledge and belief, and paragraphs ${hearsay_from} "
                "to ${hearsay_to} are based on information received from ${source} "
                "and I believe them to be true.\n\n"
                "Verified at ${place} on this ${date} day of ${month}, ${year}.\n\n"
                "DEPONENT\n\n"
                "(${plaintiff_name})\n\n"
                "Identified by me,\n\n"
                "Advocate for the Plaintiff"
            ),
            required=True,
            order=7,
            statutory_basis="Order VI Rule 15 CPC",
        ),
        Clause(
            clause_type=ClauseType.VALUATION,
            title="Valuation & Court Fees",
            content=(
                "The Plaintiff values the suit at Rs. ${valuation}.\n\n"
                "Court fee paid: Rs. ${court_fee_paid} (ad valorem / fixed).\n\n"
                "Process fee: Rs. ${process_fee}.\n\n"
                "Total: Rs. ${total_fees}."
            ),
            required=False,
            order=8,
            statutory_basis="Court Fees Act; Suits Valuation Act",
        ),
        Clause(
            clause_type=ClauseType.LIMITATION,
            title="Limitation",
            content=(
                "The cause of action arose on ${cause_date}. The suit is filed within "
                "${period} years under Article ${article} of the Limitation Act, 1963. "
                "Hence, the suit is not time-barred."
            ),
            required=False,
            order=9,
            statutory_basis="Limitation Act, 1963",
        ),
        Clause(
            clause_type=ClauseType.ANNEXURES,
            title="Annexures",
            content=(
                "LIST OF DOCUMENTS:\n\n"
                "1. ${annexure_1}\n"
                "2. ${annexure_2}\n"
                "3. ${annexure_3}\n"
                "4. Any other document as permitted."
            ),
            required=False,
            order=10,
            statutory_basis="Order XIII CPC",
        ),
    ],
)


AFFIDAVIT_TEMPLATE = PleadingTemplate(
    pleading_type=PleadingType.AFFIDAVIT,
    name="Affidavit (General)",
    description="General affidavit for court filings, evidence, or administrative purposes",
    court_types=["Any Court", "Oath Commissioner", "Notary"],
    mandatory_clauses=[
        ClauseType.CAUSE_TITLE,
        ClauseType.PARTIES,
        ClauseType.FACTS,
        ClauseType.AFFIDAVIT_VERIFICATION,
    ],
    optional_clauses=[
        ClauseType.ANNEXURES,
    ],
    clauses=[
        Clause(
            clause_type=ClauseType.CAUSE_TITLE,
            title="Title",
            content=(
                "AFFIDAVIT\n\n"
                "IN THE ${court_name} AT ${court_location}\n"
                "${case_type} No. ${case_number} of ${year}\n\n"
                "${deponent_name} ... Deponent"
            ),
            required=True,
            order=1,
            statutory_basis="Oaths Act, 1969; Section 199 IPC",
        ),
        Clause(
            clause_type=ClauseType.PARTIES,
            title="Deponent Details",
            content=(
                "I, ${deponent_name}, aged ${age} years, son/daughter of ${father_name}, "
                "resident of ${address}, currently ${occupation}, do hereby solemnly affirm "
                "and declare as under:"
            ),
            required=True,
            order=2,
            statutory_basis="Oaths Act, 1969",
        ),
        Clause(
            clause_type=ClauseType.FACTS,
            title="Statement of Facts",
            content=(
                "1. ${fact_1}\n"
                "2. ${fact_2}\n"
                "3. ${fact_3}\n"
                "4. ${fact_4}\n"
                "5. ${fact_5}\n"
                "[State facts in numbered paragraphs, each confined to a single fact]"
            ),
            required=True,
            order=3,
            statutory_basis="Oaths Act, 1969; Order XIX CPC",
        ),
        Clause(
            clause_type=ClauseType.AFFIDAVIT_VERIFICATION,
            title="Verification & Attestation",
            content=(
                "VERIFICATION\n\n"
                "Verified at ${place} on this ${date} day of ${month}, ${year} that the "
                "contents of the above affidavit are true to my personal knowledge and "
                "belief, and nothing material has been concealed therefrom.\n\n"
                "DEPONENT\n\n"
                "(${deponent_name})\n\n"
                "Identified by me,\n\n"
                "Advocate / Oath Commissioner / Notary\n\n"
                "SOLEMNLY AFFIRMED AND DECLARED before me by the Deponent who is "
                "identified by ${identified_by} on this ${date} day of ${month}, ${year}.\n\n"
                "OATH COMMISSIONER / NOTARY\n"
                "(Seal & Signature)"
            ),
            required=True,
            order=4,
            statutory_basis="Oaths Act, 1969; Section 199 IPC",
        ),
    ],
)

# =============================================================================
# REGISTER ALL TEMPLATES
# =============================================================================

for _template in (
    WRITTEN_STATEMENT_TEMPLATE,
    BAIL_REGULAR_TEMPLATE,
    LEGAL_NOTICE_TEMPLATE,
    PLAINT_TEMPLATE,
    AFFIDAVIT_TEMPLATE,
):
    PLEADING_TEMPLATES[_template.pleading_type] = _template