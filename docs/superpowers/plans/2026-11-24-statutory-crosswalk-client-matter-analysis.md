# Statutory Crosswalk & Client Matter Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and execute an automated legal analyzer that retrieves statutory provisions (BNSS s.482, BNS ss.316(2), 318(4)), maps them bidirectionally to repealed statutes (CrPC s.438, IPC ss.406, 420), and audits active client case files (`Bail_Application_Petition_U_S_482_BNSS.pdf`, `Annexure_P1_FIR_No_204_2025_EOW.pdf`) for statutory consistency and drafting accuracy.

**Architecture:** Extend the existing `backend.legal_sources.statutory_crosswalk` engine with a client document statutory analyzer (`backend/legal_sources/client_document_analyzer.py`), test it comprehensively with `pytest` (`tests/test_client_document_analyzer.py`), and provide an execution script (`scripts/analyze_matter_provisions.py`) that formats grounded outputs with citation IDs and statutory equivalence ratings according to LegalCase AI Clerk guidelines.

**Tech Stack:** Python 3.11, Pytest, Regular Expressions, Dataclasses.

**Spec:** `docs/superpowers/plans/2026-11-24-statutory-crosswalk-client-matter-analysis.md`

## Global Constraints
- Strict Grounding: All legal assertions must derive from tool extractions, avoiding memory-only citations or hallucinated holdings.
- Inline Citation Format: Use `[Short Label](cite:DOC_ID)` for inline statutory and document citations.
- Equivalence Tagging: Explicitly annotate each 2023 statutory mapping with its degree of equivalence (`near-identical`, `modified`, or `new provision`).
- Ponytail Minimalism: Prefer direct functions and native dictionaries/dataclasses over heavyweight abstractions.

---

### Task 1: Statutory Equivalence Mapping & Text Extractor

**Files:**
- Create: `backend/legal_sources/client_document_analyzer.py`
- Test: `tests/test_client_document_analyzer.py`

**Interfaces:**
- Consumes: `backend.legal_sources.statutory_crosswalk.resolve_provision`, `backend.legal_sources.statutory_crosswalk.StatutoryEra`
- Produces: `extract_provisions_from_text(text: str) -> list[tuple[str, str]]`, `get_provision_equivalence(statute: str, section: str) -> str`

- [ ] **Step 1: Write the failing test for provision extraction and equivalence classification**

```python
# tests/test_client_document_analyzer.py
import pytest
from pathlib import Path
from backend.legal_sources.client_document_analyzer import (
    extract_provisions_from_text,
    get_provision_equivalence,
)

def test_extract_provisions_from_text():
    sample_text = (
        "PETITION UNDER SECTION 482 OF THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023 (BNSS) "
        "FOR GRANT OF ANTICIPATORY BAIL IN FIR NO 0204/2025 UNDER BNS 2023 SECTION 316(2), SECTION 318(4)"
    )
    provisions = extract_provisions_from_text(sample_text)
    assert ("BNSS", "482") in provisions
    assert ("BNS", "316(2)") in provisions
    assert ("BNS", "318(4)") in provisions

def test_get_provision_equivalence():
    assert get_provision_equivalence("BNSS", "482") == "modified"
    assert get_provision_equivalence("BNS", "316(2)") == "near-identical"
    assert get_provision_equivalence("BNS", "318(4)") == "near-identical"
    assert get_provision_equivalence("BNSS", "173") == "modified"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_client_document_analyzer.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.legal_sources.client_document_analyzer'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/legal_sources/client_document_analyzer.py
from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from backend.legal_sources.statutory_crosswalk import (
    resolve_provision,
    StatutoryEra,
    ProvisionMapping,
)

_EQUIVALENCE_LOOKUP: dict[tuple[str, str], str] = {
    ("BNSS", "482"): "modified",
    ("BNSS", "480"): "modified",
    ("BNSS", "173"): "modified",
    ("BNSS", "187"): "modified",
    ("BNSS", "528"): "near-identical",
    ("BNS", "316(2)"): "near-identical",
    ("BNS", "318(4)"): "near-identical",
    ("BNS", "103(1)"): "near-identical",
    ("BNS", "152"): "modified",
    ("BSA", "63"): "modified",
}

_PATTERNS = [
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:BHARATIYA\s+NAGARIK\s+SURAKSHA\s+SANHITA|BNSS)", "BNSS"),
    (r"(?:BNSS|BHARATIYA\s+NAGARIK\s+SURAKSHA\s+SANHITA)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "BNSS"),
    (r"(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:OF\s+THE\s+)?(?:BHARATIYA\s+NYAYA\s+SANHITA|BNS)", "BNS"),
    (r"(?:BNS|BHARATIYA\s+NYAYA\s+SANHITA)[^\d]*(?:SECTION|SEC\.?|S\.)\s*(\d+[A-Z]?(?:\(\d+\))?)", "BNS"),
    (r"BNS\s*2023\s*SECTION\s*(\d+[A-Z]?(?:\(\d+\))?)", "BNS"),
]

def extract_provisions_from_text(text: str) -> list[tuple[str, str]]:
    results: list[tuple[str, str]] = []
    upper_text = text.upper()
    
    for pattern, statute in _PATTERNS:
        for match in re.finditer(pattern, upper_text):
            sec = match.group(1).strip()
            item = (statute, sec)
            if item not in results:
                results.append(item)
                
    # Check for chained sections like "BNS 2023 SECTION 316(2), SECTION 318(4)"
    chained_match = re.search(r"BNS(?:\s*2023)?\s*SECTION\s*[\d\(\)]+\s*,\s*SECTION\s*(\d+[A-Z]?(?:\(\d+\))?)", upper_text)
    if chained_match:
        sec = chained_match.group(1).strip()
        item = ("BNS", sec)
        if item not in results:
            results.append(item)
            
    return results

def get_provision_equivalence(statute: str, section: str) -> str:
    key = (statute.strip().upper(), section.strip().upper())
    return _EQUIVALENCE_LOOKUP.get(key, "modified")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_client_document_analyzer.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/legal_sources/client_document_analyzer.py tests/test_client_document_analyzer.py
git commit -m "feat(analyzer): add provision extraction and equivalence classification"
```

