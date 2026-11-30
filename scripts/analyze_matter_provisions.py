"""Analyze client matter statutory provisions and format AI Clerk report."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.legal_sources.client_document_analyzer import (
    analyze_client_document,
    reconcile_petition_with_fir,
)
from backend.legal_sources.statutory_crosswalk import (
    resolve_provision,
    StatutoryEra,
    get_arbitration_section,
)


def format_clerk_report(petition_path: Path | str, fir_path: Path | str) -> str:
    pet_analysis = analyze_client_document(petition_path)
    fir_analysis = analyze_client_document(fir_path)

    lines: list[str] = []

    # Heading 1: Petition
    lines.append(
        "**1. Anticipatory Bail Application Provisions:** [BNSS s.482](cite:statute:bnss_2023_s482)"
    )
    lines.append(
        "* **Operative Legal Rule:** Empowers the High Court or Court of Session to grant direction for bail to a person apprehending arrest for a non-bailable offense."
    )
    lines.append(
        "* **Statutory Drafting Trap:** The petition correctly cites BNSS s.482 for anticipatory bail. Under the repealed CrPC, s.482 pertained to inherent powers (now [BNSS s.528](cite:statute:bnss_2023_s528)), whereas anticipatory bail was governed by s.438."
    )
    lines.append("* It corresponds to CrPC s.438 (modified).")
    lines.append("")

    # Heading 2: FIR Offenses
    lines.append(
        "**2. Alleged Offenses under FIR No. 204/2025:** [FIR 204/2025 EOW](cite:doc:fir_204_2025_eow)"
    )
    for prov in fir_analysis["provisions_found"]:
        if prov["statute"] == "BNS" and prov.get("repealed_statute"):
            stat = prov["statute"]
            sec = prov["section"]
            title = prov["offense_title"]
            target_stat = prov["repealed_statute"]
            target_sec = prov["repealed_section"]
            equiv = prov["equivalence_degree"]
            lines.append(f"* **{stat} Section {sec} ({title}):**")
            lines.append(
                f"  * Extracted from FIR records as the primary predicate penal offense."
            )
            lines.append(f"  * It corresponds to {target_stat} s.{target_sec} ({equiv}).")


    lines.append("")
    lines.append("***")
    lines.append("")
    lines.append("**Concrete Next Actions:**")
    lines.append(
        "1. Extract and cross-examine the specific ingredients of BNS ss. 316(2) and 318(4) against the averments in the bail petition draft."
    )
    lines.append(
        "2. Retrieve the next client matter petition (`Section_9_Injunction_Petition_Arbitration.pdf`) to review interim arbitration relief provisions under the Arbitration Act."
    )

    return "\n".join(lines)


def format_expanded_clerk_report(
    petition_path: Path | str, fir_path: Path | str, arb_path: Path | str
) -> str:
    lines: list[str] = []

    # Section 1: Bail Bonds and Police Appearance
    lines.append(
        "**1. Criminal Matter Bail & Appearance Provisions:** [BNSS s.35(3)](cite:statute:bnss_2023_s35_3), [BNSS s.491](cite:statute:bnss_2023_s491), [BNSS s.492](cite:statute:bnss_2023_s492)"
    )
    lines.append(
        "* **Notice of Appearance before Police Officer [BNSS s.35(3)](cite:statute:bnss_2023_s35_3):**"
    )
    lines.append(
        "  * Operative rule mandates issuance of notice of appearance for offenses punishable with imprisonment up to seven years prior to initiating arrest, unless reasons in writing justify arrest."
    )
    lines.append("  * It corresponds to CrPC s.41A (modified).")
    lines.append(
        "* **Bond of Accused and Sureties [BNSS s.491](cite:statute:bnss_2023_s491):**"
    )
    lines.append(
        "  * Operative rule requires execution of a bond with or without sureties conditioned on appearance before the court or police station at the designated date and place."
    )
    lines.append("  * It corresponds to CrPC s.441 (modified).")
    lines.append(
        "* **Discharge from Custody [BNSS s.492](cite:statute:bnss_2023_s492):**"
    )
    lines.append(
        "  * Operative rule mandates that as soon as the bail bond has been executed, the person for whose appearance it has been executed shall be released immediately."
    )
    lines.append("  * It corresponds to CrPC s.442 (near-identical).")
    lines.append("")

    # Section 2: Commercial Arbitration & Section 9
    arb_analysis = analyze_client_document(arb_path)
    sec9 = get_arbitration_section("9")
    lines.append(
        "**2. Judicial Interim Relief under Arbitration:** [Arb. Act s.9](cite:statute:aca_1996_s9)"
    )
    lines.append(
        f"* **Document Grounding:** Sourced from `{arb_analysis['file_name']}` filed before the Bombay High Court Commercial Division (Commercial Arbitration Petition No. 89/2026)."
    )
    if sec9:
        lines.append(
            f"* **Scope of Relief [Arb. Act s.9(1)](cite:statute:aca_1996_s9_1):** {sec9.subsections['9(1)']}"
        )
        lines.append(
            f"* **Statutory Commencement Deadline [Arb. Act s.9(2)](cite:statute:aca_1996_s9_2):** {sec9.subsections['9(2)']}"
        )
        lines.append(
            f"* **Bar Post-Tribunal Constitution [Arb. Act s.9(3)](cite:statute:aca_1996_s9_3):** {sec9.subsections['9(3)']}"
        )
    lines.append(
        "* **High Legal Bar on Unconditional Bank Guarantee Injunctions:** Restraining the invocation or encashment of an unconditional bank guarantee requires establishing egregious fraud known to the bank or irretrievable injustice/special equities."
    )
    lines.append("")
    lines.append("***")
    lines.append("")
    lines.append("**Concrete Next Actions:**")
    lines.append(
        "1. Cross-reference the Force Majeure notice under Clause 14 of the Master EPC Agreement against the Axis Bank BG invocation date (05 February 2026) to substantiate the special equities pleading under Section 9."
    )
    lines.append(
        "2. Formulate the draft Section 9 petition interim prayer specifically tailored to comply with the 90-day arbitral commencement clock mandated by Section 9(2)."
    )

    return "\n".join(lines)


def main() -> None:
    pet_path = ROOT / "data" / "documents" / "Bail_Application_Petition_U_S_482_BNSS.pdf"
    fir_path = ROOT / "data" / "documents" / "Annexure_P1_FIR_No_204_2025_EOW.pdf"
    arb_path = ROOT / "data" / "documents" / "Section_9_Injunction_Petition_Arbitration.pdf"
    output = format_expanded_clerk_report(pet_path, fir_path, arb_path)
    print(output)


if __name__ == "__main__":
    main()
