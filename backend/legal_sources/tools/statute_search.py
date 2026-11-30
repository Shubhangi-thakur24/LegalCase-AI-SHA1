"""Statute Search Tool.

Searches Open India Law corpus for statutory provisions matching a query.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.schemas import SearchFilters, SourceType


@dataclass
class StatuteHit:
    """A single statute search result."""
    act_id: str
    act_title: str
    section: str
    section_title: str
    snippet: str
    source_document_id: str
    year: Optional[int] = None


# Act ID normalization mapping
ACT_ID_MAP = {
    "bnss": "bnss-2023",
    "bnss-2023": "bnss-2023",
    "bns": "bns-2023",
    "bns-2023": "bns-2023",
    "bsa": "bsa-2023",
    "bsa-2023": "bsa-2023",
    "ipc": "ipc-1860",
    "ipc-1860": "ipc-1860",
    "crpc": "crpc-1973",
    "crpc-1973": "crpc-1973",
    "iea": "iea-1872",
    "iea-1872": "iea-1872",
    "evidence": "iea-1872",
    "evidence act": "iea-1872",
}


def _normalize_act_id(act: str) -> str:
    """Normalize act identifier to canonical form."""
    return ACT_ID_MAP.get(act.strip().lower(), act.strip().lower())


def _build_adapter() -> OpenIndiaLawSourceAdapter:
    """Build the Open India Law adapter."""
    from backend.legal_sources.schemas import SourceDescriptor, SourceType
    
    descriptor = SourceDescriptor(
        source_id="open_india_law",
        provider_class="OpenIndiaLawSourceAdapter",
        display_name="Open India Law (SC, HC, Legislation, Tribunals)",
        description="Primary Indian legal corpus from official government repositories",
        base_url="https://huggingface.co/datasets/vaquill/open-india-law",
        attribution="Vaquill AI / Open India Law (CC BY 4.0)",
        upstream_authority="India Code, Supreme Court of India, High Courts, Tribunals",
        source_type=SourceType.LEGISLATION,
        permits_import=True,
    )
    return OpenIndiaLawSourceAdapter(descriptor, enabled=True)


async def search_statutes(query: str) -> list[StatuteHit]:
    """Search for statutory provisions matching the query.
    
    Args:
        query: Search query (e.g., "BNSS bailable offence non-bailable")
        
    Returns:
        List of StatuteHit objects with act, section, title, and snippet.
    """
    adapter = _build_adapter()
    
    # Search with legislation filter
    filters = SearchFilters(
        document_type=SourceType.LEGISLATION,
    )
    
    page = await adapter.search(query=query, filters=filters, page=1, page_size=20)
    
    hits: list[StatuteHit] = []
    for result in page.results:
        # Extract section number from provision_reference or title
        section = "0"
        if result.provision_reference:
            import re
            match = re.search(r"Section\s+(\d+[A-Za-z]?)", result.provision_reference)
            if match:
                section = match.group(1)
        
        # Extract act title
        act_title = result.title
        if " — Section " in act_title:
            act_title = act_title.split(" — Section ")[0]
        
        # Determine act_id from source_document_id or title
        act_id = "unknown"
        if result.source_document_id:
            src_id = result.source_document_id
            # Handle "open:statute:..." format
            if src_id.startswith("open:"):
                src_id = src_id[5:]
            if "statute:" in src_id or "regulation:" in src_id:
                # Format: statute:ind_central_1973_02_sec_480_p0
                parts = src_id.split(":")[-1].split("_sec_")
                if len(parts) > 1:
                    act_id = parts[0]
                    if act_id.startswith("ind_"):
                        act_id = act_id[4:]  # Remove "ind_" prefix
        
        hit = StatuteHit(
            act_id=act_id,
            act_title=act_title,
            section=section,
            section_title=result.provision_reference or "",
            snippet=result.excerpt or "",
            source_document_id=result.source_document_id,
            year=int(result.document_date) if result.document_date and result.document_date.isdigit() else None,
        )
        hits.append(hit)
    
    return hits
