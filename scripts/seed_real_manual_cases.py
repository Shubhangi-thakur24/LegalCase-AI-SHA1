"""Seed realistic manual cases for testing Indian legal workflows.

Creates 5 authentic Indian legal matters with realistic pleadings, statutory
sections, CNR numbers, court details, parties, and document records for all
registered users.
"""

import asyncio
import os
import uuid
from datetime import date, datetime
from pathlib import Path

import asyncpg

CASES_DATA = [
    {
        "title": "State of NCT of Delhi v. Rajesh Virendra Sharma",
        "case_number": "BAIL APPLN. 1428/2026",
        "court_name": "High Court of Delhi",
        "case_type": "Criminal Appeal / Anticipatory Bail",
        "parties": "Petitioner: Rajesh Virendra Sharma (Managing Director, Apex Logistics Park Ltd.)\nRespondent: State of NCT of Delhi & Anr. (Complainant: M/s Vardhman Freight Carriers)",
        "facts": (
            "The petitioner, Rajesh Virendra Sharma, is the Managing Director of Apex Logistics Park Ltd., "
            "an infrastructure firm operating since 2014. Under a commercial Memorandum of Understanding dated 14.02.2024, "
            "the complainant deposited an advance escrow amount of Rs. 4.85 Crores towards long-term leasehold development "
            "of 120,000 sq. ft. warehousing space at Okhla Industrial Area Phase-III. Due to unnotified statutory zoning "
            "reclassification under the Draft Delhi Master Plan (MPD-2041) and subsequent tree-felling clearance delays "
            "before the National Green Tribunal, physical construction stalled between March and November 2024.\n\n"
            "Instead of invoking the arbitration clause (Clause 18) under the MoU, the complainant lodged FIR No. 204/2025 "
            "at PS Economic Offences Wing (EOW) under Section 316(2) of the Bharatiya Nyaya Sanhita, 2023 (BNS) "
            "[equivalent to Sections 406 & 420 IPC], alleging dishonest misappropriation and criminal inducement from inception. "
            "The petitioner has actively cooperated with the Investigating Officer on three separate occasions (12.11.2025, "
            "04.12.2025, and 15.01.2026), handed over all audited bank ledger extracts showing escrow funds remain intact in a "
            "scheduled commercial bank, and submitted chartered accountant certificates demonstrating absence of siphoning. "
            "No custodial interrogation is warranted."
        ),
        "legal_issues": (
            "1. Whether a purely civil dispute arising out of breach of a commercial MoU can be given the cloak of criminal breach "
            "of trust under BNS Section 316(2) / IPC Section 406/420.\n"
            "2. Applicability of landmark Supreme Court rulings in Arnesh Kumar v. State of Bihar (2014) 8 SCC 273 and Satender Kumar "
            "Antil v. CBI (2022) 10 SCC 51 regarding mandatory pre-arrest notice and restraint on mechanical arrest.\n"
            "3. Whether custodial interrogation is justified when the entire transaction is documented in registered commercial "
            "agreements and complete banking audit trails have been surrendered to the investigating agency."
        ),
        "description": "Anticipatory bail petition under Section 482 BNSS (Section 438 CrPC) arising out of commercial warehousing contract dispute.",
        "language": "en",
        "status": "ACTIVE",
        "security_level": "PRIVATE",
        "filing_date": date(2026, 1, 14),
        "incident_date": date(2025, 10, 28),
        "documents": [
            {
                "filename": "Bail_Application_Petition_U_S_482_BNSS.pdf",
                "document_type": "petition",
                "file_size": 248100,
                "text": "IN THE HIGH COURT OF DELHI AT NEW DELHI\nCRIMINAL APPELLATE JURISDICTION\nBAIL APPLN. NO. 1428 OF 2026\nIN THE MATTER OF: RAJESH VIRENDRA SHARMA ...PETITIONER VERSUS STATE OF NCT OF DELHI ...RESPONDENT\nPETITION UNDER SECTION 482 OF THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023 (BNSS) FOR GRANT OF ANTICIPATORY BAIL...",
            },
            {
                "filename": "Annexure_P1_FIR_No_204_2025_EOW.pdf",
                "document_type": "fir",
                "file_size": 115200,
                "text": "FIRST INFORMATION REPORT (Under Section 173 BNSS / Sec 154 CrPC)\nPolice Station: Economic Offences Wing, New Delhi\nFIR No: 0204/2025\nDate & Time of FIR: 28/10/2025 15:30 IST\nActs & Sections: BNS 2023 Section 316(2), Section 318(4)\nComplainant: M/s Vardhman Freight Carriers Through Authorised Signatory...",
            },
            {
                "filename": "Annexure_P2_Bank_Audited_Ledgers_Escrow.pdf",
                "document_type": "evidence",
                "file_size": 342000,
                "text": "HDFC BANK LIMITED - SPECIAL ESCROW ACCOUNT AUDIT CERTIFICATE\nAccount Name: Apex Logistics Park Ltd - Escrow Project Okhla\nBalance as on 31.12.2025: INR 4,85,42,118.00\nNo debits observed towards unauthorized third-party accounts. All interest accrued credited back to principal...",
            },
        ],
    },
    {
        "title": "Nexis Infotech Solutions Pvt. Ltd. v. Bharat Renewable Infrastructure Ltd.",
        "case_number": "COMM. ARB. PET. 89/2026",
        "court_name": "High Court of Judicature at Bombay (Commercial Division)",
        "case_type": "Commercial / Sec 9 Arbitration Act",
        "parties": "Petitioner: Nexis Infotech Solutions Pvt. Ltd. (Lead EPC Contractor)\nRespondent: Bharat Renewable Infrastructure Ltd. (Project Developer)",
        "facts": (
            "The petitioner was awarded an EPC contract dated 18.08.2023 for the design, procurement, erection, and commissioning "
            "of a 50 MW Ground-Mounted Grid-Connected Solar Photovoltaic Power Plant in Mohol Taluka, Solapur District, Maharashtra, "
            "for a total contract price of Rs. 192.5 Crores. Pursuant to Contract Clause 4.2, the petitioner furnished an unconditional "
            "Irrevocable Bank Guarantee (No. 0045BGR2300189) of Rs. 12.5 Crores issued by Axis Bank Ltd. as Performance Security.\n\n"
            "During execution, severe unseasonal flooding in the Bhima river basin during September-October 2024 damaged transformer "
            "access roads, and MSETCL (Maharashtra State Electricity Transmission Co. Ltd.) delayed grid evacuation substation line "
            "readiness by 9 months. The petitioner formally notified Force Majeure under Clause 14.1 on 28.09.2024. Without adhering "
            "to the mandatory 30-day cure notice requirement, the respondent abruptly issued a letter dated 05.02.2026 seeking invocation "
            "and liquidation of the entire Bank Guarantee. The petitioner seeks urgent interim protection under Section 9 of the "
            "Arbitration and Conciliation Act, 1996, restraining encashment pending arbitral tribunal constitution."
        ),
        "legal_issues": (
            "1. Scope and applicability of the 'irretrievable injustice' and 'special equities' exceptions to the general rule governing "
            "encashment of unconditional bank guarantees as expounded in UP State Sugar Corp. v. Sumac International Ltd. (1997) 1 SCC 568 "
            "and Hindustan Construction Co. Ltd. v. State of Bihar (1999) 8 SCC 436.\n"
            "2. Whether the invocation letter fails the test of strict compliance with the underlying terms of the guarantee.\n"
            "3. Grant of Section 9 relief where the project employer is experiencing insolvency risk and immediate encashment would "
            "render the petitioner commercially crippled."
        ),
        "description": "Urgent Section 9 petition seeking injunction against encashment of Rs. 12.5 Cr Performance Bank Guarantee in solar EPC contract.",
        "language": "en",
        "status": "ACTIVE",
        "security_level": "RESTRICTED",
        "filing_date": date(2026, 2, 8),
        "incident_date": date(2026, 2, 5),
        "documents": [
            {
                "filename": "Section_9_Injunction_Petition_Arbitration.pdf",
                "document_type": "petition",
                "file_size": 312500,
                "text": "IN THE HIGH COURT OF JUDICATURE AT BOMBAY\nORDINARY ORIGINAL CIVIL JURISDICTION\nCOMMERCIAL DIVISION\nCOMMERCIAL ARBITRATION PETITION NO. 89 OF 2026\nIN THE MATTER OF SECTION 9 OF THE ARBITRATION AND CONCILIATION ACT, 1996\nNEXIS INFOTECH SOLUTIONS PVT. LTD. ...PETITIONER VS BHARAT RENEWABLE INFRASTRUCTURE LTD. ...RESPONDENT...",
            },
            {
                "filename": "Master_EPC_Contract_Agreement_Solar.pdf",
                "document_type": "contract",
                "file_size": 580000,
                "text": "ENGINEERING, PROCUREMENT AND CONSTRUCTION (EPC) AGREEMENT FOR 50 MW SOLAR PV PROJECT AT SOLAPUR\nBetween Bharat Renewable Infrastructure Ltd (Owner) and Nexis Infotech Solutions Pvt Ltd (Contractor)\nClause 4.2 Performance Bank Guarantee... Clause 14 Force Majeure... Clause 18 Arbitration (Seat: Mumbai)...",
            },
            {
                "filename": "Bank_Guarantee_Invocation_Notice_Ex_P4.pdf",
                "document_type": "evidence",
                "file_size": 98000,
                "text": "AXIS BANK LIMITED - COMMERCIAL CLIENT GROUP\nRef: BG/INV/2026/089\nDate: 05 February 2026\nTo: The Branch Head, Axis Bank Nariman Point Branch\nSubject: DEMAND FOR IMMEDIATE ENCASHMENT OF BANK GUARANTEE NO. 0045BGR2300189...",
            },
        ],
    },
    {
        "title": "Rameshwar Dayal v. State of Uttar Pradesh & Ors. (Land Acq. Appeal)",
        "case_number": "Land Acq. Appeal 112/2026",
        "court_name": "District & Sessions Court, Lucknow",
        "case_type": "Civil / Land Acquisition (RFCTLARR)",
        "parties": "Appellant: Rameshwar Dayal s/o Late Ramlal\nRespondents: 1. State of UP through Principal Secretary Revenue; 2. Special Land Acquisition Officer (SLAO), Lucknow; 3. UPEIDA",
        "facts": (
            "The appellant Rameshwar Dayal is the recorded bhumidhar with transferable rights of agricultural land "
            "bearing Khasra No. 412/1 (area 1.450 hectares) in Village Mohanlalganj, District Lucknow. In 2024, the parcel "
            "was compulsorily acquired for the Lucknow-Kanpur Expressway connector project. The Special Land Acquisition "
            "Officer (SLAO), Lucknow passed an Award dated 12.08.2025 determining compensation at a bare circle rate of "
            "Rs. 32,00,000 per hectare.\n\n"
            "The acquired land is located 50 meters from National Highway 30 with high commercial potential. Contemporaneous "
            "registered sale deeds of adjacent plots demonstrate market value of Rs. 1,15,00,000 per hectare. Furthermore, "
            "the acquiring authority failed to provide mandatory 100% Solatium and 12% per annum additional amount under "
            "the First Schedule of RFCTLARR Act, 2013."
        ),
        "legal_issues": (
            "1. Statutory violation of Section 26 of RFCTLARR Act, 2013 by ignoring prevailing registered transaction values "
            "of comparable adjacent parcels.\n"
            "2. Mandatory grant of 100% Solatium under Section 30(1) and 12% per annum additional compensation under Section 30(3).\n"
            "3. Reference jurisdiction and limitation under Section 64 of RFCTLARR Act, 2013 before the Land Acquisition Authority."
        ),
        "description": "Statutory reference petition under Section 64 of RFCTLARR Act, 2013 for compensation enhancement and 100% solatium.",
        "language": "hi",
        "status": "ACTIVE",
        "security_level": "PUBLIC",
        "filing_date": date(2026, 1, 20),
        "incident_date": date(2025, 8, 12),
        "documents": [
            {
                "filename": "Land_Acquisition_Reference_Petition_Sec_64.pdf",
                "document_type": "petition",
                "file_size": 224000,
                "text": "IN THE COURT OF DISTRICT & SESSIONS JUDGE, LUCKNOW\nLAND ACQUISITION REFERENCE PETITION NO. 112 OF 2026\nUNDER SECTION 64 OF THE RFCTLARR ACT, 2013\nRAMESHWAR DAYAL ...APPELLANT VERSUS STATE OF UTTAR PRADESH & ORS ...RESPONDENTS...",
            },
            {
                "filename": "SLAO_Compensation_Award_Notice_Ex_P2.pdf",
                "document_type": "order",
                "file_size": 182000,
                "text": "OFFICE OF SPECIAL LAND ACQUISITION OFFICER (JOINT), LUCKNOW\nAWARD NO: 44/LA/2025\nPROJECT: LUCKNOW-KANPUR EXPRESSWAY LINK CORRIDOR\nVILLAGE: MOHANLALGANJ, TEHSIL: MOHANLALGANJ\nKHATA NO: 00192, KHASRA: 412/1, AREA: 1.4500 HECTARES\nCOMPENSATION RATE DETERMINED: RS. 32,00,000 PER HECTARE...",
            },
            {
                "filename": "Registered_Sale_Deeds_NH30_Mohanlalganj.pdf",
                "document_type": "evidence",
                "file_size": 410000,
                "text": "SUB-REGISTRAR OFFICE MOHANLALGANJ (LUCKNOW) - CERTIFIED COPY OF REGISTERED SALE DEED\nDOCUMENT NO: 8812/2024\nDATE: 15.11.2024\nPARCEL: KHASRA 415 (ADJACENT)\nTRANSACTION RATE: RS. 1,18,50,000 PER HECTARE...",
            },
        ],
    },
    {
        "title": "Dr. Ananya Sundaram & Ors. v. Union of India & DGHS",
        "case_number": "W.P.(C) No. 4120/2026",
        "court_name": "Supreme Court of India",
        "case_type": "Constitutional / Article 32",
        "parties": "Petitioners: Dr. Ananya Sundaram (M.D., Gold Medalist) and Federation of Resident Doctors Association (FORDA)\nRespondents: 1. Union of India through Ministry of Health & Family Welfare; 2. Directorate General of Health Services (DGHS); 3. National Board of Examinations in Medical Sciences (NBEMS)",
        "facts": (
            "The petitioners are 2,400 practicing post-graduate doctors who appeared in the National Eligibility cum Entrance Test "
            "Super Specialty (NEET-SS) 2025-26 examination held in September 2025. After the declaration of the merit list and "
            "percentile cutoffs, respondent No. 2 issued an administrative Corrigendum Notification dated 08.01.2026 retrospectively "
            "introducing a 50% reservation quota for in-service candidates across DM/M.Ch seats in premier government medical "
            "institutions across India.\n\n"
            "This arbitrary mid-process amendment drastically altered the available open-merit seat matrix after the examination was "
            "conducted and individual ranks were crystallized, extinguishing merit seats for general super-specialty candidates who had "
            "turned down state residency extensions relying on the original Information Bulletin."
        ),
        "legal_issues": (
            "1. Whether the executive can alter the eligibility criteria or seat matrix midway through an ongoing selection process "
            "after the examination has been conducted, violating the settled principle of law in K. Manjusree v. State of A.P. (2008) 3 SCC 512 "
            "and Hemani Malhotra v. High Court of Delhi (2008) 7 SCC 11.\n"
            "2. Whether the retrospective introduction of in-service quotas in super-specialty medical seats is impermissible in light of "
            "the Constitution Bench dictum in Pre-PG Medical Sangam v. State of M.P. and Christian Medical College Vellore Association (2020).\n"
            "3. Violation of fundamental rights under Article 14 (Equality before Law), Article 19(1)(g) (Right to Practice Profession), "
            "and Article 21 of the Constitution of India."
        ),
        "description": "Article 32 Writ Petition challenging arbitrary mid-counselling seat matrix alteration in NEET-SS Super Specialty admissions.",
        "language": "en",
        "status": "ACTIVE",
        "security_level": "PUBLIC",
        "filing_date": date(2026, 1, 22),
        "incident_date": date(2026, 1, 8),
        "documents": [
            {
                "filename": "Article_32_Writ_Petition_NEET_SS_FORDA.pdf",
                "document_type": "petition",
                "file_size": 395000,
                "text": "IN THE SUPREME COURT OF INDIA\nCIVIL ORIGINAL JURISDICTION\nWRIT PETITION (CIVIL) NO. 4120 OF 2026\n(UNDER ARTICLE 32 OF THE CONSTITUTION OF INDIA)\nIN THE MATTER OF: DR. ANANYA SUNDARAM & ORS. ...PETITIONERS VERSUS UNION OF INDIA & ORS. ...RESPONDENTS\nWRIT PETITION UNDER ARTICLE 32 FOR ISSUANCE OF A WRIT OF MANDAMUS...",
            },
            {
                "filename": "DGHS_Corrigendum_Notification_Jan_2026.pdf",
                "document_type": "order",
                "file_size": 134000,
                "text": "GOVERNMENT OF INDIA\nDIRECTORATE GENERAL OF HEALTH SERVICES\nMEDICAL COUNSELLING COMMITTEE (MCC)\nFile No. U-12021/44/2025-MEC\nDated: 08.01.2026\nNOTICE / CORRIGENDUM - NEET SS COUNSELLING 2025-26\nSubject: Modification in seat matrix for In-Service Candidates in Super Specialty Courses...",
            },
        ],
    },
    {
        "title": "Vikramaditya Sengupta & Anr. v. Skyline Urban MegaDevelopers LLP",
        "case_number": "COMPLAINT NO. CC/1042/2025",
        "court_name": "Haryana Real Estate Regulatory Authority (HARERA), Gurugram",
        "case_type": "Civil / Real Estate (RERA Sec 31)",
        "parties": "Complainants: Vikramaditya Sengupta & Priya Sengupta (Allottees)\nRespondent: Skyline Urban MegaDevelopers LLP (Promoter)",
        "facts": (
            "The complainants booked a 3BHK residential unit (Unit No. Tower-C, Flat 1402) in the luxury residential project "
            "'Skyline Grand Vista' in Sector 79, Gurugram, under a Builder-Buyer Agreement executed on 12.03.2021. The total "
            "consideration was ₹1.88 Crores, against which the complainants paid ₹1.74 Crores (92.5%) in accordance with a "
            "construction-linked payment plan.\n\n"
            "Under Clause 11 of the Agreement, the promoter undertook to hand over physical possession with an Occupancy Certificate "
            "by 31.03.2024 (with a 6-month grace period ending 30.09.2024). More than 16 months have elapsed since the long-stop date. "
            "The site remains partially unfinished without water connection or electrical sub-station commissioning. The complainants "
            "seek statutory delayed possession interest under Section 18(1) of the Real Estate (Regulation and Development) Act, 2016 "
            "at the prescribed SBI MCLR + 2% rate till actual physical possession."
        ),
        "legal_issues": (
            "1. Unconditional statutory liability of the promoter to pay delayed possession charges under Section 18(1) of RERA Act, "
            "2016 as affirmed by the Supreme Court in Pioneer Urban Land and Infrastructure Ltd. v. Govindan Raghavan (2019) 5 SCC 725 "
            "and Newtech Promoters and Developers v. State of U.P. (2021).\n"
            "2. Unenforceability of one-sided penal clauses in Builder-Buyer agreements that restrict builder liability while penalizing buyer delay."
        ),
        "description": "HARERA Section 31 complaint seeking monthly statutory delay compensation and timeline enforcement for luxury apartment.",
        "language": "en",
        "status": "ACTIVE",
        "security_level": "PRIVATE",
        "filing_date": date(2025, 11, 10),
        "incident_date": date(2024, 9, 30),
        "documents": [
            {
                "filename": "HARERA_Form_M_Complaint_Petition.pdf",
                "document_type": "complaint",
                "file_size": 268000,
                "text": "BEFORE THE HARYANA REAL ESTATE REGULATORY AUTHORITY, GURUGRAM\nFORM 'M' (See Rule 28(1))\nCOMPLAINT UNDER SECTION 31 OF THE RERA ACT, 2016\nComplaint No: CC/1042/2025\nVikramaditya Sengupta & Anr ...Complainants Versus Skyline Urban MegaDevelopers LLP ...Respondent...",
            },
            {
                "filename": "Builder_Buyer_Agreement_Skyline_Grand_Vista.pdf",
                "document_type": "contract",
                "file_size": 740000,
                "text": "APARTMENT BUYER AGREEMENT\nProject: Skyline Grand Vista, Sector 79, Gurugram, Haryana\nDate: 12 March 2021\nPromoter: Skyline Urban MegaDevelopers LLP\nAllottee: Vikramaditya Sengupta & Priya Sengupta\nUnit: Tower C, Flat 1402... Clause 11: Handover of Possession within 36 months...",
            },
            {
                "filename": "Allottee_Payment_Receipts_Bank_Statement.pdf",
                "document_type": "evidence",
                "file_size": 195000,
                "text": "SUMMARY STATEMENT OF PAYMENTS TOWARDS UNIT C-1402\nTotal Unit Cost: INR 1,88,00,000\nAmount Paid via RTGS/NEFT: INR 1,74,20,000 (92.65%)\nOutstanding balance: INR 13,80,000 payable upon handover of Occupancy Certificate...",
            },
        ],
    },
]


