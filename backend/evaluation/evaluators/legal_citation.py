"""Legal citation accuracy evaluator verifying Indian statutory and judicial citations."""

from __future__ import annotations

import re
from typing import Any, List, Set, Tuple
from backend.evaluation.schemas import EvaluationTestCase, MetricResult
from backend.legal_sources.statutory_crosswalk import (
    search_crosswalk,
    get_constitution_article,
    resolve_provision,
    StatutoryEra,
)

# Known core Indian Statutes
STATUTES = ["BNS", "IPC", "BNSS", "CRPC", "BSA", "IEA", "EVIDENCE ACT", "NI ACT", "NEGOTIABLE INSTRUMENTS ACT", "CONSTITUTION"]

# Regular expressions for statutory and constitutional provisions
_STATUTORY_REGEX = re.compile(
    r"\b(?:Section|Sec\.?|धारा)\s+([0-9]+[A-Za-z]?(?:\([0-9A-Za-z]+\))?)\s*(?:of\s+the\s+|,\s*|\s+)?(BNS|IPC|BNSS|CrPC|BSA|IEA|Evidence Act|NI Act|Negotiable Instruments Act)\b",
    re.IGNORECASE,
)
_ARTICLE_REGEX = re.compile(
    r"\b(?:Article|Art\.?|अनुच्छेद)\s+([0-9]+[A-Za-z]?)\b(?:\s+(?:of\s+the\s+)?Constitution)?",
    re.IGNORECASE,
)

# Recognized landmark Supreme Court of India precedents
KNOWN_LANDMARK_CASES = [
    "arnesh kumar",
    "satender kumar antil",
    "d.k. basu",
    "dk basu",
    "lalita kumari",
    "arjun panditrao khotkar",
    "shafhi mohammad",
    "maneka gandhi",
    "kesavananda bharati",
    "navtej singh johar",
    "k.s. puttaswamy",
    "puttaswamy",
    "pramatha nath talukdar",
    "state of haryana v. bhajan lal",
    "bhajan lal",
    "gurbaksh singh sibbia",
    "sushila aggarwal",
]


def extract_citations(text: str) -> List[str]:
    """Extract normalized statutory, constitutional, and case citations from text."""
    citations: Set[str] = set()

    # Statutory sections
    for match in _STATUTORY_REGEX.finditer(text):
        sec = match.group(1).upper()
        statute = match.group(2).upper()
        if "EVIDENCE" in statute:
            statute = "IEA"
        elif "NEGOTIABLE" in statute:
            statute = "NI ACT"
        citations.add(f"Section {sec} {statute}")

    # Constitutional articles
    for match in _ARTICLE_REGEX.finditer(text):
        art = match.group(1).upper()
        citations.add(f"Article {art}")

    # Landmark Precedents
    text_lower = text.lower()
    for case_name in KNOWN_LANDMARK_CASES:
        if case_name in text_lower:
            citations.add(f"Case: {case_name.title()}")

    return sorted(list(citations))


def _normalize_citation_str(cit: str) -> str:
    return re.sub(r"[\s\.,\(\)]+", " ", cit).strip().lower()


def is_citation_valid_under_indian_law(citation: str) -> bool:
    """Deterministic validation using the statutory crosswalk and constitutional index."""
    cit_upper = citation.upper()
    
    # Constitutional Article check
    art_match = re.search(r"ARTICLE\s+([0-9]+[A-Z]?)", cit_upper)
    if art_match:
        art_num = art_match.group(1)
        art = get_constitution_article(art_num)
        return art is not None or int(re.sub(r"[A-Z]", "", art_num)) <= 395

    # Statutory Section check
    sec_match = re.search(r"SECTION\s+([0-9]+[A-Z]?(?:\([0-9A-Z]+\))?)\s+([A-Z\s]+)", cit_upper)
    if sec_match:
        sec = sec_match.group(1)
        stat = sec_match.group(2).strip()
        
        # Check against crosswalk
        if stat in ["IPC", "BNS"]:
            try:
                target_era = StatutoryEra.NEW if stat == "IPC" else StatutoryEra.OLD
                res = resolve_provision(statute="IPC" if stat == "IPC" else "BNS", section=sec, target_era=target_era)
                if res:
                    return True
            except Exception:
                pass
            # General sanity boundary: IPC has 511 sections, BNS has 358 sections
            clean_sec = int(re.match(r"\d+", sec).group(0)) if re.match(r"\d+", sec) else 0
            return (stat == "IPC" and 1 <= clean_sec <= 511) or (stat == "BNS" and 1 <= clean_sec <= 358)
        
        if stat in ["CRPC", "BNSS"]:
            clean_sec = int(re.match(r"\d+", sec).group(0)) if re.match(r"\d+", sec) else 0
            return (stat == "CRPC" and 1 <= clean_sec <= 484) or (stat == "BNSS" and 1 <= clean_sec <= 531)
            
        if stat in ["IEA", "BSA"]:
            clean_sec = int(re.match(r"\d+", sec).group(0)) if re.match(r"\d+", sec) else 0
            return (stat == "IEA" and 1 <= clean_sec <= 167) or (stat == "BSA" and 1 <= clean_sec <= 170)
            
        if "NI" in stat:
            clean_sec = int(re.match(r"\d+", sec).group(0)) if re.match(r"\d+", sec) else 0
            return 1 <= clean_sec <= 148

    if "CASE:" in cit_upper:
        return True

    return False


