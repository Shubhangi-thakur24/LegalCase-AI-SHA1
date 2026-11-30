"""Statutory Crosswalk Lookup Tool.

Looks up deterministic crosswalk mappings between old (IPC/CrPC/IEA) 
and new (BNS/BNSS/BSA) statutes using the crosswalk table.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from backend.legal_sources.statutory_crosswalk import (
    ProvisionMapping,
    StatutoryEra,
    resolve_provision,
    search_crosswalk,
    get_constitution_article,
)


@dataclass
class CrosswalkEntry:
    """A crosswalk mapping entry."""
    source_statute: str
    source_section: str
    target_statute: str
    target_section: str
    offense_title: str
    hindi_title: str
    category: str
    key_ingredients: list[str]
    equivalence: str = "near-identical"  # near-identical, modified, new


def _infer_equivalence(mapping: ProvisionMapping) -> str:
    """Infer equivalence label from mapping metadata."""
    # Could be enhanced with explicit equivalence field in mapping
    title = mapping.offense_title.lower()
    if "successor" in title or "replaced" in title:
        return "modified"
    if "new" in title:
        return "new"
    return "near-identical"


def _mapping_to_entry(mapping: ProvisionMapping, direction: str) -> CrosswalkEntry:
    """Convert ProvisionMapping to CrosswalkEntry.
    
    Note: The mapping passed in is already oriented correctly:
    - For "old_to_new": mapping.source = old statute, mapping.target = new statute
    - For "new_to_old": mapping.source = new statute (already inverted), mapping.target = old statute
    """
    # In both cases, mapping.source is the statute you looked up
    return CrosswalkEntry(
        source_statute=mapping.source_statute,
        source_section=mapping.source_section,
        target_statute=mapping.target_statute,
        target_section=mapping.target_section,
        offense_title=mapping.offense_title,
        hindi_title=mapping.hindi_title,
        category=mapping.category,
        key_ingredients=mapping.key_ingredients,
        equivalence=_infer_equivalence(mapping),
    )


def lookup_statutory_crosswalk(statute: str, section: str) -> Optional[CrosswalkEntry]:
    """Look up the crosswalk mapping for a given statute and section.
    
    Args:
        statute: Statute code (e.g., "IPC", "CrPC", "IEA", "BNS", "BNSS", "BSA")
        section: Section number (e.g., "480", "437", "302", "154")
        
    Returns:
        CrosswalkEntry with bidirectional mapping, or None if not found.
    """
    statute_norm = statute.strip().upper()
    
    # Determine direction
    old_statutes = {"IPC", "CRPC", "IEA", "EVIDENCE ACT"}
    new_statutes = {"BNS", "BNSS", "BSA"}
    
    if statute_norm in old_statutes:
        # Old -> New
        mapping = resolve_provision(statute, section, StatutoryEra.NEW_2023)
        if mapping:
            return _mapping_to_entry(mapping, "old_to_new")
    elif statute_norm in new_statutes:
        # New -> Old
        mapping = resolve_provision(statute, section, StatutoryEra.OLD_HISTORIC)
        if mapping:
            return _mapping_to_entry(mapping, "new_to_old")
    
    return None


def search_crosswalk_entries(query: str) -> list[CrosswalkEntry]:
    """Search crosswalk by keyword, section, or title."""
    mappings = search_crosswalk(query)
    entries = []
    for m in mappings:
        entries.append(_mapping_to_entry(m, "old_to_new"))
        # Also add reverse mapping
        entries.append(_mapping_to_entry(m, "new_to_old"))
    return entries

