from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PleadingType(str, Enum):
    WRITTEN_STATEMENT = "written_statement"
    BAIL_APPLICATION_REGULAR = "bail_application_regular"
    BAIL_APPLICATION_ANTICIPATORY = "bail_application_anticipatory"
    LEGAL_NOTICE = "legal_notice"
    PLAINT = "plaint"
    AFFIDAVIT = "affidavit"
    INTERIM_APPLICATION = "interim_application"
    WRIT_PETITION = "writ_petition"
    REVISION_PETITION = "revision_petition"
    APPEAL = "appeal"


class ClauseType(str, Enum):
    CAUSE_TITLE = "cause_title"
    JURISDICTION = "jurisdiction"
    PARTIES = "parties"
    SYNOPSIS_DATES = "synopsis_dates"
    FACTS = "facts"
    GROUNDS = "grounds"
    LEGAL_PROVISIONS = "legal_provisions"
    PRAYER = "prayer"
    VERIFICATION = "verification"
    AFFIDAVIT_VERIFICATION = "affidavit_verification"
    ANNEXURES = "annexures"
    COURT_FEE = "court_fee"
    LIMITATION = "limitation"
    VALUATION = "valuation"


@dataclass
class Clause:
    clause_type: ClauseType
    title: str
    content: str
    required: bool = True
    order: int = 0
    depends_on: list[ClauseType] = field(default_factory=list)
    statutory_basis: str = ""
    alternatives: list[str] = field(default_factory=list)


@dataclass
class PleadingTemplate:
    pleading_type: PleadingType
    name: str
    description: str
    court_types: list[str]
    clauses: list[Clause]
    mandatory_clauses: list[ClauseType]
    optional_clauses: list[ClauseType] = field(default_factory=list)

    def get_ordered_clauses(self) -> list[Clause]:
        return sorted(self.clauses, key=lambda c: c.order)

    def get_clause(self, clause_type: ClauseType) -> Clause | None:
        for c in self.clauses:
            if c.clause_type == clause_type:
                return c
        return None


# Registry placeholder - full templates defined in separate module
PLEADING_TEMPLATES: dict[PleadingType, PleadingTemplate] = {}


def get_template(pleading_type: PleadingType) -> PleadingTemplate:
    return PLEADING_TEMPLATES[pleading_type]


def list_templates() -> list[dict[str, Any]]:
    return [
        {
            "type": pt.value,
            "name": t.name,
            "description": t.description,
            "court_types": t.court_types,
            "mandatory_clauses": [c.value for c in t.mandatory_clauses],
            "optional_clauses": [c.value for c in t.optional_clauses],
            "total_clauses": len(t.clauses),
        }
        for pt, t in PLEADING_TEMPLATES.items()
    ]


def validate_clause_coverage(
    pleading_type: PleadingType,
    provided_clauses: list[ClauseType]
) -> dict[str, Any]:
    template = get_template(pleading_type)
    mandatory = set(template.mandatory_clauses)
    provided = set(provided_clauses)
    missing = mandatory - provided
    extra = provided - mandatory - set(template.optional_clauses)
    return {
        "valid": len(missing) == 0,
        "missing_mandatory": [c.value for c in missing],
        "extra_unrecognized": [c.value for c in extra],
        "provided_count": len(provided),
        "mandatory_count": len(mandatory),
    }