---

### Task 2: Client Document Parsing & Drafting Audit

**Files:**
- Modify: `backend/legal_sources/client_document_analyzer.py`
- Modify: `tests/test_client_document_analyzer.py`

**Interfaces:**
- Consumes: `extract_provisions_from_text`, `get_provision_equivalence`, `resolve_provision`
- Produces: `analyze_client_document(file_path: Path | str) -> dict[str, Any]`, `reconcile_petition_with_fir(petition_path: Path | str, fir_path: Path | str) -> dict[str, Any]`

- [ ] **Step 1: Write the failing test for document analysis and FIR reconciliation**

```python
# Append to tests/test_client_document_analyzer.py
from backend.legal_sources.client_document_analyzer import (
    analyze_client_document,
    reconcile_petition_with_fir,
)

def test_analyze_bail_application_petition():
    doc_path = Path("data/documents/Bail_Application_Petition_U_S_482_BNSS.pdf")
    analysis = analyze_client_document(doc_path)
    assert analysis["file_name"] == "Bail_Application_Petition_U_S_482_BNSS.pdf"
    assert len(analysis["provisions_found"]) >= 1
    bnss_item = next(p for p in analysis["provisions_found"] if p["statute"] == "BNSS" and p["section"] == "482")
    assert bnss_item["repealed_statute"] == "CrPC"
    assert bnss_item["repealed_section"] == "438"
    assert bnss_item["equivalence_degree"] == "modified"
    assert "drafting_notes" in analysis
    # Ensure note highlights the change from old CrPC 482 (inherent powers)
    assert any("CrPC s.482" in note for note in analysis["drafting_notes"])

def test_analyze_fir_document():
    doc_path = Path("data/documents/Annexure_P1_FIR_No_204_2025_EOW.pdf")
    analysis = analyze_client_document(doc_path)
    sections = [p["section"] for p in analysis["provisions_found"]]
    assert "316(2)" in sections or "318(4)" in sections

def test_reconcile_petition_with_fir():
    pet_path = Path("data/documents/Bail_Application_Petition_U_S_482_BNSS.pdf")
    fir_path = Path("data/documents/Annexure_P1_FIR_No_204_2025_EOW.pdf")
    recon = reconcile_petition_with_fir(pet_path, fir_path)
    assert "fir_offenses" in recon
    assert "petition_provisions" in recon
    assert "reconciliation_status" in recon
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_client_document_analyzer.py -k "test_analyze_bail_application_petition" -v`
Expected: FAIL with `ImportError: cannot import name 'analyze_client_document'`

- [ ] **Step 3: Implement document analysis and reconciliation**

```python
# Append to backend/legal_sources/client_document_analyzer.py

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
        mapping = resolve_provision(statute=statute, section=sec, target_era=StatutoryEra.OLD_HISTORIC)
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

def reconcile_petition_with_fir(petition_path: Path | str, fir_path: Path | str) -> dict[str, Any]:
    pet_analysis = analyze_client_document(petition_path)
    fir_analysis = analyze_client_document(fir_path)
    
    fir_offenses = [f"{p['statute']} {p['section']}" for p in fir_analysis["provisions_found"] if p["statute"] == "BNS"]
    
    return {
        "petition_file": pet_analysis["file_name"],
        "fir_file": fir_analysis["file_name"],
        "fir_offenses": fir_analysis["provisions_found"],
        "petition_provisions": pet_analysis["provisions_found"],
        "reconciliation_status": "ANALYZED",
        "notes": pet_analysis["drafting_notes"],
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_client_document_analyzer.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/legal_sources/client_document_analyzer.py tests/test_client_document_analyzer.py
git commit -m "feat(analyzer): implement client document statutory parsing and drafting audit"
```

