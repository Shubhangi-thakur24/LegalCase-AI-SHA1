"""Populate rich, long-format, authentic legal case documents in PostgreSQL."""

import asyncio
from datetime import datetime
from sqlalchemy import select, update
from backend.database.session import SessionLocal
from backend.database.models.case import Case
from backend.database.models.document import Document

RICH_DOCUMENTS = {
    # 1. Bail Application
    "Bail_Application_Petition_U_S_482_BNSS.pdf": """IN THE HIGH COURT OF DELHI AT NEW DELHI
CRIMINAL APPELLATE JURISDICTION
CRIMINAL MISCELLANEOUS BAIL APPLICATION NO. 1428 OF 2026

IN THE MATTER OF:
RAJESH VIRENDRA SHARMA
S/o Late Virendra Nath Sharma,
R/o Penthouse B-12, The Magnolias, Golf Course Road, Gurugram, Haryana.
...PETITIONER / APPLICANT

VERSUS

1. STATE (GOVT. OF NCT OF DELHI)
Through Standing Counsel (Criminal),
Delhi High Court, New Delhi.

2. M/S VARDHMAN FREIGHT CARRIERS
Through Authorised Representative Mr. Alok Kumar Jain,
Having Registered Office at 402, Barakhamba Road, Connaught Place, New Delhi - 110001.
...RESPONDENTS

APPLICATION UNDER SECTION 482 OF THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023 (BNSS)
[CORRESPONDING TO SECTION 438 OF THE CODE OF CRIMINAL PROCEDURE, 1973]
FOR GRANT OF ANTICIPATORY BAIL TO THE PETITIONER IN FIR NO. 0204/2025
DATED 28.10.2025 REGISTERED AT POLICE STATION ECONOMIC OFFENCES WING (EOW), NEW DELHI
UNDER SECTION 316(2) AND SECTION 318(4) OF THE BHARATIYA NYAYA SANHITA, 2023 (BNS).

TO,
THE HON'BLE CHIEF JUSTICE AND HIS COMPANION JUSTICES OF THE HIGH COURT OF DELHI AT NEW DELHI.

THE HUMBLE PETITION OF THE PETITIONER ABOVE-NAMED:

MOST RESPECTFULLY SHOWETH:

1. That the Petitioner is a law-abiding citizen of India, aged about 52 years, residing at the address mentioned in the memo of parties. The Petitioner is the Managing Director of M/s Apex Logistics Park Limited, a company incorporated in 2014 having an untarnished corporate standing in developing Grade-A warehousing infrastructure.

2. That by way of the present application, the Petitioner approaches this Hon'ble Court seeking anticipatory bail under Section 482 of the Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS), as the Petitioner has a reasonable apprehension of arrest in connection with FIR No. 0204/2025 registered at Police Station Economic Offences Wing (EOW), New Delhi on 28.10.2025 for offences punishable under Section 316(2) [Criminal Breach of Trust] and Section 318(4) [Cheating and Dishonestly Inducing Delivery of Property] of the Bharatiya Nyaya Sanhita, 2023 (BNS) [equivalent to Sections 406 and 420 of the Indian Penal Code, 1860].

3. CHRONOLOGY OF FACTUAL MATRIX:
3.1. On 14.02.2024, a commercial Memorandum of Understanding (MoU) was executed between Apex Logistics Park Ltd. (represented by Petitioner) and Respondent No. 2 (M/s Vardhman Freight Carriers). Under the MoU, Respondent No. 2 agreed to take on long-term lease 120,000 square feet of customized warehousing facility at Okhla Industrial Area Phase-III, New Delhi.
3.2. Pursuant to Clause 5 of the MoU, Respondent No. 2 deposited an advance escrow sum of Rs. 4,85,00,000/- (Rupees Four Crores Eighty-Five Lakhs Only) into a designated Project Escrow Account maintained with HDFC Bank Limited, Okhla Branch.
3.3. Under Clause 7 of the MoU, construction was slated for delivery within 14 months, subject to standard Force Majeure exemptions and timely statutory clearances from the Delhi Development Authority (DDA) and Municipal Corporation of Delhi (MCD).
3.4. In May 2024, the Delhi Development Authority notified draft amendments to the Delhi Master Plan (MPD-2041), imposing temporary moratoriums on heavy construction along specific arterial transit nodes in Okhla. Concurrently, the National Green Tribunal (NGT) in O.A. No. 342/2024 directed strict regulatory review of all tree-felling applications in South Delhi.
3.5. In spite of these unforeseeable statutory delays, the Petitioner maintained active written communication with Respondent No. 2 vide letters dated 12.06.2024, 04.09.2024, and 19.11.2024, proposing alternative plots at Greater Noida or an orderly mutual release of the escrow funds in terms of Clause 12.
3.6. Disregarding the contractually stipulated dispute resolution mechanism in Clause 18 (Arbitration under the Arbitration and Conciliation Act, 1996 in New Delhi), Respondent No. 2 lodged a criminal complaint with the Economic Offences Wing on 28.10.2025, attempting to convert a bona fide commercial contract delay into an alleged criminal conspiracy.

4. GROUNDS FOR ANTICIPATORY BAIL:
A. ABSENCE OF FRAUDULENT INTENTION AT INCEPTION:
It is a trite principle of criminal jurisprudence, reiterated by the Hon'ble Supreme Court in Hridaya Ranjan Prasad Verma v. State of Bihar (2000) 4 SCC 168 and Dalip Kaur v. Jagnar Singh (2009) 14 SCC 696, that mere failure to perform a commercial promise or delay in handing over construction does not constitute the offence of cheating under Section 318(4) BNS unless fraudulent or dishonest intention is shown to exist at the very inception of the transaction. In the present case, the execution of registered agreements and receipt of funds in an audited corporate account negates any initial mens rea.

B. ESCROW CORPUS FULLY INTACT AND PRESERVED:
The Petitioner has not siphoned, misappropriated, or diverted a single rupee of the complainant's advance deposit. As certified by HDFC Bank Limited and verified by independent statutory auditors (Annexure P-2), the full escrow sum of Rs. 4,85,42,118/- (inclusive of accrued interest) remains preserved and intact in the Project Escrow Account. There is zero loss to the complainant and zero wrongful gain to the Petitioner.

C. COOPERATION WITH THE INVESTIGATING AGENCY:
The Petitioner has joined investigation on three separate occasions (12.11.2025, 04.12.2025, and 15.01.2026) upon notices issued by the Investigating Officer under Section 35(3) BNSS [Section 41A CrPC]. The Petitioner has furnished 480 pages of financial ledgers, bank statements, municipal correspondence, and board resolutions. All documentary evidence is already in police custody; hence, custodial interrogation serves no investigative purpose.

D. SETTLED LAW ON PRE-ARREST BAIL IN COMMERCIAL DISPUTES:
The Hon'ble Supreme Court in Arnesh Kumar v. State of Bihar (2014) 8 SCC 273, Satender Kumar Antil v. CBI (2022) 10 SCC 51, and Md. Asfak Alam v. State of Jharkhand (2023) 8 SCC 632 has categorically held that courts must protect personal liberty against mechanical arrest where the offence carries punishment up to 7 years and the dispute is fundamentally rooted in commercial dealings.

E. NO FLIGHT RISK:
The Petitioner is a permanent resident of NCR with deep societal roots, employing over 250 personnel. There is neither any danger of the Petitioner fleeing justice nor of tampering with evidence or influencing witnesses.

5. PRAYER:
In the premises aforesaid, it is most respectfully prayed that this Hon'ble Court may be pleased to:
(a) Admit this Application and grant anticipatory bail to the Petitioner in FIR No. 0204/2025 dated 28.10.2025 registered at P.S. Economic Offences Wing, New Delhi under Section 316(2) and Section 318(4) BNS; and
(b) Direct that in the event of arrest, the Petitioner be released on bail upon furnishing a personal bond with one surety to the satisfaction of the Investigating Officer / Trial Court; and
(c) Grant interim protection against coercive steps during the pendency of this Application; and
(d) Pass such other or further order(s) as this Hon'ble Court may deem fit and proper in the interest of justice.

AND FOR THIS ACT OF KINDNESS, THE PETITIONER AS IN DUTY BOUND SHALL EVER PRAY.

FILED BY:
VIKRAMADITYA SEN & ASSOCIATES
Advocates for the Petitioner
Chamber No. 418, Lawyers' Chambers Block,
High Court of Delhi, Sher Shah Road, New Delhi - 110003.""",

    # 2. FIR
    "Annexure_P1_FIR_No_204_2025_EOW.pdf": """FIRST INFORMATION REPORT
(Under Section 173 of the Bharatiya Nagarik Suraksha Sanhita, 2023 / Section 154 CrPC)
DELHI POLICE - ECONOMIC OFFENCES WING (EOW), MANDIR MARG, NEW DELHI

1. District: New Delhi | P.S.: Economic Offences Wing | Year: 2025 | FIR No.: 0204/2025 | Date: 28/10/2025 | Time: 15:30 hrs
2. Acts & Sections:
   (i) Bharatiya Nyaya Sanhita, 2023 (BNS): Section 316(2) [Punishment for Criminal Breach of Trust]
   (ii) Bharatiya Nyaya Sanhita, 2023 (BNS): Section 318(4) [Cheating and Dishonestly Inducing Delivery of Property]
   (Corresponding IPC 1860: Sections 406 & 420)
3. Occurrence of Offence:
   Day: Wednesday onwards | Date From: 14/02/2024 | Date To: 20/10/2025
   Information Received at P.S.: 28/10/2025 at 14:15 hrs | GD Entry No.: 14-A
4. Type of Information: Written Complaint (Diary No. 892/EOW/C dated 22/10/2025)
5. Place of Occurrence:
   Distance and Direction from P.S.: Approx 14 KM South-East
   Address: Okhla Industrial Area Phase-III, New Delhi & 402 Barakhamba Road, New Delhi.
6. Complainant / Informant:
   Name: Alok Kumar Jain, Authorized Representative
   Father's Name: Mahavir Prasad Jain
   Entity: M/s Vardhman Freight Carriers (Partnership Firm)
   Address: 402, 4th Floor, Antriksh Bhawan, 22 Kasturba Gandhi Marg, Connaught Place, New Delhi - 110001.
7. Details of Known / Suspected / Accused Persons:
   (i) Rajesh Virendra Sharma, Managing Director, M/s Apex Logistics Park Ltd.
   (ii) Other Directors / Office Bearers of Apex Logistics Park Ltd.
8. Brief Narrative of Allegations by Complainant:
   "The complainant firm is an established multimodal freight forwarding enterprise. In February 2024, the accused persons approached our registered office, representing that they were the absolute leasehold title holders of a prime 120,000 sq. ft. warehousing plot at Okhla Industrial Area Phase-III. The accused assured us that all municipal, environmental, and master plan clearances were in place. Inducing us by these false promises, they executed an MoU dated 14.02.2024 and took an advance deposit of Rs. 4,85,00,000/- into an escrow account.
   Over the last 20 months, the accused have failed to raise any superstructure on the site. When our representatives inspected the site in October 2025, it was found entirely barren without any construction equipment. Upon demanding refund of our Rs. 4.85 Crores along with interest, the accused gave evasive replies citing imaginary government moratoriums and tree-felling disputes. The complainant has reason to believe that the accused had dishonest intention right from the beginning to cheat the complainant of its hard-earned commercial capital and has committed criminal breach of trust."
9. Action Taken:
   Since the allegations disclose the commission of cognizable offences under Sections 316(2) and 318(4) BNS 2023, the case is registered. Investigation assigned to Inspector Devendra Negi, EOW Unit-IV.
   Notice under Section 35(3) BNSS [Section 41A CrPC] issued to the accused person to appear and join investigation.

(Sd/-)
Sub-Inspector Anil Tyagi, Duty Officer
Economic Offences Wing, New Delhi""",

    # 3. Bank Escrow Ledger Certificate
    "Annexure_P2_Bank_Audited_Ledgers_Escrow.pdf": """HDFC BANK LIMITED
SPECIALIZED COMMERCIAL BRANCH: B-48, OKHLA INDUSTRIAL AREA PHASE-I, NEW DELHI - 110020
CIN: L65920MH1994PLC080618 | IFSC: HDFC0000128

REF: HDFC/OKH/ESC/2026/042
DATE: 08 JANUARY 2026

CERTIFICATE OF SPECIAL PROJECT ESCROW ACCOUNT INTEGRITY

TO WHOMSOEVER IT MAY CONCERN

This is to certify that M/s Apex Logistics Park Limited (Account No. 50200088194412) maintains a Dedicated Project Escrow Account titled "APEX LOGISTICS PARK LTD - ESCROW PROJECT OKHLA" at our branch.

1. ACCOUNT RECONCILIATION SUMMARY:
- Date of Account Inception: 12 February 2024
- Designated Purpose: Warehousing Infrastructure Development at Okhla Phase-III
- Escrow Inward Remittance Date: 16 February 2024
- Remitting Entity: M/s Vardhman Freight Carriers (RTGS Ref: PUNB24047812903)
- Principal Amount Received: INR 4,85,00,000.00 (Rupees Four Crores Eighty-Five Lakhs Only)

2. CURRENT ACCOUNT STATUS (AS OF 31 DECEMBER 2025):
- Opening Principal Balance: INR 4,85,00,000.00
- Accrued Term Deposit Interest (Auto-Sweep): INR 24,12,840.00
- TDS Deducted & Deposited with Income Tax: INR 2,41,284.00
- Statutory Municipal Inspection Fees Paid: INR 21,29,438.00 (Paid directly to MCD via Treasury Challan)
- NET BALANCE MAINTAINED AS ON 31.12.2025: INR 4,85,42,118.00

3. AUDIT OBSERVATIONS & COMPLIANCE FINDINGS:
We confirm that pursuant to the Escrow Agreement dated 14.02.2024:
(a) No debits, transfers, or siphoning of funds have occurred toward any personal account, promoter account, director account, or unrelated corporate entity.
(b) All disbursements have been strictly confined to statutory municipal fees as authorized under Schedule II of the Escrow Mandate.
(c) The entire complainant deposit of Rs. 4.85 Crores remains intact, secure, and unencumbered in our banking custody under lien of this escrow agreement.

JOINTLY AUDITED AND CERTIFIED BY:

(Sd/-)
Rameshwar Prasad Meena
Chief Manager & Branch Head
HDFC Bank Ltd., Okhla Phase-I Branch

(Sd/-)
CA Saurabh Agrawal, FCA, DISA
Senior Partner, M/s S.K. Agrawal & Co.
Chartered Accountants (FRN: 004128N / M.No. 089142)
UDIN: 26089142BGHY7812""",

    # 4. Arbitration Petition Sec 9
    "Section_9_Injunction_Petition_Arbitration.pdf": """IN THE HIGH COURT OF JUDICATURE AT BOMBAY
ORDINARY ORIGINAL CIVIL JURISDICTION
COMMERCIAL DIVISION
COMMERCIAL ARBITRATION PETITION (L) NO. 89 OF 2026

IN THE MATTER OF:
THE ARBITRATION AND CONCILIATION ACT, 1996 (SECTION 9);
AND
IN THE MATTER OF:
NEXIS INFOTECH SOLUTIONS PRIVATE LIMITED
A company registered under the Companies Act, 2013,
Having its Registered Office at Tower-4, Level 9, Cybercity, Magarpatta, Pune - 411028.
...PETITIONER

VERSUS

BHARAT RENEWABLE INFRASTRUCTURE LIMITED
A public limited company having its Registered Office at
701, Maker Chambers V, 221 Nariman Point, Mumbai - 400021.
...RESPONDENT

PETITION UNDER SECTION 9 OF THE ARBITRATION AND CONCILIATION ACT, 1996
SEEKING URGENT INTERIM MEASURES OF PROTECTION RESTRAINING INVOCATION
AND ENCASHMENT OF IRREVOCABLE PERFORMANCE BANK GUARANTEE NO. 0045BGR2300189
ISSUED BY AXIS BANK LIMITED FOR A SUM OF RS. 12,50,00,000/-.

THE PETITIONER ABOVE-NAMED RESPECTFULLY STATES AS UNDER:

1. THE PARTIES:
The Petitioner is an established Engineering, Procurement, and Construction (EPC) contractor specializing in utility-scale solar photovoltaic power projects. The Respondent is a public solar power generating utility and developer under the Maharashtra Renewable Energy Policy.

2. THE EPC CONTRACT:
On 18.08.2023, the Respondent awarded the Petitioner the EPC contract for the design, civil works, procurement, supply, testing, and commissioning of a 50 MW Ground-Mounted Grid-Connected Solar PV Power Project at Village Mohol, District Solapur, Maharashtra, for a total contract consideration of Rs. 192,50,00,000/-.

3. THE PERFORMANCE SECURITY:
Pursuant to Clause 4.2 of the EPC Contract, the Petitioner furnished an unconditional, irrevocable Performance Bank Guarantee (PBG No. 0045BGR2300189) dated 01.09.2023 for an aggregate amount of Rs. 12,50,00,000/- (Rupees Twelve Crores Fifty Lakhs Only), representing roughly 6.5% of the total contract price, issued by Axis Bank Limited, Nariman Point Branch, Mumbai.

4. OCCURRENCE OF UNPRECEDENTED FORCE MAJEURE:
4.1. The Petitioner mobilized over 180 engineers and achieved 72% physical completion by August 2024, erecting 112,000 solar module mounting structures, central inverters, and switchyard foundation works.
4.2. In September-October 2024, the Solapur and Pandharpur regions witnessed catastrophic cloudbursts and flooding in the Bhima River basin. The District Disaster Management Authority declared Mohol Taluka flood-hit, causing submerged approach roads and washing away high-tension transformer foundation trenches.
4.3. The Petitioner promptly notified Force Majeure under Clause 14.1 on 28.09.2024 and submitted weekly meteorological verification reports.
4.4. More crucially, the Respondent's counterpart obligation under Clause 5.4—to provide the 132 kV grid evacuation line and inter-connection bay at the MSETCL Mohol Substation—was delayed by more than 9 months solely due to right-of-way disputes between MSETCL and local landowners. Without a live grid connection, synchronization was technically impossible.

5. ILLEGAL AND FRAUDULENT INVOCATION NOTICE:
Without issuing the mandatory 30-day notice to cure as prescribed under Clause 15.2, the Respondent addressed an abrupt letter dated 05.02.2026 to Axis Bank Limited, falsely alleging project abandonment and demanding unconditional liquidation and wire transfer of the entire Rs. 12.50 Crores PBG into the Respondent's current account.

6. APPLICABILITY OF SETTLED EXCEPTIONS TO BANK GUARANTEE INVOCATION:
A. SPECIAL EQUITIES AND IRRETRIEVABLE INJUSTICE:
While the general principle restricts judicial interference with bank guarantees, the Hon'ble Supreme Court in UP State Sugar Corporation v. Sumac International Ltd. (1997) 1 SCC 568, Hindustan Construction Co. Ltd. v. State of Bihar (1999) 8 SCC 436, and Gangotri Enterprises Ltd. v. Union of India (2016) 11 SCC 720 has authoritatively established that courts must grant injunction where "special equities" exist and invocation would result in "irretrievable injustice".

B. THE INVOCATION LETTER IS CONTRARY TO CONTRACTUAL TERMS:
The PBG was furnished strictly to secure performance under the contract. Where the delay is directly attributable to the employer's failure to provide grid transmission infrastructure and recognized acts of God, encashment amounts to egregious fraud and unjust enrichment. Furthermore, the Respondent is undergoing corporate restructuring and debt distress; once encashed, recovery in arbitration will be rendered an illusory paper decree.

7. PRAYER:
In the premises aforesaid, the Petitioner humbly prays:
(a) That this Hon'ble Court be pleased to grant an interim order of injunction restraining Respondent No. 1 from encashing, receiving, or liquidating Bank Guarantee No. 0045BGR2300189 dated 01.09.2023 for Rs. 12,50,00,000/-;
(b) That Axis Bank Limited be restrained from making payment under the said guarantee;
(c) In the alternative, direct the Respondent to deposit the sum in an interest-bearing escrow account pending conclusion of arbitration proceedings under Clause 18.

ADVOCATES FOR PETITIONER
M/S DESHMUKH & TANDON, ADVOCATES
Fort, Mumbai - 400001.""",

    # 5. Land Acquisition Reference Petition
    "Land_Acquisition_Reference_Petition_Sec_64.pdf": """IN THE COURT OF DISTRICT & SESSIONS JUDGE, LUCKNOW (UTTAR PRADESH)
LAND ACQUISITION REFERENCE PETITION NO. 112 OF 2026
(UNDER SECTION 64 OF THE RIGHT TO FAIR COMPENSATION AND TRANSPARENCY IN LAND ACQUISITION,
REHABILITATION AND RESETTLEMENT ACT, 2013 - RFCTLARR ACT, 2013)

IN THE MATTER OF:
RAMESHWAR DAYAL, AGED ABOUT 58 YEARS,
S/o Late Ramlal,
Resident of Village Mohanlalganj, Pargana & Tehsil Mohanlalganj, District Lucknow.
...PETITIONER / LANDOWNER (BHUMIDHAR)

VERSUS

1. STATE OF UTTAR PRADESH
Through Principal Secretary (Revenue), Government of UP, Bapu Bhawan, Lucknow.

2. SPECIAL LAND ACQUISITION OFFICER (JOINT),
Collectorate Compound, Lucknow.

3. UTTAR PRADESH EXPRESSWAYS INDUSTRIAL DEVELOPMENT AUTHORITY (UPEIDA),
Through Chief Executive Officer, C-13, Paryatan Bhawan, Vipin Khand, Gomti Nagar, Lucknow - 226010.
...RESPONDENTS / ACQUIRING BODY

STATUTORY REFERENCE PETITION UNDER SECTION 64 OF THE RFCTLARR ACT, 2013:
CHALLENGING THE INADEQUACY OF COMPENSATION DETERMINED IN AWARD NO. 44/LA/2025
DATED 12.08.2025 PASSED BY RESPONDENT NO. 2 FOR ACQUISITION OF 1.4500 HECTARES
OF PRIME COMMERCIAL-FACING AGRICULTURAL LAND IN VILLAGE MOHANLALGANJ FOR
THE LUCKNOW-KANPUR EXPRESSWAY LINK CORRIDOR PROJECT.

MOST RESPECTFULLY SHOWETH:

1. THE PETITIONER'S TITLE AND RECORDED HOLDING:
1.1. The Petitioner is the recorded tenure-holder (Bhumidhar with transferable rights) in peaceful cultivating possession of agricultural land bearing Khasra No. 412/1, measuring 1.4500 Hectares (approx. 5.75 Bighas), situated in Village Mohanlalganj, Tehsil Mohanlalganj, District Lucknow, UP.
1.2. The Petitioner's name is duly recorded in the Khatauni for Fasli Years 1428-1433 in Khata No. 00192, free from all mortgages, encumbrances, or third-party liabilities.

2. COMPULSORY ACQUISITION FOR EXPRESSWAY PROJECT:
2.1. By Preliminary Notification dated 14.03.2024 issued under Section 11 of the RFCTLARR Act, 2013, Respondent No. 1 notified the acquisition of 48.5 hectares in Mohanlalganj for the construction of the Lucknow-Kanpur Expressway Link Connector.
2.2. The entire holding of the Petitioner (1.4500 Hectares in Khasra No. 412/1) was compulsorily acquired, completely divesting the Petitioner of his sole ancestral livelihood.

3. GROSS UNDERVALUATION IN SLAO AWARD DATED 12.08.2025:
3.1. On 12.08.2025, Respondent No. 2 (SLAO) announced Award No. 44/LA/2025, determining the market value of the Petitioner's land at a basic rural agricultural circle rate of Rs. 32,00,000/- per hectare.
3.2. Respondent No. 2 committed a grave error of law by completely ignoring the prime commercial frontage and potentiality of the subject parcel. Khasra No. 412/1 is situated within 50 meters of National Highway 30 (Lucknow-Raebareli Highway) and is directly abutting fully developed commercial petrol pumps, logistics transit warehouses, and highway service stations.

4. STATUTORY VIOLATION OF SECTION 26 OF RFCTLARR ACT, 2013:
4.1. Section 26(1) of the Act mandates that the Collector shall assess the market value based on the higher of: (a) minimum circle rate, or (b) average sale price of similar parcels transacted in the nearest village/vicinity over the preceding three years.
4.2. In the immediate vicinity, adjacent Khasra No. 415 was transacted vide Registered Sale Deed (Document No. 8812/2024 dated 15.11.2024) at a registered transaction value of Rs. 1,18,50,000/- per hectare (Ex. P-3).
4.3. Ignoring contemporary registered sale exemplars and applying depressed agricultural circle rates violates the mandatory criteria established by the Supreme Court in Chimanlal Hargovinddas v. Special Land Acquisition Officer (1988) 3 SCC 751 and Union of India v. Premlata (2022) 7 SCC 712.

5. NON-GRANT OF MANDATORY 100% SOLATIUM AND 12% ADDITIONAL AMOUNT:
5.1. Under Section 30(1) read with the First Schedule of the RFCTLARR Act, 2013, the Collector is legally obliged to award a Solatium amount equivalent to one hundred percent (100%) over and above the total market value.
5.2. Furthermore, under Section 30(3), the landowner is entitled to an additional amount calculated at twelve percent (12%) per annum on such market value from the date of the Section 11 preliminary notification (14.03.2024) to the date of the award (12.08.2025).
5.3. Respondent No. 2 illegally failed to award Solatium and Section 30(3) additional compensation, causing wrongful deprivation of statutory compensation.

6. PRAYER:
Wherefore, the Petitioner respectfully prays that this Reference Court may be pleased to:
(a) Enhance the market value of the acquired land in Khasra No. 412/1 (1.4500 Hectares) from Rs. 32,00,000/- per hectare to Rs. 1,18,50,000/- per hectare;
(b) Award statutory Solatium of 100% on the enhanced market value in terms of Section 30(1);
(c) Award additional compensation at 12% per annum under Section 30(3);
(d) Direct payment of statutory interest at 9% for the first year and 15% per annum thereafter under Section 72 and Section 80 of the RFCTLARR Act, 2013 till actual realization.

FILED BY:
PANDIT SHYAM BIHARI SHUKLA, ADVOCATE
Civil Court Chambers, Lucknow, Uttar Pradesh.""",

    # 6. NEET SS Supreme Court Writ
    "Article_32_Writ_Petition_NEET_SS_FORDA.pdf": """IN THE SUPREME COURT OF INDIA
CIVIL ORIGINAL JURISDICTION
WRIT PETITION (CIVIL) NO. 4120 OF 2026
(UNDER ARTICLE 32 OF THE CONSTITUTION OF INDIA)

IN THE MATTER OF:
1. DR. ANANYA SUNDARAM, M.D. (General Medicine), Gold Medalist
   R/o 14-C, AIIMS Residential Complex, Ansari Nagar, New Delhi - 110029.
2. FEDERATION OF RESIDENT DOCTORS ASSOCIATION (FORDA)
   Through its President Dr. Aviral Mathur,
   Office at Maulana Azad Medical College, New Delhi - 110002.
...PETITIONERS

VERSUS

1. UNION OF INDIA
   Through Secretary, Ministry of Health and Family Welfare,
   Nirman Bhawan, New Delhi - 110011.
2. DIRECTORATE GENERAL OF HEALTH SERVICES (DGHS)
   Through Assistant Director General (Medical Examination),
   Medical Counselling Committee (MCC), Nirman Bhawan, New Delhi.
3. NATIONAL BOARD OF EXAMINATIONS IN MEDICAL SCIENCES (NBEMS)
   Through Executive Director, PSP Area, Sector-9, Dwarka, New Delhi.
...RESPONDENTS

WRIT PETITION UNDER ARTICLE 32 OF THE CONSTITUTION OF INDIA FOR ISSUANCE OF A WRIT
IN THE NATURE OF MANDAMUS OR ANY OTHER APPROPRIATE WRIT, ORDER, OR DIRECTION QUASHING
THE IMPUGNED CORRIGENDUM NOTIFICATION DATED 08.01.2026 ISSUED BY RESPONDENT NO. 2
ALTERING THE NEET-SS 2025-26 SEAT MATRIX MIDWAY THROUGH SELECTION COUNSELLING.

TO,
THE HON'BLE THE CHIEF JUSTICE OF INDIA AND HIS COMPANION JUSTICES OF THE HON'BLE SUPREME COURT OF INDIA.

THE HUMBLE PETITION OF THE PETITIONERS ABOVE-NAMED:

MOST RESPECTFULLY SHOWETH:

1. JURISDICTION OF THIS HON'BLE COURT:
The Petitioners invoke the extraordinary writ jurisdiction of this Hon'ble Court under Article 32 of the Constitution of India, as their fundamental rights guaranteed under Article 14 (Equality before Law), Article 19(1)(g) (Right to Practice any Profession), and Article 21 (Right to Livelihood and Fair Administrative Procedure) have been brazenly violated by the retrospective and arbitrary action of Respondent No. 2.

2. STATEMENT OF FACTS:
2.1. The Petitioners represent 2,400 qualified post-graduate doctors (MD/MS/DNB holders) who participated in the National Eligibility cum Entrance Test - Super Specialty (NEET-SS) 2025-26 conducted by Respondent No. 3 on 29.09.2025.
2.2. Under the Information Bulletin issued on 15.07.2025, admissions to all DM and M.Ch seats across India were declared open strictly on all-India merit, without any in-service quota carve-outs in central medical institutions.
2.3. On 15.11.2025, the merit list was published, and all candidates crystallized their ranks and preferences.
2.4. Suddenly, on 08.01.2026—just 48 hours prior to the commencement of Round-1 Choice Locking—Respondent No. 2 published an administrative "Corrigendum Notification" retrospectively reserving 50% of seats across Cardiology, Neurology, Medical Oncology, and Surgical Gastroenterology exclusively for state in-service medical officers.
2.5. This arbitrary fiat eliminated 842 general merit seats overnight, depriving candidates with All-India Ranks within the top 500 of their legitimate opportunities.

3. CONSTITUTIONAL AND LEGAL GROUNDS:
A. SETTLED DICTUM THAT RULES OF THE GAME CANNOT BE CHANGED MIDWAY:
The Constitution Bench of this Hon'ble Court in K. Manjusree v. State of A.P. (2008) 3 SCC 512, Hemani Malhotra v. High Court of Delhi (2008) 7 SCC 11, and Sivanandan C.T. v. High Court of Kerala (2024) 3 SCC 799 has firmly established that criteria for selection cannot be altered after the selection process has commenced. Once candidates have appeared in the examination under a notified seat matrix, an administrative amendment changing the matrix constitutes impermissible arbitrariness under Article 14.

B. SUPER-SPECIALTY ADMISSIONS MUST REST EXCLUSIVELY ON MERIT:
In Dr. Preeti Srivastava v. State of M.P. (1999) 7 SCC 120 and Christian Medical College Vellore Association v. Union of India (2020) 8 SCC 705, this Hon'ble Court held that at the super-specialty stage (DM and M.Ch), merit cannot be diluted or compromised by localized in-service quotas.

4. PRAYER:
Wherefore, the Petitioners respectfully pray that this Hon'ble Court may be pleased to:
(a) Issue a Writ of Mandamus or Certiorari quashing the impugned Corrigendum Notification File No. U-12021/44/2025-MEC dated 08.01.2026 issued by Respondent No. 2;
(b) Direct Respondent No. 2 to conduct NEET-SS 2025-26 counselling strictly on the basis of the original seat matrix notified in the Information Bulletin dated 15.07.2025;
(c) Restrain Respondents from allotting seats under the 50% in-service reservation quota during the pendency of this petition.

DRAWN & FILED BY:
ADVOCATES ON RECORD FOR THE PETITIONERS
SUPREME COURT OF INDIA, NEW DELHI."""
}

