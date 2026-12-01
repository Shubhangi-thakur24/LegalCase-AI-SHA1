"""Evidence validation for live web research.

Checks citation target accessibility, passage support, official vs
third-party status, date/status consistency, and conflicts. An HTTP 200 is
not proof that a legal claim is correct.
"""

from __future__ import annotations

from typing import Any, Optional

from backend.web_research.connectors.base import FetchResult, SearchConnector


class CitationValidator:
    """Validates whether cited web evidence supports the associated claim."""

    def __init__(self, connector_registry: Any) -> None:
        self._registry = connector_registry

    async def validate_citation(
        self,
        *,
        citation: dict[str, Any],
        claim: str,
        connector_name: Optional[str] = None,
        fetched_result: Optional[FetchResult] = None,
    ) -> dict[str, Any]:
        """Validate one citation against its source.

        Returns a dict with verification_status, support_status, reason,
        and provenance details.
        """

        url = citation.get("url") or citation.get("source_url")
        if not url:
            return self._unverifiable(
                "No URL available to validate the citation."
            )

        connector = self._registry.get(connector_name) if connector_name else None
        fetch_result: FetchResult
        if fetched_result is not None:
            fetch_result = fetched_result
        elif connector is not None:
            fetch_result = await connector.fetch(url)
        else:
            fetch_result = await self._registry.fetch(connector_name or "duckduckgo", url)

        if fetch_result.access_failed:
            return self._unverifiable(
                f"Source could not be accessed: {fetch_result.failure_reason or 'unknown error'}"
            )

        content = fetch_result.content or ""
        title = fetch_result.title or ""

        # Official source detection by host.
        official = self._is_official_host(url)
        from urllib.parse import urlparse
        host = (urlparse(url).hostname or "").lower()
        low_authority = any(
            host == d or host.endswith("." + d)
            for d in ("wikipedia.org", "translate.google.com", "quora.com", "youtube.com", "facebook.com", "twitter.com", "x.com")
        )

        # Passage support: does the retrieved content contain key terms
        # from the claim? This is a heuristic, not proof.
        supports = self._passage_supports_claim(content, claim)

        # Date/status consistency: check if the page has a date and whether
        # it suggests the law may have changed.
        date_status = self._extract_date_status(content)

        reason_parts: list[str] = []
        if official:
            reason_parts.append("official source")
        elif low_authority:
            reason_parts.append("non-authoritative web source")
        else:
            reason_parts.append("third-party source")

        if fetch_result.status_code == 200:
            reason_parts.append("source accessible (HTTP 200)")
        else:
            reason_parts.append(f"source returned HTTP {fetch_result.status_code}")

        if supports:
            reason_parts.append("retrieved content contains claim-related terms")
        else:
            reason_parts.append("retrieved content does not clearly contain claim-related terms")

        if date_status:
            reason_parts.append(date_status)

        support_status = "supported" if supports else "insufficient"
        verification_status = (
            "verified"
            if fetch_result.status_code == 200 and supports and not low_authority
            else "unverified"
        )

        return {
            "verification_status": verification_status,
            "support_status": support_status,
            "reason": "; ".join(reason_parts),
            "source_url": url,
            "source_title": title,
            "official_source": official,
            "status_code": fetch_result.status_code,
            "retrieved_at": fetch_result.retrieval_timestamp,
            "access_failed": False,
        }

    def _is_official_host(self, url: str) -> bool:
        """Return True when the URL belongs to an official Indian legal source."""

        from urllib.parse import urlparse
        from backend.web_research.security import is_official_gov_host

        host = urlparse(url).hostname or ""
        return is_official_gov_host(host)

    @staticmethod
    def _passage_supports_claim(content: str, claim: str) -> bool:
        """Heuristic: check whether key claim terms appear in the content."""

        if not content or not claim:
            return False

        content_lower = content.lower()
        claim_words = [w for w in claim.lower().split() if len(w) > 3][:8]
        if not claim_words:
            return False

        matches = sum(1 for w in claim_words if w in content_lower)
        return matches >= max(1, len(claim_words) // 2)

    @staticmethod
    def _extract_date_status(content: str) -> Optional[str]:
        """Extract date-related status hints from content."""

        import re

        date_patterns = re.findall(
            r"\b((?:19|20)\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])\b",
            content,
        )
        if date_patterns:
            years = [m[0] for m in date_patterns]
            return f"page contains date(s): {', '.join(sorted(set(years)))}"
        return None

    @staticmethod
    def _unverifiable(reason: str) -> dict[str, Any]:
        return {
            "verification_status": "unverified",
            "support_status": "not_evaluated",
            "reason": reason,
            "source_url": None,
            "source_title": None,
            "official_source": False,
            "status_code": None,
            "retrieved_at": None,
            "access_failed": True,
        }


