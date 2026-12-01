"""The relations that the text itself supports.

Pehchaan does not read a document and decide who did what to whom. It
only records a relation when the text carries the word that states
it: an advocate "for" a party, two parties separated by the marker
that joins them in a cause title, a judge named at the head of a
cause.

A relation that the text does not state is not written down. A
relation that the text states but does not make plain is written down
with the uncertainty that is there, and never as a certainty.

Every relation carries the passage it was read from, so that a reader
can go back to the words and check it.
"""

from __future__ import annotations

import hashlib
import re
from typing import Iterable, Optional

from backend.agents.legal_entity.schemas import (
    ConfidenceKind,
    EntityCategory,
    LegalEntityRecord,
    LegalRelationshipRecord,
    RelationshipType,
)

# The text that states who represents whom.
REPRESENT_CUE = re.compile(
    r"\b(?:advocate|counsel)\s+for\b"
    r"|\bappearing\s+for\b"
    r"|\bon\s+behalf\s+of\b",
    re.IGNORECASE,
)

# The marker that joins the parties of a cause title.
AGAINST_CUE = re.compile(
    r"\bvs\.?\b|\bv\.\b|\bversus\b|बनाम",
    re.IGNORECASE,
)

# The head of a cause, where the bench is named.
BENCH_CUE = re.compile(
    r"\bcoram\b\s*:?|\bbefore\s*:",
    re.IGNORECASE,
)

# How far from the cue a person may stand and still be the one the
# cue is about.
REPRESENT_WINDOW = 160

# How far the head of a cause may sit from the case it names.
CASE_WINDOW = 600

# The roles that may stand on either side of a cause title.
FILING_ROLES = {"PETITIONER", "RESPONDENT"}