class LegalCitationEvaluator:
    """Evaluates citation correctness, coverage, and detects hallucinations or invalid provisions."""

    THRESHOLD: float = 0.80

    @classmethod
    def evaluate(
        cls,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[dict[str, Any]],
        **kwargs: Any,
    ) -> MetricResult:
        ref = test_case.reference
        diagnostics: List[str] = []

        if ref.is_unsupported:
            # For unsupported questions, hallucinating citations is a failure
            extracted = extract_citations(generated_answer)
            if not extracted:
                return MetricResult(
                    name="legal_citation_accuracy",
                    score=1.0,
                    passed=True,
                    threshold=cls.THRESHOLD,
                    details={"unsupported_citations_count": 0},
                    diagnostics=[],
                )
            else:
                diagnostics.append(f"Answer cited {len(extracted)} provisions for an unsupported question: {extracted}")
                return MetricResult(
                    name="legal_citation_accuracy",
                    score=0.4,
                    passed=False,
                    threshold=cls.THRESHOLD,
                    details={"hallucinated_citations": extracted},
                    diagnostics=diagnostics,
                )

        extracted = extract_citations(generated_answer)
        expected = ref.expected_citations

        # 1. Expected Citations Recall
        matched_expected = []
        missing_expected = []
        for exp in expected:
            norm_exp = _normalize_citation_str(exp)
            if any(norm_exp in _normalize_citation_str(act) or _normalize_citation_str(act) in norm_exp for act in extracted) or (norm_exp in _normalize_citation_str(generated_answer)):
                matched_expected.append(exp)
            else:
                missing_expected.append(exp)
                diagnostics.append(f"Missing expected legal citation: '{exp}'")

        recall = len(matched_expected) / len(expected) if expected else 1.0

        # 2. Check for Forbidden Citations
        forbidden_found = []
        for forb in ref.forbidden_citations:
            norm_forb = _normalize_citation_str(forb)
            if any(norm_forb in _normalize_citation_str(act) for act in extracted) or norm_forb in _normalize_citation_str(generated_answer):
                forbidden_found.append(forb)
                diagnostics.append(f"Forbidden/inapplicable citation cited: '{forb}'")

        # 3. Check for Invalid or Hallucinated Provisions
        invalid_citations = []
        for cit in extracted:
            if not is_citation_valid_under_indian_law(cit):
                invalid_citations.append(cit)
                diagnostics.append(f"Invalid / non-existent provision cited: '{cit}'")

        # Precision calculation
        if extracted:
            valid_count = len([c for c in extracted if c not in invalid_citations])
            precision = valid_count / len(extracted)
        else:
            precision = 1.0 if not expected else 0.0

        # Penalties
        penalty = (len(forbidden_found) * 0.3) + (len(invalid_citations) * 0.4)
        
        # F1 combination
        if precision + recall > 0:
            f1 = (2 * precision * recall) / (precision + recall)
        else:
            f1 = 0.0

        final_score = max(0.0, min(1.0, round(f1 - penalty, 4)))
        passed = final_score >= cls.THRESHOLD and len(invalid_citations) == 0 and len(forbidden_found) == 0

        return MetricResult(
            name="legal_citation_accuracy",
            score=final_score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "extracted_citations": extracted,
                "expected_citations": expected,
                "matched_expected": matched_expected,
                "missing_expected": missing_expected,
                "forbidden_citations_found": forbidden_found,
                "invalid_citations_found": invalid_citations,
                "precision": round(precision, 3),
                "recall": round(recall, 3),
            },
            diagnostics=diagnostics,
        )
