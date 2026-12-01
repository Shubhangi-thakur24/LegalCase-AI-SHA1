"""
Indian Legal Pleadings Package

Provides structured templates and LLM-powered drafting for:
- Written Statements (Order VIII CPC)
- Bail Applications (BNSS 480/482 - Regular & Anticipatory)
- Legal Notices (Section 80 CPC, Section 138 NI Act)
- Plaints (Order VII CPC)
- Affidavits (Oaths Act)
"""

from .templates import (
    PleadingType,
    ClauseType,
    Clause,
    PleadingTemplate,
    get_template,
    list_templates,
    validate_clause_coverage,
)
from .full_templates import *
from .drafter import (
    PleadingDrafter,
    PleadingDraft,
    ClauseDraft,
    get_pleading_drafter,
)

__all__ = [
    "PleadingType",
    "ClauseType",
    "Clause",
    "PleadingTemplate",
    "get_template",
    "list_templates",
    "validate_clause_coverage",
    "PleadingDrafter",
    "PleadingDraft",
    "ClauseDraft",
    "get_pleading_drafter",
]