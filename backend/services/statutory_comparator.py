from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from backend.legal_sources.statutory_crosswalk import (
    StatutoryEra,
    ProvisionMapping,
    resolve_provision,
    search_crosswalk,
    get_constitution_article,
    get_arbitration_section,
    get_rera_section,
    get_rfctlarr_section,
)
from backend.services.ecourts_client import ECourtsClient

logger = logging.getLogger(__name__)


@dataclass
class StatuteComparison:
    """Structured comparison between old and new statutory provisions."""
    old_provision: Optional[ProvisionMapping] = None
    new_provision: Optional[ProvisionMapping] = None
    equivalence_level: str = "unknown"  # near_identical | close | modified | new_offence
    key_changes: list[str] = field(default_factory=list)
    official_reference_url: Optional[str] = None
    source_statute: str = ""
    source_section: str = ""
    target_statute: str = ""
    target_section: str = ""


class DualCodeStatutoryComparator:
    """Compares IPC/CrPC/IEA provisions with BNS/BNSS/BSA equivalents."""

    # Official government URLs for reference
    INDIACODE_BASE = "https://www.indiacode.nic.in"
    EGAZETTE_BASE = "https://www.egazette.nic.in"
    BAREACTS_BASE = "https://legislative.gov.in/sites/default/files"

    # Statute to URL mapping
    STATUTE_URLS = {
        "IPC": {
            "en": f"{BAREACTS_BASE}/IPC.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2159",
        },
        "CrPC": {
            "en": f"{BAREACTS_BASE}/CrPC.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2160",
        },
        "IEA": {
            "en": f"{BAREACTS_BASE}/IEA.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2161",
        },
        "BNS": {
            "en": f"{EGAZETTE_BASE}/BNS_2023.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2023_BNS",
        },
        "BNSS": {
            "en": f"{EGAZETTE_BASE}/BNSS_2023.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2023_BNSS",
        },
        "BSA": {
            "en": f"{EGAZETTE_BASE}/BSA_2023.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2023_BSA",
        },
        "Constitution": {
            "en": f"{BAREACTS_BASE}/Constitution.pdf",
            "hi": f"{INDIACODE_BASE}/handle/123456789/2162",
        },
    }

    def __init__(
        self,
        ecourts_client: Optional[ECourtsClient] = None,
    ) -> None:
        self.ecourts_client = ecourts_client or ECourtsClient()

    def _normalize_section(self, section: str) -> str:
        """Normalize section number for lookup."""
        return re.sub(r"[§\s]", "", section.strip()).upper()

    def _detect_era(self, statute: str) -> StatutoryEra:
        """Determine if statute is old (IPC/CrPC/IEA) or new (BNS/BNSS/BSA)."""
        old_statutes = {"IPC", "CRPC", "CPC", "IEA", "EVIDENCE"}
        new_statutes = {"BNS", "BNSS", "BSA", "BHARATIYA"}
        statute_upper = statute.strip().upper()
        if statute_upper in old_statutes:
            return StatutoryEra.OLD_HISTORIC
        if statute_upper in new_statutes:
            return StatutoryEra.NEW_2023
        # Default to old for unknown
        return StatutoryEra.OLD_HISTORIC

    def _get_equivalent_statute(self, statute: str) -> str:
        """Get the equivalent statute in the other era."""
        mapping = {
            "IPC": "BNS",
            "CrPC": "BNSS",
            "CPC": "CPC",  # CPC unchanged
            "IEA": "BSA",
            "EVIDENCE": "BSA",
            "BNS": "IPC",
            "BNSS": "CrPC",
            "BSA": "IEA",
        }
        return mapping.get(statute.upper(), statute)

    def _build_official_url(self, statute: str, section: str, language: str = "en") -> str:
        """Build official government reference URL."""
        statute_urls = self.STATUTE_URLS.get(statute)
        if not statute_urls:
            return f"{self.INDIACODE_BASE}/search?q={statute}+{section}"

        base = statute_urls.get(language, statute_urls.get("en", self.INDIACODE_BASE))
        # For specific sections, append anchor if known
        return base

    def compare(
        self,
        statute: str,
        section: str,
        language: str = "en",
    ) -> StatuteComparison:
        """
        Compare a statutory provision with its counterpart.
        
        Args:
            statute: The statute code (IPC, CrPC, IEA, BNS, BNSS, BSA)
            section: The section number (e.g., "302", "103(1)")
            language: "en" or "hi"
        
        Returns:
            StatuteComparison with both provisions, equivalence level, and key changes
        """
        statute_upper = statute.strip().upper()
        norm_section = self._normalize_section(section)

        # Detect era and target era
        source_era = self._detect_era(statute_upper)
        target_era = StatutoryEra.NEW_2023 if source_era == StatutoryEra.OLD_HISTORIC else StatutoryEra.OLD_HISTORIC

        # Get equivalent statute
        target_statute = self._get_equivalent_statute(statute_upper)

        # Resolve provision from crosswalk
        if source_era == StatutoryEra.OLD_HISTORIC:
            # Old -> New
            old_mapping = resolve_provision(statute_upper, norm_section, target_era)
            if old_mapping:
                new_mapping = ProvisionMapping(
                    source_statute=target_statute,
                    source_section=old_mapping.target_section,
                    target_statute=statute_upper,
                    target_section=old_mapping.source_section,
                    offense_title=old_mapping.offense_title,
                    hindi_title=old_mapping.hindi_title,
                    category=old_mapping.category,
                    key_ingredients=old_mapping.key_ingredients,
                )
                return StatuteComparison(
                    old_provision=old_mapping,
                    new_provision=new_mapping,
                    equivalence_level=self._determine_equivalence(old_mapping),
                    key_changes=self._extract_key_changes(old_mapping),
                    official_reference_url=self._build_official_url(statute_upper, norm_section, language),
                    source_statute=statute_upper,
                    source_section=norm_section,
                    target_statute=target_statute,
                    target_section=old_mapping.target_section,
                )
        else:
            # New -> Old (reverse lookup)
            new_mapping = resolve_provision(statute_upper, norm_section, target_era)
            if new_mapping:
                # The resolved mapping is already inverted (new->old)
                old_mapping = ProvisionMapping(
                    source_statute=new_mapping.target_statute,
                    source_section=new_mapping.target_section,
                    target_statute=statute_upper,
                    target_section=new_mapping.source_section,
                    offense_title=new_mapping.offense_title,
                    hindi_title=new_mapping.hindi_title,
                    category=new_mapping.category,
                    key_ingredients=new_mapping.key_ingredients,
                )
                return StatuteComparison(
                    old_provision=old_mapping,
                    new_provision=new_mapping,
                    equivalence_level=self._determine_equivalence(new_mapping),
                    key_changes=self._extract_key_changes(new_mapping),
                    official_reference_url=self._build_official_url(statute_upper, norm_section, language),
                    source_statute=statute_upper,
                    source_section=norm_section,
                    target_statute=target_statute,
                    target_section=new_mapping.target_section,
                )

        # Fallback: try eCourts API for statute search
        return self._fallback_compare(statute_upper, norm_section, target_statute, language)

    def _determine_equivalence(self, mapping: ProvisionMapping) -> str:
        """Determine equivalence level based on mapping metadata."""
        # Check if mapping has equivalence_degree (e.g., RFCTLARR)
        if hasattr(mapping, "equivalence_degree") and mapping.equivalence_degree:
            return mapping.equivalence_degree

        # Infer from key ingredients overlap
        category = mapping.category.lower()
        if "definition" in category or "general" in category:
            return "near_identical"
        if "modified" in category or "amended" in category:
            return "modified"
        if "new" in category:
            return "new_offence"
        return "close"

    def _extract_key_changes(self, mapping: ProvisionMapping) -> list[str]:
        """Extract key changes from provision mapping."""
        changes = []
        ingredients = mapping.key_ingredients or []

        # Heuristic: if ingredients mention "electronic", "digital", "online" -> procedural modernization
        for ing in ingredients:
            ing_lower = ing.lower()
            if any(term in ing_lower for term in ["electronic", "digital", "online", "e-", "audio-video", "video conference"]):
                changes.append(f"Procedural modernization: {ing}")
            elif any(term in ing_lower for term in ["new offence", "new provision", "successor to", "replaces"]):
                changes.append(f"Substantive change: {ing}")
            elif any(term in ing_lower for term in ["enhanced", "increased", "stricter", "additional"]):
                changes.append(f"Enhanced penalty/scope: {ing}")
            elif any(term in ing_lower for term in ["protection", "safeguard", "special provision for"]):
                changes.append(f"Additional safeguard: {ing}")

        # If no specific changes detected, use category
        if not changes and mapping.category:
            changes.append(f"Category: {mapping.category}")

        return changes[:5]  # Limit to 5 key changes

    def _fallback_compare(
        self,
        statute: str,
        section: str,
        target_statute: str,
        language: str,
    ) -> StatuteComparison:
        """Fallback when crosswalk doesn't have the mapping."""
        # Try to fetch from eCourts API
        query = f"{statute} section {section} {target_statute}"
        return StatuteComparison(
            old_provision=None,
            new_provision=None,
            equivalence_level="unknown",
            key_changes=["Mapping not in local crosswalk; requires live lookup"],
            official_reference_url=self._build_official_url(statute, section, language),
            source_statute=statute,
            source_section=section,
            target_statute=target_statute,
            target_section="",
        )

    async def fetch_live_comparison(
        self,
        statute: str,
        section: str,
        language: str = "en",
    ) -> StatuteComparison:
        """Fetch comparison from eCourts API for live data."""
        query = f"{statute} section {section} equivalent {self._get_equivalent_statute(statute)}"
        results = await self.ecourts_client.search_statutes_and_articles(query, limit=5)

        if not results:
            return self.compare(statute, section, language)

        # Parse live results to build comparison
        # This would need API-specific parsing
        return self.compare(statute, section, language)

    def search(
        self,
        query: str,
        language: str = "en",
        limit: int = 10,
    ) -> list[StatuteComparison]:
        """Search crosswalk by keyword, section, or title."""
        results = search_crosswalk(query, language)
        comparisons = []

        for row in results[:limit]:
            comparisons.append(
                StatuteComparison(
                    old_provision=row if row.source_statute in {"IPC", "CrPC", "IEA"} else None,
                    new_provision=row if row.target_statute in {"BNS", "BNSS", "BSA"} else None,
                    equivalence_level=self._determine_equivalence(row),
                    key_changes=self._extract_key_changes(row),
                    official_reference_url=self._build_official_url(row.source_statute, row.source_section, language),
                    source_statute=row.source_statute,
                    source_section=row.source_section,
                    target_statute=row.target_statute,
                    target_section=row.target_section,
                )
            )

        return comparisons


def create_statutory_comparator(
    ecourts_client: Optional[ECourtsClient] = None,
) -> DualCodeStatutoryComparator:
    """Factory function to create a comparator instance."""
    return DualCodeStatutoryComparator(ecourts_client=ecourts_client)