def _identifier(*parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()

    return f"rel-{digest[:16]}"


def _on_page(
    entities: Iterable[LegalEntityRecord],
    page_number: Optional[int],
) -> list[LegalEntityRecord]:
    return [
        entity
        for entity in entities
        if entity.page_number == page_number
    ]


def _nearest_before(
    entities: list[LegalEntityRecord],
    position: int,
) -> Optional[LegalEntityRecord]:
    """Return the entity that ends closest before a position."""

    before = [entity for entity in entities if entity.end <= position]

    if not before:
        return None

    return max(before, key=lambda entity: entity.end)


def _nearest_after(
    entities: list[LegalEntityRecord],
    position: int,
) -> Optional[LegalEntityRecord]:
    """Return the entity that starts closest after a position."""

    after = [entity for entity in entities if entity.start >= position]

    if not after:
        return None

    return min(after, key=lambda entity: entity.start)


def _evidence(text: str, start: int, end: int, limit: int = 400) -> str:
    """Return the passage around a match, with its whitespace collapsed."""

    left = max(0, start - limit // 2)
    right = min(len(text), end + limit // 2)

    return " ".join(text[left:right].split())


def _represented_by(
    entities: list[LegalEntityRecord],
    text: str,
    page_number: Optional[int],
) -> tuple[list[LegalRelationshipRecord], list[str]]:
    """Read the relation an advocate has to the party they act for."""

    relations: list[LegalRelationshipRecord] = []
    warnings: list[str] = []

    advocates = [
        entity
        for entity in entities
        if entity.category == EntityCategory.ADVOCATE
    ]
    parties = [
        entity
        for entity in entities
        if entity.category == EntityCategory.LEGAL_ROLE
    ]

    for match in REPRESENT_CUE.finditer(text):
        advocate = _nearest_before(advocates, match.end())

        if advocate is None or advocate.end < match.start() - REPRESENT_WINDOW:
            continue

        party = _nearest_after(parties, match.end())

        if party is None or party.start > match.end() + REPRESENT_WINDOW:
            warnings.append(
                "A phrase stated that a party is represented, but the "
                "party it names was not found."
            )
            continue

        if party.entity_id == advocate.entity_id:
            continue

        relations.append(
            LegalRelationshipRecord(
                relationship_id=_identifier(
                    RelationshipType.REPRESENTED_BY.value,
                    advocate.entity_id,
                    party.entity_id,
                    str(page_number),
                ),
                relationship_type=RelationshipType.REPRESENTED_BY,
                subject_entity_id=advocate.entity_id,
                object_entity_id=party.entity_id,
                document_id=advocate.document_id,
                page_number=page_number,
                chunk_id=advocate.chunk_id,
                evidence_text=_evidence(text, match.start(), match.end()),
                extraction_method="cue_grounded:represent",
                confidence=None,
                confidence_kind=ConfidenceKind.CUE_GROUNDED,
                uncertainty=(
                    "The text states that the advocate acts for the party. "
                    "The scope of the retainer is not stated."
                ),
            )
        )

    return relations, warnings


def _filed_against(
    entities: list[LegalEntityRecord],
    text: str,
    page_number: Optional[int],
) -> tuple[list[LegalRelationshipRecord], list[str]]:
    """Read the parties of a cause title and the case they belong to."""

    relations: list[LegalRelationshipRecord] = []
    warnings: list[str] = []

    parties = [
        entity
        for entity in entities
        if entity.category == EntityCategory.LEGAL_ROLE
    ]
    cases = [
        entity
        for entity in entities
        if entity.category
        in {EntityCategory.CASE_NUMBER, EntityCategory.LEGAL_CITATION}
    ]

    for match in AGAINST_CUE.finditer(text):
        left = _nearest_before(parties, match.start())
        right = _nearest_after(parties, match.end())

        if left is None or right is None:
            continue

        if left.role is None or right.role is None:
            warnings.append(
                "A cause title names two parties, but the role of one of "
                "them is not stated, so no relation was recorded."
            )
            continue

        if left.role == right.role:
            warnings.append(
                "A cause title names two parties in the same role, so no "
                "relation was recorded between them."
            )
            continue

        if left.role not in FILING_ROLES or right.role not in FILING_ROLES:
            continue

        relations.append(
            LegalRelationshipRecord(
                relationship_id=_identifier(
                    RelationshipType.FILED_AGAINST.value,
                    left.entity_id,
                    right.entity_id,
                    str(page_number),
                ),
                relationship_type=RelationshipType.FILED_AGAINST,
                subject_entity_id=left.entity_id,
                object_entity_id=right.entity_id,
                document_id=left.document_id,
                page_number=page_number,
                chunk_id=left.chunk_id,
                evidence_text=_evidence(text, match.start(), match.end()),
                extraction_method="cue_grounded:cause_title",
                confidence=None,
                confidence_kind=ConfidenceKind.CUE_GROUNDED,
                uncertainty=(
                    "The direction of the relation follows the order of the "
                    "parties in the cause title."
                ),
            )
        )

        case = next(
            (
                entity
                for entity in cases
                if left.end <= entity.start and entity.end <= right.start
            ),
            None,
        )

        if case is not None:
            relations.append(
                LegalRelationshipRecord(
                    relationship_id=_identifier(
                        RelationshipType.PARTY_TO_CASE.value,
                        left.entity_id,
                        case.entity_id,
                        str(page_number),
                    ),
                    relationship_type=RelationshipType.PARTY_TO_CASE,
                    subject_entity_id=left.entity_id,
                    object_entity_id=case.entity_id,
                    document_id=left.document_id,
                    page_number=page_number,
                    chunk_id=left.chunk_id,
                    evidence_text=_evidence(
                        text,
                        left.start,
                        right.start,
                    ),
                    extraction_method="cue_grounded:cause_title",
                    confidence=None,
                    confidence_kind=ConfidenceKind.CUE_GROUNDED,
                    uncertainty=(
                        "The party and the case number are named in the "
                        "same cause title."
                    ),
                )
            )

    return relations, warnings


def _presided_over(
    entities: list[LegalEntityRecord],
    text: str,
    page_number: Optional[int],
) -> tuple[list[LegalRelationshipRecord], list[str]]:
    """Read the relation a judge has to the cause named at the head."""

    relations: list[LegalRelationshipRecord] = []
    warnings: list[str] = []

    judges = [
        entity
        for entity in entities
        if entity.category == EntityCategory.JUDGE
    ]
    cases = [
        entity
        for entity in entities
        if entity.category
        in {EntityCategory.CASE_NUMBER, EntityCategory.LEGAL_CITATION}
    ]

    for match in BENCH_CUE.finditer(text):
        judge = _nearest_after(judges, match.end())

        if judge is None or judge.start > match.end() + REPRESENT_WINDOW:
            continue

        case = _nearest_before(cases, judge.start)

        if case is None or case.end < match.start() - CASE_WINDOW:
            warnings.append(
                "A bench is named, but the cause it sits at was not found."
            )
            continue

        relations.append(
            LegalRelationshipRecord(
                relationship_id=_identifier(
                    RelationshipType.PRESIDED_OVER.value,
                    judge.entity_id,
                    case.entity_id,
                    str(page_number),
                ),
                relationship_type=RelationshipType.PRESIDED_OVER,
                subject_entity_id=judge.entity_id,
                object_entity_id=case.entity_id,
                document_id=judge.document_id,
                page_number=page_number,
                chunk_id=judge.chunk_id,
                evidence_text=_evidence(text, match.start(), match.end()),
                extraction_method="cue_grounded:bench",
                confidence=None,
                confidence_kind=ConfidenceKind.CUE_GROUNDED,
                uncertainty=(
                    "The bench is named at the head of the cause. Whether "
                    "the judge heard the whole of it is not stated."
                ),
            )
        )

    return relations, warnings


def extract_relationships(
    entities: list[LegalEntityRecord],
    page_texts: dict[Optional[int], str],
) -> tuple[list[LegalRelationshipRecord], list[str]]:
    """Read the relations the text of a document states.

    The relations are read page by page, because a page is the
    smallest piece of the text whose reading can be checked. A
    relation is returned once, however many times the same words
    state it.
    """

    relations: list[LegalRelationshipRecord] = []
    warnings: list[str] = []
    seen: set[tuple[str, str, str, Optional[int]]] = set()

    for page_number, text in page_texts.items():
        if not text.strip():
            continue

        page_entities = _on_page(entities, page_number)

        for rule in (_represented_by, _filed_against, _presided_over):
            found, rule_warnings = rule(page_entities, text, page_number)

            for relation in found:
                key = (
                    relation.relationship_type.value,
                    relation.subject_entity_id,
                    relation.object_entity_id or relation.object_value or "",
                    relation.page_number,
                )

                if key in seen:
                    continue

                seen.add(key)
                relations.append(relation)

            warnings.extend(rule_warnings)

    return relations, warnings


__all__ = [
    "AGAINST_CUE",
    "BENCH_CUE",
    "REPRESENT_CUE",
    "extract_relationships",
]