async def seed():
    conn = await asyncpg.connect(
        "postgresql://legaluser:legalpass@127.0.0.1:5432/legaldb",
        server_settings={"client_encoding": "UTF8"},
    )
    await conn.execute("SET client_encoding TO 'UTF8'")

    # Sanitize any rupee symbols for database compatibility
    for c in CASES_DATA:
        for k, v in list(c.items()):
            if isinstance(v, str):
                c[k] = v.replace("₹", "Rs. ")
        for d in c.get("documents", []):
            for dk, dv in list(d.items()):
                if isinstance(dv, str):
                    d[dk] = dv.replace("₹", "Rs. ")

    # Fetch all users
    users = await conn.fetch("SELECT id, email, full_name FROM users WHERE is_active = true")
    if not users:
        print("No active users found. Creating default advocate...")
        user_id = uuid.uuid4()
        await conn.execute(
            """
            INSERT INTO users (id, email, full_name, role, is_active, is_verified)
            VALUES ($1, 'advocate@nyaya.legal', 'Adv. Vikramaditya Sen, Senior Advocate', 'USER', true, true)
            """,
            user_id,
        )
        users = [await conn.fetchrow("SELECT id, email, full_name FROM users WHERE id = $1", user_id)]

    print(f"Seeding cases for {len(users)} user(s)...")

    storage_base = Path("data/documents")
    storage_base.mkdir(parents=True, exist_ok=True)

    for user in users:
        u_id = user["id"]
        u_email = user["email"]
        print(f"\nProcessing user: {u_email} ({u_id})")

        for c_data in CASES_DATA:
            # Check if case with same case_number already exists for this user
            existing = await conn.fetchrow(
                "SELECT id FROM cases WHERE owner_id = $1 AND case_number = $2",
                u_id,
                c_data["case_number"],
            )

            if existing:
                print(f"  - Case '{c_data['case_number']}' already exists, skipping.")
                case_id = existing["id"]
            else:
                case_id = uuid.uuid4()
                now = datetime.utcnow()
                await conn.execute(
                    """
                    INSERT INTO cases (
                        id, owner_id, title, description, language, status, security_level,
                        case_type, court_name, case_number, parties, facts, legal_issues,
                        filing_date, incident_date, created_at, updated_at
                    ) VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17
                    )
                    """,
                    case_id,
                    u_id,
                    c_data["title"],
                    c_data["description"],
                    c_data["language"],
                    c_data["status"],
                    c_data["security_level"],
                    c_data["case_type"],
                    c_data["court_name"],
                    c_data["case_number"],
                    c_data["parties"],
                    c_data["facts"],
                    c_data["legal_issues"],
                    c_data["filing_date"],
                    c_data["incident_date"],
                    now,
                    now,
                )
                print(f"  + Created Case: {c_data['case_number']} - {c_data['title']}")

            # Seed documents for this case
            for doc in c_data["documents"]:
                doc_existing = await conn.fetchrow(
                    "SELECT id FROM documents WHERE case_id = $1 AND filename = $2",
                    case_id,
                    doc["filename"],
                )
                if doc_existing:
                    continue

                doc_id = uuid.uuid4()
                file_rel_path = f"cases/{case_id}/{doc['filename']}"
                file_disk_path = storage_base / doc['filename']
                if not file_disk_path.exists():
                    file_disk_path.write_text(doc["text"], encoding="utf-8")

                await conn.execute(
                    """
                    INSERT INTO documents (
                        id, case_id, uploaded_by, filename, mime_type, file_size,
                        storage_path, document_type, language, status, raw_text,
                        normalized_text, created_at, updated_at
                    ) VALUES (
                        $1, $2, $3, $4, 'application/pdf', $5, $6, $7, $8, 'PROCESSED',
                        $9, $10, $11, $12
                    )
                    """,
                    doc_id,
                    case_id,
                    u_id,
                    doc["filename"],
                    doc["file_size"],
                    file_rel_path,
                    doc["document_type"],
                    c_data["language"],
                    doc["text"],
                    doc["text"].lower(),
                    datetime.utcnow(),
                    datetime.utcnow(),
                )
                print(f"    * Attached Document: {doc['filename']}")

    # Check total cases count
    total_cases = await conn.fetchval("SELECT count(*) FROM cases")
    total_docs = await conn.fetchval("SELECT count(*) FROM documents")
    print(f"\nSeeding complete! Total in DB: {total_cases} cases, {total_docs} documents.")
    await conn.close()


if __name__ == "__main__":
    import sys
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(seed())
