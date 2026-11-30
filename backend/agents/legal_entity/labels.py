"""The mapping between the model labels and the platform categories.

The legal NER model that is already in this repository names its spans
with twenty nine labels. The platform speaks in the categories of
``EntityCategory``. This module is the only place that knows how one
becomes the other, so that a change in the model does not reach into
the rest of the code.

A label that is not in the table is not dropped. It becomes
``OTHER``, and the mention is still reported.
"""

from __future__ import annotations

from backend.agents.legal_entity.schemas import EntityCategory

# The label the model gives a span, without its B or I prefix.
NER_LABEL_TO_CATEGORY: dict[str, EntityCategory] = {
    "CASE_NUMBER": EntityCategory.CASE_NUMBER,
    "COURT": EntityCategory.COURT,
    "DATE": EntityCategory.DATE,
    "GPE": EntityCategory.LOCATION,
    "JUDGE": EntityCategory.JUDGE,
    "LAWYER": EntityCategory.ADVOCATE,
    "ORG": EntityCategory.ORGANIZATION,
    "OTHER_PERSON": EntityCategory.PERSON,
    "PETITIONER": EntityCategory.LEGAL_ROLE,
    "RESPONDENT": EntityCategory.LEGAL_ROLE,
    "WITNESS": EntityCategory.LEGAL_ROLE,
    "PRECEDENT": EntityCategory.LEGAL_CITATION,
    "PROVISION": EntityCategory.LEGAL_SECTION,
    "STATUTE": EntityCategory.STATUTE,
}

# The legal role a person was mentioned in, when the model named one.
NER_LABEL_TO_ROLE: dict[str, str] = {
    "PETITIONER": "PETITIONER",
    "RESPONDENT": "RESPONDENT",
    "WITNESS": "WITNESS",
}


CATEGORY_TO_GRAPH_TYPE: dict[EntityCategory, str] = {
    EntityCategory.PERSON: "PERSON",
    EntityCategory.COURT: "COURT",
    EntityCategory.ORGANIZATION: "ORGANIZATION",
    EntityCategory.LOCATION: "LOCATION",
    EntityCategory.DATE: "DATE",
    EntityCategory.CASE_NUMBER: "CASE",
    EntityCategory.LEGAL_CITATION: "CASE",
    EntityCategory.STATUTE: "LAW",
    EntityCategory.LEGAL_SECTION: "LAW",
    EntityCategory.JUDGE: "PERSON",
    EntityCategory.ADVOCATE: "PERSON",
    EntityCategory.LEGAL_ROLE: "PERSON",
    EntityCategory.OFFENCE: "OTHER",
    EntityCategory.DOCUMENT_REFERENCE: "OTHER",
    EntityCategory.OTHER: "OTHER",
    EntityCategory.UNKNOWN: "OTHER",
}


def category_for_label(label: str) -> EntityCategory:
    """Return the category of a model label.

    The label may carry the B or I prefix of the BIO scheme. A label
    that is not known becomes ``OTHER``.
    """

    name = label[2:] if label[:2] in {"B-", "I-"} else label

    return NER_LABEL_TO_CATEGORY.get(name, EntityCategory.OTHER)


def role_for_label(label: str) -> str | None:
    """Return the legal role of a model label, when it names one."""

    name = label[2:] if label[:2] in {"B-", "I-"} else label

    return NER_LABEL_TO_ROLE.get(name)


def graph_type_for_category(category: EntityCategory) -> str:
    """Return the node type the graph uses for a category."""

    return CATEGORY_TO_GRAPH_TYPE.get(category, "OTHER")


__all__ = [
    "CATEGORY_TO_GRAPH_TYPE",
    "NER_LABEL_TO_CATEGORY",
    "NER_LABEL_TO_ROLE",
    "category_for_label",
    "graph_type_for_category",
    "role_for_label",
]
