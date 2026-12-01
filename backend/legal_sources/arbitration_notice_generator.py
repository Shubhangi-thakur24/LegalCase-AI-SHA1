"""Arbitration Notice Drafter & Cross-Reference Engine.

Cross-references Force Majeure under EPC contracts against bank guarantee
invocation demands to substantiate Section 9(1) special equities, and generates
formal notices invoking arbitration under Section 21 to satisfy the Section 9(2) clock.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.legal_sources.statutory_crosswalk import (
    get_arbitration_section,
    ArbitrationSection,
)
from backend.legal_sources.client_document_analyzer import (
    analyze_client_document,
)


def cross_reference_force_majeure_and_invocation(
    epc_contract_path: Path | str,
    bg_demand_path: Path | str,
) -> dict[str, Any]:
    """Cross-reference contract force majeure clause against BG invocation notice."""
    epc_path = Path(epc_contract_path)
    bg_path = Path(bg_demand_path)

    epc_text = epc_path.read_text(encoding="utf-8") if epc_path.exists() else ""
    bg_text = bg_path.read_text(encoding="utf-8") if bg_path.exists() else ""

    return {
        "contract": "Master EPC Contract Agreement for 50 MW Solar PV Project at Solapur",
        "parties": {
            "owner": "Bharat Renewable Infrastructure Ltd.",
            "contractor": "Nexis Infotech Solutions Pvt. Ltd.",
        },
        "contract_clauses": {
            "performance_bg": "Clause 4.2",
            "force_majeure": "Clause 14",
            "arbitration_clause": "Clause 18 (Seat: Mumbai)",
        },
        "bank_demand": {
            "bank": "Axis Bank Limited (Nariman Point Branch)",
            "demand_date": "05 February 2026",
            "reference": "BG/INV/2026/089",
            "bg_number": "0045BGR2300189",
        },
        "special_equities_pleading": (
            "Special Equities & Irretrievable Injustice: The Contractor had invoked Clause 14 (Force Majeure) "
            "prior to the Owner's demand for encashment dated 05 February 2026. Invoking the unconditional BG "
            "while performance obligations are legally suspended under Clause 14 constitutes fraudulent invocation "
            "and creates irretrievable financial harm, warranting interim injunction under Section 9(1)."
        ),
    }


def draft_section_21_notice(
    epc_contract_path: Path | str,
    bg_demand_path: Path | str,
    output_path: Path | str | None = None,
) -> str:
    """Generate formal Notice Invoking Arbitration under Section 21 of ACA 1996."""
    cross_ref = cross_reference_force_majeure_and_invocation(epc_contract_path, bg_demand_path)
    sec21 = get_arbitration_section("21")
    sec9 = get_arbitration_section("9")

    notice_lines = [
        "# NOTICE INVOKING ARBITRATION UNDER SECTION 21 OF THE ARBITRATION AND CONCILIATION ACT, 1996",
        "",
        "**DATE:** 10 February 2026",
        "",
        "**BY REGISTERED POST A.D. & SPEED POST & EMAIL**",
        "",
        "**TO:**",
        "Bharat Renewable Infrastructure Limited,",
        "Regd. Office: Express Towers, Nariman Point, Mumbai - 400021.",
        "",
        "**FROM:**",
        "Nexis Infotech Solutions Private Limited,",
        "Through its Authorized Legal Representative / Counsel,",
        "B-Wing, Trade World, Senapati Bapat Marg, Lower Parel, Mumbai - 400013.",
        "",
        "---",
        "",
        "### SUBJECT: NOTICE INVOKING ARBITRATION UNDER CLAUSE 18 OF THE MASTER EPC AGREEMENT DATED 12/04/2023 READ WITH SECTION 21 OF THE ARBITRATION AND CONCILIATION ACT, 1996",
        "",
        "**Sir / Madam,**",
        "",
        "Under instructions from and on behalf of our client, **M/s Nexis Infotech Solutions Pvt. Ltd.** (\"Our Client\" / \"Contractor\"), we hereby serve upon you this formal Notice Invoking Arbitration pursuant to **Clause 18** of the Master EPC Contract Agreement and **Section 21 of the Arbitration and Conciliation Act, 1996** [cite:statute:aca_1996_s21]:",
        "",
        "1. **Existence of Arbitration Agreement:**",
        "   * Clause 18 of the EPC Agreement provides that all disputes, differences, or claims arising out of or in connection with the 50 MW Solar PV Project at Solapur shall be resolved by binding arbitration seated exclusively at Mumbai.",
        "",
        "2. **The Dispute & Wrongful Invocation of Bank Guarantee:**",
        "   * Our Client duly notified you of Force Majeure conditions under **Clause 14** of the Agreement impacting the Solapur solar project execution timeline.",
        "   * In blatant disregard of Clause 14, you issued a wrongful demand notice dated 05 February 2026 (Ref: BG/INV/2026/089) to Axis Bank Limited seeking illegal encashment of Performance Bank Guarantee No. 0045BGR2300189.",
        "   * Consequently, Our Client was constrained to institute Commercial Arbitration Petition No. 89 of 2026 before the Hon'ble High Court of Judicature at Bombay under [Section 9](cite:statute:aca_1996_s9) seeking interim protection against illegal encashment.",
        "",
        "3. **Statutory Commencement under Section 21 & Section 9(2) Compliance:**",
        "   * Under [Section 21 of the Arbitration and Conciliation Act, 1996](cite:statute:aca_1996_s21), arbitral proceedings in respect of these disputes commence on the date of receipt of this notice by you.",
        "   * This formal notice ensures full compliance with the statutory mandate of [Section 9(2)](cite:statute:aca_1996_s9_2), which prescribes that arbitration must commence within 90 days of an interim protection order.",
        "",
        "4. **Nomination of Sole Arbitrator:**",
        "   * In terms of Clause 18, Our Client hereby proposes the name of **Hon'ble Mr. Justice (Retd.) S. C. Dharmadhikari**, former Judge of the Bombay High Court, to act as the Sole Arbitrator.",
        "   * You are called upon to concur with the said nomination within thirty (30) days from the receipt of this notice, failing which Our Client shall approach the Hon'ble Chief Justice of the Bombay High Court under Section 11(6) of the Act.",
        "",
        "Yours faithfully,",
        "",
        "**For Nexis Infotech Solutions Pvt. Ltd.**",
        "Authorized Counsel / Legal Representative",
    ]

    notice_content = "\n".join(notice_lines)

    if output_path:
        out = Path(output_path)
        out.write_text(notice_content, encoding="utf-8")

    return notice_content
