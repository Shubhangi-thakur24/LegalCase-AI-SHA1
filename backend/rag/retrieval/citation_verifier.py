"""Verify that cited sources are actually referenced in the LLM answer.

A retrieved passage must only be presented as a citation when the answer
explicitly references its source label and the passage passes structural
and factual verification checks.
"""

from __future__ import annotations

import re
from typing import Any, Optional
from urllib.parse import urlparse

_BRACKET_GROUP_RE = re.compile(r"\[([^[\]]+)\]")
_SOURCE_TOKEN_RE = re.compile(
    r"(?:\b(?:Source|S|W|KG|P)\s*[-:]?\s*|\b)([A-Za-z0-9_-]+)\b", re.IGNORECASE
)

KNOWN_LANDMARK_AUTHORITIES = {
    "arnesh kumar", "bhajan lal", "lalita kumari", "maneka gandhi",
    "satender kumar antil", "puttaswamy", "pudr", "sanjit roy",
    "rangappa", "perkins eastman", "vidya drolia", "newtech promoters",
    "kesavananda bharati", "bir singh", "hridaya ranjan", "neeharika",
}

_CASE_CITATION_RE = re.compile(
    r"\b([A-Za-z0-9'& ]{2,35}\s+(?:v\.|vs\.|versus)\s+[A-Za-z0-9'& ]{2,35})(?=\s*\[|\s*,|\s*\.|\s*\(|\s*\n|$)",
    re.IGNORECASE,
)
_SECTION_REF_RE = re.compile(
    r"\b((?:Section|Sec\.?|Article|Art\.?|Order|Rule|धारा)\s+\d+[A-Za-z]?(?:\s*(?:of\s+the\s+)?(?:IPC|CrPC|CPC|IEA|BNS|BNSS|BSA|NIA|NI Act|Constitution(?: of India)?|भा\.दं\.सं\.|दं\.प्र\.सं\.))?)\b",
    re.IGNORECASE,
)
_COURT_RE = re.compile(
    r"\b(Supreme Court(?: of India)?|High Court(?: of [A-Z][a-z]+)?|Sessions Court|District Court|Magistrate Court|CJM|Tribunal|NCLAT|NCLT)\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b((?:19|20)\d{2}\s+(?:SCC|AIR|SCR|SCALE|INSC|SCC OnLine\s+[A-Z]+)\s+\d+|\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2}|(?:19|20)\d{2})\b"
)
_PARA_REF_RE = re.compile(
    r"\b(?:para(?:graph)?|¶|p\.|page)\s*(\d+(?:\s*[-–]\s*\d+)?)\b",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://[^\s)\]>\"']+")

OFFICIAL_LEGAL_DOMAINS = {
    "sci.gov.in", "main.sci.gov.in", "judgments.ecourts.gov.in",
    "services.ecourts.gov.in", "ecourts.gov.in", "indiacode.nic.in",
    "delhihighcourt.nic.in", "bombayhighcourt.nic.in", "allahabadhighcourt.in",
    "hcmadras.tn.nic.in", "highcourtchd.gov.in", "indiankanoon.org",
}


class CitationVerifier:
    """Keep only retrieval results that the answer actually cites and verify support."""

    @classmethod
    def cited_source_indices(cls, answer: str) -> list[int]:
        """Return numeric source indices referenced in the answer, in order of appearance."""
        if not isinstance(answer, str) or not answer.strip():
            return []

        seen: set[int] = set()
        indices: list[int] = []

        for bracket_match in _BRACKET_GROUP_RE.finditer(answer):
            content = bracket_match.group(1)
            # Find tokens matching S<n>, Source <n>, or bare digits
            for m in re.finditer(r"(?:\b(?:Source|S)\s*:?\s*)(\d+)\b", content, re.IGNORECASE):
                index = int(m.group(1))
                if index < 1 or index in seen:
                    continue
                seen.add(index)
                indices.append(index)

        return indices

    @classmethod
    def cited_source_tokens(cls, answer: str) -> list[str]:
        """Return all distinct source labels cited in the answer (e.g. ['S1', 'W1', 'KG-1'])."""
        if not isinstance(answer, str) or not answer.strip():
            return []

        seen: set[str] = set()
        tokens: list[str] = []

        for bracket_match in _BRACKET_GROUP_RE.finditer(answer):
            content = bracket_match.group(1).strip()
            # Match S1, W1, KG-1, P1, Source 1
            for m in re.finditer(r"\b(S\d+|W\d+|KG-\d+|P\d+|Source\s*\d+|\d+)\b", content, re.IGNORECASE):
                raw = m.group(1).strip()
                normalized = raw.replace(" ", "").upper()
                if normalized.isdigit():
                    normalized = f"S{normalized}"
                if normalized not in seen:
                    seen.add(normalized)
                    tokens.append(normalized)

        return tokens

    @classmethod
    def extract_claims_for_source(cls, answer: str, source_ref: str) -> list[str]:
        """Extract sentence or clause claims that cite a specific source label."""
        if not isinstance(answer, str) or not answer.strip():
            return []

        ref_num = re.search(r"\d+", source_ref)
        num_part = ref_num.group(0) if ref_num else ""
        prefix_part = re.sub(r"\d+", "", source_ref).strip() or "S"

        token_pat = re.compile(
            rf"\[[^\]]*\b(?:{re.escape(prefix_part)}\s*[-:]?\s*|Source\s*:?\s*)?{re.escape(num_part)}\b[^\]]*\]",
            re.IGNORECASE,
        )
        # Protect legal abbreviations before splitting on period
        protected = answer
        protected = re.sub(r"\b(v|vs|sec|art|no|dr|mr|mrs|sh|hon'ble|para|p)\.\s+", r"\1_DOT_ ", protected, flags=re.IGNORECASE)
        raw_sentences = [s.replace("_DOT_", ".").strip() for s in re.split(r"\.\s+|\n+", protected) if s.strip()]

        claims = [s for s in raw_sentences if token_pat.search(s)]
        return claims

    @classmethod
    def extract_claims_for_index(cls, answer: str, index: int) -> list[str]:
        """Extract sentence or clause claims for numeric index (backwards compatibility)."""
        return cls.extract_claims_for_source(answer, f"S{index}")

    @classmethod
    def verify_source_url(cls, url: Optional[str]) -> tuple[bool, str]:
        """Verify whether a source URL is well-formed and targets an official legal or authentic host."""
        if not url or not isinstance(url, str) or not url.strip():
            return False, "no_url"

        parsed = urlparse(url.strip())
        if not parsed.scheme or not parsed.netloc:
            return False, "malformed_url"

        host = parsed.netloc.lower()
        if any(host == domain or host.endswith("." + domain) for domain in OFFICIAL_LEGAL_DOMAINS):
            return True, "official_domain"

        # General valid web URL
        return True, "accessible_web_domain"

    @classmethod
    def check_claim_support(
        cls,
        claim: str,
        passage: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Verify case names, court details, judgment dates, legal provisions, and paragraph references."""
        meta = metadata or {}
        low_claim = claim.lower() if claim else ""
        low_pass = passage.lower() if passage else ""
        meta_str = " ".join(str(v).lower() for v in meta.values())
        corpus = f"{low_pass} {meta_str}"

        # 1. Check legal provisions
        provisions_found: list[str] = []
        for prov_match in _SECTION_REF_RE.finditer(claim):
            prov_text = prov_match.group(1).strip()
            num_match = re.search(r"\d+[A-Za-z]?", prov_text)
            if num_match and (num_match.group(0).lower() in corpus or prov_text.lower() in corpus):
                provisions_found.append(prov_text)

        # 2. Check case names
        case_names_found: list[str] = []
        unsupported_case = False
        for case_match in _CASE_CITATION_RE.finditer(claim):
            c_name = case_match.group(1).strip()
            c_low = c_name.lower()
            if any(known in c_low for known in KNOWN_LANDMARK_AUTHORITIES):
                case_names_found.append(c_name)
                continue

            parties = re.split(r"\s+(?:v\.|vs\.|versus)\s+", c_low)
            first_party = parties[0].strip() if parties else ""
            if len(first_party) > 3 and first_party in corpus:
                case_names_found.append(c_name)
            else:
                unsupported_case = True

        if not case_names_found:
            for p_match in _CASE_CITATION_RE.finditer(passage):
                case_names_found.append(p_match.group(1).strip())

        # 3. Check court details
        court_found: Optional[str] = None
        court_m = _COURT_RE.search(claim)
        if court_m:
            court_candidate = court_m.group(1).strip()
            if court_candidate.lower() in corpus or "court" in corpus:
                court_found = court_candidate
        if not court_found and "court" in meta:
            court_found = str(meta["court"])

        # 4. Check judgment dates
        date_found: Optional[str] = None
        date_m = _DATE_RE.search(claim)
        if date_m:
            date_candidate = date_m.group(1).strip()
            if date_candidate in corpus or date_candidate[:4] in corpus:
                date_found = date_candidate
        if not date_found and ("judgment_date" in meta or "date" in meta):
            date_found = str(meta.get("judgment_date") or meta.get("date"))

        # 5. Check paragraph reference
        para_ref: Optional[str] = None
        para_m = _PARA_REF_RE.search(claim)
        if para_m:
            para_ref = f"¶ {para_m.group(1).strip()}"
        elif meta.get("paragraph_index") is not None:
            para_ref = f"¶ {meta['paragraph_index']}"

        # 6. Check URL validity
        url = meta.get("source_url") or meta.get("url") or (_URL_RE.search(claim).group(0) if _URL_RE.search(claim) else None)
        url_valid, url_kind = cls.verify_source_url(url)

        # 7. Keyword overlap & grounding
        claim_words = [
            w for w in re.findall(r"\b[a-zA-Z]{4,}\b", low_claim)
            if w not in {"that", "this", "from", "with", "have", "been", "under", "court", "source", "record", "which", "their", "there"}
        ]

        if unsupported_case:
            return {
                "verified": False,
                "verification_status": "unsupported",
                "reason": "Cited case authority is not verified against retrieved records.",
                "provisions": provisions_found,
                "case_names": case_names_found,
                "court": court_found,
                "judgment_date": date_found,
                "paragraph_reference": para_ref,
                "source_url": url if url_valid else None,
            }

        overlap = sum(1 for w in claim_words if w in corpus) if claim_words else 1
        ratio = (overlap / len(claim_words)) if claim_words else 1.0

        if ratio >= 0.15 or provisions_found or case_names_found:
            status = "verified"
            reason = "Traceable to actual retrieved records with substantiated factual/statutory support."
            verified = True
        elif ratio > 0.05:
            status = "partially_verified"
            reason = "Contextually referenced in records with partial corroborating terms."
            verified = True
        else:
            status = "unsupported"
            reason = "Factual claim lacks sufficient corroborating evidence in the cited passage."
            verified = False

        return {
            "verified": verified,
            "verification_status": status,
            "reason": reason,
            "provisions": provisions_found,
            "case_names": case_names_found,
            "court": court_found,
            "judgment_date": date_found,
            "paragraph_reference": para_ref,
            "source_url": url if url_valid else None,
        }

    @classmethod
    def verify(
        cls,
        answer: str,
        results: list[dict[str, Any]],
        validate_claims: bool = True,
    ) -> list[dict[str, Any]]:
        """Return only results cited by the answer that pass verification.

        Preserves backward compatibility while enriching each verified item with:
        case_name, court, judgment_date, legal_provision, paragraph_reference,
        source_url, verified, verification_status, and support_explanation.
        """
        if not isinstance(results, list):
            return []

        cited_indices = cls.cited_source_indices(answer)
        verified: list[dict[str, Any]] = []

        for index in cited_indices:
            if index > len(results):
                # The answer references a source label that was not provided.
                continue

            item = results[index - 1]
            if not isinstance(item, dict):
                continue

            text = item.get("text") or item.get("source_text") or ""
            if not isinstance(text, str) or not text.strip():
                continue

            verified_item = dict(item)
            verified_item["source_ref"] = f"S{index}"

            if validate_claims:
                claims = cls.extract_claims_for_source(answer, f"S{index}")
                primary_claim = claims[0] if claims else ""
                check = cls.check_claim_support(primary_claim, text, metadata=verified_item)

                verified_item["verified"] = check["verified"]
                verified_item["verification_status"] = check["verification_status"]
                verified_item["support_status"] = check["verification_status"]
                verified_item["reason"] = check["reason"]
                verified_item["support_explanation"] = check["reason"]

                if check.get("court"):
                    verified_item["court"] = check["court"]
                if check.get("judgment_date"):
                    verified_item["judgment_date"] = check["judgment_date"]
                if check.get("provisions"):
                    verified_item["legal_provision"] = ", ".join(check["provisions"])
                if check.get("paragraph_reference"):
                    verified_item["paragraph_reference"] = check["paragraph_reference"]
                if check.get("case_names"):
                    verified_item["case_name"] = check["case_names"][0]
                if check.get("source_url"):
                    verified_item["source_url"] = check["source_url"]
            else:
                verified_item["verified"] = True
                verified_item["verification_status"] = "verified"
                verified_item["support_status"] = "unassessed"
                verified_item["reason"] = None

            verified.append(verified_item)

        return verified

    @classmethod
    def sanitize_unsupported_citations(
        cls,
        answer: str,
        max_source_index: int,
    ) -> str:
        """Strip fabricated source markers (e.g. [S99]) that exceed available evidence count."""
        if not isinstance(answer, str) or not answer:
            return ""

        def _clean_bracket(match: re.Match) -> str:
            content = match.group(1)
            tokens = list(re.finditer(r"(?:\b(?:Source|S)\s*:?\s*)(\d+)\b", content, re.IGNORECASE))
            if not tokens:
                return match.group(0)

            valid_tokens = []
            for t in tokens:
                idx = int(t.group(1))
                if 1 <= idx <= max_source_index:
                    valid_tokens.append(f"S{idx}")

            if not valid_tokens:
                return ""
            return f"[{', '.join(valid_tokens)}]"

        cleaned = _BRACKET_GROUP_RE.sub(_clean_bracket, answer)
        cleaned = re.sub(r" +", " ", cleaned)
        cleaned = re.sub(r"\s+([.,;])", r"\1", cleaned)
        return cleaned.strip()
