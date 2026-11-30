from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Optional
from urllib.parse import urlparse

from backend.core.config import get_settings
from backend.agents.citation_verification.schemas import CitationVerificationResult

logger = logging.getLogger(__name__)


def normalize_citation(text: str) -> str:
    return " ".join(text.split())


def syntax_check(citation: str) -> str:
    if not citation.strip():
        return "invalid"
    # basic recognizable: contains year or section or v.
    if re.search(r"\b(19|20)\d{2}\b", citation) or re.search(r"\bsection\s+\d", citation, re.I) or " v. " in citation.lower() or " vs " in citation.lower():
        return "recognizable"
    return "unrecognized"


def verify(citation: str, claim: str = "", source_passage: str = "", source_id: Optional[str] = None) -> CitationVerificationResult:
    norm = normalize_citation(citation)
    syn = syntax_check(citation)
    mismatches = []
    # A caller-supplied source ID is a reference, not a corpus lookup.
    existence = "not_assessed"
    metadata_status = "not_assessed"
    # claim support
    if not source_passage:
        claim_support = "not_assessed"
    else:
        # simple containment check
        low_claim = claim.lower()
        low_pass = source_passage.lower()
        if claim and all(tok in low_pass for tok in low_claim.split()[:5] if len(tok) > 3):
            claim_support = "supported"
        elif claim:
            claim_support = "partially_supported"
        else:
            claim_support = "not_assessed"
    provenance = "not_assessed"
    explanation = "Citation syntax and supplied passage checked; no source-corpus lookup was performed."
    limitations = ["Source existence, metadata consistency, and current legal validity require an authoritative source lookup."]
    return CitationVerificationResult(
        original_citation=citation,
        normalized_citation=norm,
        syntax_status=syn,
        source_existence_status=existence,
        metadata_status=metadata_status,
        claim_support_status=claim_support,
        provenance_status=provenance,
        matched_source_id=None,
        source_references=[source_id] if source_id else [],
        mismatches=mismatches,
        explanation=explanation,
        limitations=limitations,
    )


async def verify_authoritative_source(
    citation: str,
    result: CitationVerificationResult,
) -> CitationVerificationResult:
    """Check a literal citation match on the official India Code, SCI, or eCourts sites."""
    settings = get_settings()
    if not getattr(settings, "web_search_enabled", False) or not citation.strip():
        return result
    if result.syntax_status != "recognizable":
        return result

    is_statute = bool(re.search(r"\b(section|article|order|rule|ipc|bns|crpc|bnss|cpc|bsa)\b|धारा|अनुच्छेद", citation, re.I))
    names = ("indiacode",) if is_statute else ("supreme_court", "ecourts_web")
    hosts = {
        "indiacode": {"indiacode.nic.in"},
        "supreme_court": {"main.sci.gov.in", "sci.gov.in"},
        "ecourts_web": {"services.ecourts.gov.in", "ecourts.gov.in"},
    }
    needle = re.sub(r"[^a-z0-9]+", "", citation.casefold())
    timeout = min(max(getattr(settings, "web_search_timeout_seconds", 5), 1), 8)
    deadline = asyncio.get_running_loop().time() + timeout
    try:
        from backend.web_research.bootstrap import build_registry

        registry = build_registry()
        for name in names:
            connector = registry.get(name)
            if connector is None:
                continue
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                break
            hits, _ = await asyncio.wait_for(connector.search(citation, top_k=2), timeout=remaining)
            for hit in hits[:2]:
                if (urlparse(hit.url).hostname or "").lower() not in hosts[name]:
                    continue
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                page = await asyncio.wait_for(connector.fetch(hit.url), timeout=remaining)
                haystack = re.sub(
                    r"[^a-z0-9]+", "",
                    f"{hit.title} {hit.snippet or ''} {page.title or ''} {page.content or ''}".casefold(),
                )
                if not page.access_failed and needle and needle in haystack:
                    return result.model_copy(update={
                        "source_existence_status": "verified",
                        "provenance_status": "official_source",
                        "matched_source_id": hit.url,
                        "authoritative_lookup_status": "MATCHED_OFFICIAL_SOURCE",
                        "verification_status": "UNVERIFIED",
                        "explanation": "The citation text was found on an official source; reporter metadata and current legal validity were not checked.",
                        "limitations": ["Reporter volume/page, bench strength, and subsequent overruling status remain unverified."],
                    })
    except Exception as exc:
        logger.info("Authoritative citation lookup unavailable (%s).", type(exc).__name__)
    return result.model_copy(update={"authoritative_lookup_status": "NO_EXACT_OFFICIAL_MATCH"})
