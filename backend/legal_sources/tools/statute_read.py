"""Statute Read Tool.

Reads full text of a specific statutory section with truncation support.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional
import re

from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.schemas import SearchFilters, SourceType


@dataclass
class StatuteSection:
    """Full text of a statutory section."""
    act_id: str
    act_title: str
    section: str
    section_title: str
    text: str
    source_document_id: str
    year: Optional[int] = None
    chapter: Optional[str] = None
    metadata: dict[str, Any] = None


@dataclass
class TruncatedResponse:
    """Response when section text exceeds token budget."""
    truncated: bool = True
    retrieved_up_to: str = ""
    remaining_subsections: str = ""
    partial_text: str = ""
    act_id: str = ""
    act_title: str = ""
    section: str = ""
    section_title: str = ""
    source_document_id: str = ""


# Token budget for section text (roughly 8000 chars ~ 2000 tokens)
SECTION_TOKEN_BUDGET = 8000


def _normalize_act_id(act: str) -> str:
    """Normalize act identifier to canonical form."""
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


def _slice_at_paragraph_boundary(text: str, max_chars: int) -> tuple[str, str, str]:
    """Slice text at paragraph boundary before max_chars.
    
    Returns:
        Included text, remaining text, and the boundary used.
    """
    if len(text) <= max_chars:
        return text, "", "complete section"
    
    # Find last paragraph break before max_chars
    truncated_text = text[:max_chars]
    last_break = max(truncated_text.rfind("\n\n"), truncated_text.rfind("\n"))
    
    if last_break > max_chars * 0.5:  # Only use paragraph break if it"s not too early
        included = text[:last_break].rstrip()
        remaining = text[last_break:].lstrip()
        boundary = "paragraph boundary"
    else:
        # Fall back to sentence boundary
        last_period = truncated_text.rfind(". ")
        if last_period > max_chars * 0.5:
            included = text[:last_period + 1].rstrip()
            remaining = text[last_period + 1:].lstrip()
            boundary = "sentence boundary"
        else:
            # Hard cut with ellipsis
            included = text[:max_chars - 3] + "..."
            remaining = text[max_chars - 3:]
            boundary = "character limit"
    
    return included, remaining, boundary


def _extract_subsection_info(included: str, remaining: str, boundary: str) -> tuple[str, str]:
    """Describe subsection markers on either side of the actual cut."""
    def markers(text: str) -> list[str]:
        return list(dict.fromkeys(re.findall(r"\(([1-9]\d*)\)", text)))

    retrieved, later = markers(included), markers(remaining)
    retrieved_up_to = f"sub-section ({retrieved[-1]})" if retrieved else boundary
    if len(later) > 1 and all(int(b) == int(a) + 1 for a, b in zip(later, later[1:])):
        remaining_subsections = f"({later[0]})-({later[-1]})"
    else:
        remaining_subsections = ", ".join(f"({item})" for item in later) or "not identified"
    return retrieved_up_to, remaining_subsections


async def read_statute_section(act_id: str, section: str) -> StatuteSection | TruncatedResponse:
    """Read the full text of a specific statutory section.
    
    Args:
        act_id: Act identifier (e.g., "bnss-2023", "ipc-1860", "crpc-1973", "bsa-2023")
        section: Section number (e.g., "480", "482", "302", "173")
        
    Returns:
        StatuteSection with full text, or TruncatedResponse if text exceeds budget.
    """
    adapter = _build_adapter()
    norm_act_id = _normalize_act_id(act_id)
    
    # Search for the specific section
    query = f"section {section} {norm_act_id}"
    filters = SearchFilters(
        document_type=SourceType.LEGISLATION,
    )
    
    page = await adapter.search(query=query, filters=filters, page=1, page_size=5)
    
    # Find exact section match
    target_doc = None
    for result in page.results:
        reference = " ".join(filter(None, [
            getattr(result, "provision_reference", None),
            getattr(result, "title", None),
        ]))
        source_id = getattr(result, "source_document_id", "") or ""
        exact_reference = re.search(rf"\bsection\s+{re.escape(section)}(?![\w])", reference, re.I)
        exact_source_id = re.search(rf"(?:_s|_sec_){re.escape(section)}(?:_p\d+)?$", source_id, re.I)
        if exact_reference or exact_source_id:
            target_doc = result
            break
    
    if not target_doc:
        raise ValueError(f"Section {section} not found in {act_id}")
    
    # Fetch full document content
    detail = await adapter.get_document(target_doc.source_document_id)
    content = await adapter.get_content(target_doc.source_document_id)
    
    full_text = content.text or ""
    
    # Check if truncation needed
    if len(full_text) > SECTION_TOKEN_BUDGET:
        included_text, remaining_text, boundary = _slice_at_paragraph_boundary(full_text, SECTION_TOKEN_BUDGET)
        retrieved_up_to, remaining_subsections = _extract_subsection_info(
            included_text, remaining_text, boundary
        )
        
        return TruncatedResponse(
            truncated=True,
            retrieved_up_to=retrieved_up_to,
            remaining_subsections=remaining_subsections,
            partial_text=included_text,
            act_id=norm_act_id,
            act_title=detail.title,
            section=section,
            section_title=detail.provision_reference or "",
            source_document_id=detail.source_document_id,
        )
    
    return StatuteSection(
        act_id=norm_act_id,
        act_title=detail.title,
        section=section,
        section_title=detail.provision_reference or "",
        text=full_text,
        source_document_id=detail.source_document_id,
        year=int(detail.document_date) if detail.document_date and detail.document_date.isdigit() else None,
        chapter=None,
        metadata=detail.raw_metadata or {},
    )
