"""Client Document Statutory Analyzer.

Extracts statutory references from legal documents (petitions, FIRs),
maps them between new (BNS/BNSS/BSA) and old (IPC/CrPC/IEA) regimes,
and assesses statutory equivalence ratings.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from backend.legal_sources.statutory_crosswalk import (
    resolve_provision,
    StatutoryEra,
    ProvisionMapping,
    get_arbitration_section,
    ArbitrationSection,
    get_rera_section,
    RERASection,
    get_constitution_article,
    ConstitutionArticle,
    get_rfctlarr_section,
    RFCTLARRSection,
)

_EQUIVALENCE_LOOKUP: dict[tuple[str, str], str] = {
    ("BNSS", "482"): "modified",
    ("BNSS", "480"): "modified",
    ("BNSS", "491"): "modified",
    ("BNSS", "492"): "near-identical",
    ("BNSS", "35(3)"): "modified",
    ("BNSS", "173"): "modified",
    ("BNSS", "187"): "modified",
    ("BNSS", "528"): "near-identical",
    ("BNS", "316(2)"): "near-identical",
    ("BNS", "318(4)"): "near-identical",
    ("BNS", "103(1)"): "near-identical",
    ("BNS", "152"): "modified",
    ("BSA", "63"): "modified",
    ("ACA", "9"): "standalone",
    ("ACA", "11(6)"): "standalone",
    ("ACA", "11"): "standalone",
    ("ACA", "21"): "standalone",
    ("RERA", "18"): "standalone",
    ("RERA", "31"): "standalone",
    ("CONST", "14"): "constitutional",
    ("CONST", "32"): "constitutional",
    ("RFCTLARR", "64"): "modified",
}

_PATTERNS = [
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:BHARATIYA\s+NAGARIK\s+SURAKSHA\s+SANHITA|BNSS)", "BNSS"),
    (r"(?:BNSS|BHARATIYA\s+NAGARIK\s+SURAKSHA\s+SANHITA)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "BNSS"),
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:BHARATIYA\s+NYAYA\s+SANHITA|BNS)", "BNS"),
    (r"(?:BNS|BHARATIYA\s+NYAYA\s+SANHITA)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "BNS"),
    (r"BNS\s*2023\s*SECTION\s*(\d+[A-Z]?(?:\(\d+\))?)", "BNS"),
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:ARBITRATION\s+AND\s+CONCILIATION\s+ACT|ARBITRATION\s+ACT)", "ACA"),
    (r"(?:ARBITRATION\s+AND\s+CONCILIATION\s+ACT|ARBITRATION\s+ACT)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "ACA"),
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:REAL\s+ESTATE\s+\(REGULATION\s+AND\s+DEVELOPMENT\)\s+ACT|RERA\s+ACT|RERA)", "RERA"),
    (r"(?:RERA\s+ACT|RERA)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "RERA"),
    (r"(?:ARTICLE|ART\.?)\s*(\d+[A-Z]?)\s*(?:OF\s+THE\s+)?(?:CONSTITUTION\s+OF\s+INDIA|CONSTITUTION)", "CONST"),
    (r"(?:CONSTITUTION\s+OF\s+INDIA|CONSTITUTION)[^\d]*(?:ARTICLE|ART\.?)\s*(\d+[A-Z]?)", "CONST"),
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:RFCTLARR\s+ACT|RFCTLARR)", "RFCTLARR"),
    (r"(?:RFCTLARR\s+ACT|RFCTLARR)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "RFCTLARR"),
]


def extract_provisions_from_text(text: str) -> list[tuple[str, str]]:
    """Extract (statute, section) tuples from legal text."""
    results: list[tuple[str, str]] = []
    upper_text = text.upper()

    for pattern, statute in _PATTERNS:
        for match in re.finditer(pattern, upper_text):
            sec = match.group(1).strip()
            item = (statute, sec)
            if item not in results:
                results.append(item)

    # Check for chained sections like "BNS 2023 SECTION 316(2), SECTION 318(4)"
    chained_match = re.search(
        r"BNS(?:\s*2023)?\s*SECTION\s*[\d\(\)]+\s*,\s*SECTION\s*(\d+[A-Z]?(?:\(\d+\))?)",
        upper_text,
    )
    if chained_match:
        sec = chained_match.group(1).strip()
        item = ("BNS", sec)
        if item not in results:
            results.append(item)

    return results


def get_provision_equivalence(statute: str, section: str) -> str:
    """Return equivalence rating for a 2023 statutory provision."""
    key = (statute.strip().upper(), section.strip().upper())
    return _EQUIVALENCE_LOOKUP.get(key, "modified")


def _read_text_safely(file_path: Path | str) -> str:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="latin-1", errors="ignore")


def analyze_client_document(file_path: Path | str) -> dict[str, Any]:
    path = Path(file_path)
    raw_text = _read_text_safely(path)
    found_tuples = extract_provisions_from_text(raw_text)

    provisions_found: list[dict[str, Any]] = []
    drafting_notes: list[str] = []

    for statute, sec in found_tuples:
        if statute == "ACA":
            arb = get_arbitration_section(sec)
            info: dict[str, Any] = {
                "statute": "ACA",
                "section": sec,
                "doc_citation": f"[Arb. Act s.{sec}](cite:statute:aca_1996_s{sec.lower()})",
                "repealed_statute": None,
                "repealed_section": None,
                "offense_title": arb.title if arb else "Arbitration Act Provision",
                "equivalence_degree": "standalone",
            }
            provisions_found.append(info)
            if sec == "9":
                drafting_notes.append(
                    "Commercial Arbitration Note: Section 9 interim relief requires compliance with s.9(2) (90-day arbitral commencement mandate) "
                    "and s.9(3) (bar on Court intervention once Arbitral Tribunal is constituted unless Section 17 is inefficacious)."
                )
            continue

        if statute == "RERA":
            rera = get_rera_section(sec)
            info: dict[str, Any] = {
                "statute": "RERA",
                "section": sec,
                "doc_citation": f"[RERA s.{sec}](cite:statute:rera_2016_s{sec.lower()})",
                "repealed_statute": None,
                "repealed_section": None,
                "offense_title": rera.title if rera else "RERA Statutory Provision",
                "equivalence_degree": "standalone",
            }
            provisions_found.append(info)
            if sec in ("18", "31"):
                drafting_notes.append(
                    "RERA Regulatory Note: Section 31 complaint in Form M asserts statutory remedies under Section 18(1) for delay in possession beyond the contractual 36-month period."
                )
            continue

        if statute == "CONST":
            art = get_constitution_article(sec)
            info: dict[str, Any] = {
                "statute": "CONST",
                "section": sec,
                "doc_citation": f"[Const. a.{sec}](cite:statute:coi_1950_a{sec.lower()})",
                "repealed_statute": None,
                "repealed_section": None,
                "offense_title": art.title if art else "Constitutional Article",
                "equivalence_degree": "constitutional",
            }
            provisions_found.append(info)
            if sec == "32":
                drafting_notes.append(
                    "Constitutional Law Note: Direct Article 32 writ petition to Supreme Court enforces Fundamental Rights (Part III) via Mandamus."
                )
            elif sec == "14":
                drafting_notes.append(
                    "Constitutional Law Note: Article 14 bars arbitrary state action and retrospective alteration of examination/counselling eligibility rules."
                )
            continue

        if statute == "RFCTLARR":
            rf = get_rfctlarr_section(sec)
            info: dict[str, Any] = {
                "statute": "RFCTLARR",
                "section": sec,
                "doc_citation": f"[RFCTLARR s.{sec}](cite:statute:rfctlarr_2013_s{sec.lower()})",
                "repealed_statute": rf.repealed_statute if rf else "Land Acquisition Act, 1894",
                "repealed_section": rf.repealed_section if rf else "18",
                "offense_title": rf.title if rf else "Land Acquisition Reference",
                "equivalence_degree": rf.equivalence_degree if rf else "modified",
            }
            provisions_found.append(info)
            if sec == "64":
                drafting_notes.append(
                    "Land Acquisition Note: Section 64 reference requires establishing undervaluation under Section 26 and claiming 100% Solatium under Section 30(1)."
                )
            continue

        mapping = resolve_provision(
            statute=statute, section=sec, target_era=StatutoryEra.OLD_HISTORIC
        )
        equiv = get_provision_equivalence(statute, sec)

        info: dict[str, Any] = {
            "statute": statute,
            "section": sec,
            "doc_citation": f"[{statute} s.{sec}](cite:statute:{statute.lower()}_2023_s{sec.lower().replace('(', '_').replace(')', '')})",
            "repealed_statute": mapping.target_statute if mapping else None,
            "repealed_section": mapping.target_section if mapping else None,
            "offense_title": mapping.offense_title if mapping else "Unknown Provision",
            "equivalence_degree": equiv,
        }
        provisions_found.append(info)

        # Check specific drafting trap for BNSS s. 482
        if statute == "BNSS" and sec == "482":
            drafting_notes.append(
                "Critical Drafting Note: Under BNSS 2023, s.482 governs Anticipatory Bail (corresponding to repealed CrPC s.438). "
                "Do not confuse with repealed CrPC s.482 (Saving of Inherent Powers of High Court), which now corresponds to BNSS s.528."
            )

    return {
        "file_name": path.name,
        "file_path": str(path),
        "raw_text_length": len(raw_text),
        "provisions_found": provisions_found,
        "drafting_notes": drafting_notes,
    }


def reconcile_petition_with_fir(
    petition_path: Path | str, fir_path: Path | str
) -> dict[str, Any]:
    pet_analysis = analyze_client_document(petition_path)
    fir_analysis = analyze_client_document(fir_path)

    return {
        "petition_file": pet_analysis["file_name"],
        "fir_file": fir_analysis["file_name"],
        "fir_offenses": fir_analysis["provisions_found"],
        "petition_provisions": pet_analysis["provisions_found"],
        "reconciliation_status": "ANALYZED",
        "notes": pet_analysis["drafting_notes"],
    }


def compute_harera_delay_interest(
    principal_amount: float,
    start_date: str = "2024-03-13",
    as_of_date: str = "2026-11-24",
    sbi_mclr: float = 0.0885,
    margin: float = 0.02,
) -> dict[str, Any]:
    from datetime import date

    d1 = date.fromisoformat(start_date)
    d2 = date.fromisoformat(as_of_date)
    days = (d2 - d1).days
    annual_rate = sbi_mclr + margin
    accrued = principal_amount * annual_rate * (days / 365.0)
    monthly_payout = (principal_amount * annual_rate) / 12.0
    return {
        "principal_amount": principal_amount,
        "start_date": start_date,
        "as_of_date": as_of_date,
        "days_elapsed": days,
        "annual_interest_rate_percent": round(annual_rate * 100, 2),
        "accrued_interest": round(accrued, 2),
        "total_claim_amount": round(principal_amount + accrued, 2),
        "monthly_delay_payout": round(monthly_payout, 2),
    }


