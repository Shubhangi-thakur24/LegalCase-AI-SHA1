"""Legal Sources Tool Registry.

Registers all available tools for the ReAct agent loop.
"""

from __future__ import annotations

from backend.legal_sources.tools.statute_search import search_statutes, StatuteHit
from backend.legal_sources.tools.statute_read import read_statute_section, StatuteSection, TruncatedResponse
from backend.legal_sources.tools.crosswalk import lookup_statutory_crosswalk, CrosswalkEntry

__all__ = [
    "search_statutes",
    "StatuteHit",
    "read_statute_section",
    "StatuteSection",
    "TruncatedResponse",
    "lookup_statutory_crosswalk",
    "CrosswalkEntry",
]

TOOL_REGISTRY = {
    "search_statutes": search_statutes,
    "read_statute_section": read_statute_section,
    "lookup_statutory_crosswalk": lookup_statutory_crosswalk,
}

TOOL_SCHEMAS = {
    "search_statutes": {
        "name": "search_statutes",
        "description": "Search for statutory provisions by keyword, act name, or legal concept. Returns matching sections with act, section number, and title.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query (e.g., BNSS bailable offence non-bailable, IPC murder, CrPC arrest)"}
            },
            "required": ["query"],
        },
    },
    "read_statute_section": {
        "name": "read_statute_section",
        "description": "Read the full text of a specific statutory section. Returns verbatim text with truncation metadata if section exceeds token budget.",
        "parameters": {
            "type": "object",
            "properties": {
                "act_id": {"type": "string", "description": "Act identifier (e.g., bnss-2023, ipc-1860, crpc-1973, bsa-2023)"},
                "section": {"type": "string", "description": "Section number (e.g., 480, 482, 302, 173)"},
            },
            "required": ["act_id", "section"],
        },
    },
    "lookup_statutory_crosswalk": {
        "name": "lookup_statutory_crosswalk",
        "description": "Look up the crosswalk mapping between old (IPC/CrPC/IEA) and new (BNS/BNSS/BSA) statutes, or vice versa.",
        "parameters": {
            "type": "object",
            "properties": {
                "statute": {"type": "string", "description": "Statute code (e.g., IPC, CrPC, IEA, BNS, BNSS, BSA)"},
                "section": {"type": "string", "description": "Section number (e.g., 480, 437, 302, 154)"},
            },
            "required": ["statute", "section"],
        },
    },
}