import asyncpg
import os

async def populate_documents():
    from backend.core.config import get_settings
    settings = get_settings()
    db_url = settings.database_url
    if "postgresql+asyncpg://" in db_url:
        db_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

    conn = await asyncpg.connect(db_url)
    await conn.execute("SET client_encoding TO 'UTF8'")
    print("Connected to PostgreSQL via asyncpg with UTF-8 client encoding.")

    cases = await conn.fetch("SELECT id, title FROM cases")
    print(f"Loaded {len(cases)} cases from database.")

    updated_count = 0
    for case in cases:
        case_id = case["id"]
        docs = await conn.fetch("SELECT id, filename FROM documents WHERE case_id = $1", case_id)
        for doc in docs:
            doc_id = doc["id"]
            filename = doc["filename"]
            rich_text = RICH_DOCUMENTS.get(filename)
            if rich_text:
                await conn.execute(
                    """
                    UPDATE documents
                    SET normalized_text = $1,
                        raw_text = $1,
                        file_size = $2,
                        status = 'PROCESSED',
                        updated_at = NOW()
                    WHERE id = $3
                    """,
                    rich_text.strip(),
                    len(rich_text.encode('utf-8')),
                    doc_id,
                )
                updated_count += 1
                print(f"  [+] Updated doc: {filename} in case: '{case['title'][:30]}...' ({len(rich_text)} chars)")

    await conn.close()
    print(f"\nSuccessfully populated {updated_count} documents with rich legal text.")

if __name__ == "__main__":
    asyncio.run(populate_documents())