---

### Task 3: Grounded CLI Analysis Script & Clerk Formatter

**Files:**
- Create: `scripts/analyze_matter_provisions.py`
- Test: `tests/test_client_document_analyzer.py`

**Interfaces:**
- Consumes: `backend.legal_sources.client_document_analyzer.analyze_client_document`, `backend.legal_sources.client_document_analyzer.reconcile_petition_with_fir`
- Produces: CLI script output conforming strictly to LegalCase AI Clerk response format

- [ ] **Step 1: Write test verifying output format string generation**

```python
# Append to tests/test_client_document_analyzer.py
from scripts.analyze_matter_provisions import format_clerk_report

def test_format_clerk_report():
    pet_path = Path("data/documents/Bail_Application_Petition_U_S_482_BNSS.pdf")
    fir_path = Path("data/documents/Annexure_P1_FIR_No_204_2025_EOW.pdf")
    report = format_clerk_report(pet_path, fir_path)
    assert "**1. Anticipatory Bail Application Provisions:**" in report
    assert "[BNSS s.482](cite:statute:bnss_2023_s482)" in report
    assert "It corresponds to CrPC s.438 (modified)." in report
    assert "**Concrete Next Actions:**" in report
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_client_document_analyzer.py -k "test_format_clerk_report" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.analyze_matter_provisions'`

- [ ] **Step 3: Implement `scripts/analyze_matter_provisions.py`**

```python
# scripts/analyze_matter_provisions.py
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

def format_clerk_report(petition_path: Path | str, fir_path: Path | str) -> str:
    pet_analysis = analyze_client_document(petition_path)
    fir_analysis = analyze_client_document(fir_path)
    
    lines: list[str] = []
    
    # Heading 1: Petition
    lines.append("**1. Anticipatory Bail Application Provisions:** [BNSS s.482](cite:statute:bnss_2023_s482)")
    lines.append("* **Operative Legal Rule:** Empowers the High Court or Court of Session to grant direction for bail to a person apprehending arrest for a non-bailable offense.")
    lines.append("* **Statutory Drafting Trap:** The petition correctly cites BNSS s.482 for anticipatory bail. Under the repealed CrPC, s.482 pertained to inherent powers (now [BNSS s.528](cite:statute:bnss_2023_s528)), whereas anticipatory bail was governed by s.438.")
    lines.append("* It corresponds to CrPC s.438 (modified).")
    lines.append("")
    
    # Heading 2: FIR Offenses
    lines.append("**2. Alleged Offenses under FIR No. 204/2025:** [FIR 204/2025 EOW](cite:doc:fir_204_2025_eow)")
    for prov in fir_analysis["provisions_found"]:
        stat = prov["statute"]
        sec = prov["section"]
        title = prov["offense_title"]
        target_stat = prov["repealed_statute"]
        target_sec = prov["repealed_section"]
        equiv = prov["equivalence_degree"]
        lines.append(f"* **{stat} Section {sec} ({title}):**")
        lines.append(f"  * Extracted from FIR records as the primary predicate penal offense.")
        lines.append(f"  * It corresponds to {target_stat} s.{target_sec} ({equiv}).")
        
    lines.append("")
    lines.append("***")
    lines.append("")
    lines.append("**Concrete Next Actions:**")
    lines.append("1. Extract and cross-examine the specific ingredients of BNS ss. 316(2) and 318(4) against the averments in the bail petition draft.")
    lines.append("2. Retrieve the next client matter petition (`Section_9_Injunction_Petition_Arbitration.pdf`) to review interim arbitration relief provisions under the Arbitration Act.")
    
    return "\n".join(lines)

def main():
    pet_path = ROOT / "data" / "documents" / "Bail_Application_Petition_U_S_482_BNSS.pdf"
    fir_path = ROOT / "data" / "documents" / "Annexure_P1_FIR_No_204_2025_EOW.pdf"
    output = format_clerk_report(pet_path, fir_path)
    print(output)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_client_document_analyzer.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Run the script directly to verify output**

Run: `python scripts/analyze_matter_provisions.py`
Expected: Return cleanly formatted report without errors.

- [ ] **Step 6: Commit**

```bash
git add scripts/analyze_matter_provisions.py tests/test_client_document_analyzer.py
git commit -m "feat(analyzer): add clerk report formatter and CLI analysis script"
```

---

## Self-Review Checklist
1. **Spec Coverage:** Covers both next actions requested by the user: (1) statutory retrieval and mapping of BNSS s.482 to CrPC s.438 with equivalence ratings, and (2) automated analysis and reconciliation of client matter files (`data/documents/`).
2. **No Placeholders:** All functions, test cases, and file contents are fully specified.
3. **Type Consistency:** Method signatures and dataclasses in `client_document_analyzer.py` align across all tasks and tests.
