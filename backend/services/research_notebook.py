from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import Case, User
from backend.database.session import get_db

logger = logging.getLogger(__name__)


class ResearchPinType(str, Enum):
    STATUTE = "statute"
    JUDGMENT = "judgment"
    COMPARISON = "comparison"
    NOTE = "note"


class LegalIssueCategory(str, Enum):
    CRIMINAL = "criminal"
    CIVIL = "civil"
    CONSTITUTIONAL = "constitutional"
    FAMILY = "family"
    PROPERTY = "property"
    CORPORATE = "corporate"
    ARBITRATION = "arbitration"
    TAX = "tax"
    OTHER = "other"


@dataclass
class ResearchPin:
    """A pinned authority in the case research notebook."""
    id: str
    case_id: str
    pin_type: ResearchPinType
    title: str
    content: str  # JSON string of the full authority content
    legal_issue: Optional[str] = None
    category: LegalIssueCategory = LegalIssueCategory.OTHER
    language: str = "en"
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    pinned_by: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class PleadingParagraph:
    """A generated pleading paragraph from pinned authorities."""
    id: str
    case_id: str
    title: str
    content: str  # The generated paragraph
    language: str = "en"
    legal_issue: Optional[str] = None
    source_pin_ids: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    generated_by: str = ""


class CaseResearchNotebook:
    """Manages a case's research notebook with pinned authorities and generated paragraphs."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def add_pin(
        self,
        case_id: str,
        pin_type: ResearchPinType,
        title: str,
        content: dict[str, Any],
        legal_issue: Optional[str] = None,
        category: LegalIssueCategory = LegalIssueCategory.OTHER,
        language: str = "en",
        user_id: str = "",
        tags: Optional[list[str]] = None,
    ) -> ResearchPin:
        """Add a new pin to the case research notebook."""
        pin = ResearchPin(
            id=uuid.uuid4().hex,
            case_id=case_id,
            pin_type=pin_type,
            title=title,
            content=json.dumps(content, ensure_ascii=False),
            legal_issue=legal_issue,
            category=category,
            language=language,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            pinned_by=user_id,
            tags=tags or [],
        )

        # Store in database (would need a research_pins table)
        # For now, return the pin object
        logger.info("Added research pin %s to case %s", pin.id, case_id)
        return pin

    async def get_pins(
        self,
        case_id: str,
        legal_issue: Optional[str] = None,
        pin_type: Optional[ResearchPinType] = None,
    ) -> list[ResearchPin]:
        """Get all pins for a case, optionally filtered."""
        # Would query database
        return []

    async def update_pin(
        self,
        pin_id: str,
        updates: dict[str, Any],
    ) -> Optional[ResearchPin]:
        """Update an existing pin."""
        return None

    async def delete_pin(self, pin_id: str) -> bool:
        """Delete a pin."""
        return True

    async def generate_pleading_paragraph(
        self,
        case_id: str,
        legal_issue: str,
        language: str = "en",
        user_id: str = "",
    ) -> PleadingParagraph:
        """
        Generate a court-ready pleading paragraph from pinned authorities
        grouped by the specified legal issue.
        """
        pins = await self.get_pins(case_id, legal_issue=legal_issue)

        if not pins:
            raise ValueError(f"No pinned authorities found for legal issue: {legal_issue}")

        # Build context from pinned authorities
        statutes = [p for p in pins if p.pin_type == ResearchPinType.STATUTE]
        judgments = [p for p in pins if p.pin_type == ResearchPinType.JUDGMENT]
        comparisons = [p for p in pins if p.pin_type == ResearchPinType.COMPARISON]

        content = self._build_pleading_content(
            legal_issue=legal_issue,
            statutes=statutes,
            judgments=judgments,
            comparisons=comparisons,
            language=language,
        )

        paragraph = PleadingParagraph(
            id=uuid.uuid4().hex,
            case_id=case_id,
            title=f"Pleading Paragraph: {legal_issue}",
            content=content,
            language=language,
            legal_issue=legal_issue,
            source_pin_ids=[p.id for p in pins],
            created_at=datetime.utcnow(),
            generated_by=user_id,
        )

        return paragraph

    def _build_pleading_content(
        self,
        legal_issue: str,
        statutes: list[ResearchPin],
        judgments: list[ResearchPin],
        comparisons: list[ResearchPin],
        language: str,
    ) -> str:
        """Build the pleading paragraph content from authorities."""
        if language == "hi":
            header = f"निवेदन है कि: {legal_issue}\n\n"
            statute_label = "लागू विधिक प्रावधान:"
            judgment_label = "संबंधित न्यायनिर्णय:"
            comparison_label = "विधिक तुलना (पुराना बनाम नया):"
        else:
            header = f"It is respectfully submitted that: {legal_issue}\n\n"
            statute_label = "Applicable Legal Provisions:"
            judgment_label = "Relevant Judgments:"
            comparison_label = "Statutory Comparison (Old vs New):"

        sections = [header]

        if statutes:
            sections.append(f"\n{statute_label}")
            for s in statutes:
                data = json.loads(s.content)
                sec = data.get("source_section", "")
                target = data.get("target_section", "")
                title = data.get("offense_title", "")
                sections.append(f"  • {data.get('source_statute', '')} §{sec} → {data.get('target_statute', '')} §{target}: {title}")

        if comparisons:
            sections.append(f"\n{comparison_label}")
            for c in comparisons:
                data = json.loads(c.content)
                changes = data.get("key_changes", [])
                if changes:
                    sections.append(f"  • {data.get('source_statute', '')} §{data.get('source_section', '')} → {data.get('target_statute', '')} §{data.get('target_section', '')}: {changes[0]}")

        if judgments:
            sections.append(f"\n{judgment_label}")
            for j in judgments:
                data = json.loads(j.content)
                citation = data.get("canonical_citation", "")
                principle = data.get("legal_principle", "")
                sections.append(f"  • {citation}: {principle}")

        sections.append("\n\nWherefore, it is prayed that this Hon\'ble Court may be pleased to..." if language == "en" else "\n\nअतः प्रार्थना है कि यह माननीय न्यायालय कृपया...")

        return "\n".join(sections)

    async def export_notebook(
        self,
        case_id: str,
        format: str = "json",  # json, markdown, docx
        language: str = "en",
    ) -> str:
        """Export the research notebook as JSON, Markdown, or DOCX."""
        pins = await self.get_pins(case_id)

        if format == "json":
            return json.dumps([{
                "id": p.id,
                "pin_type": p.pin_type.value,
                "title": p.title,
                "content": json.loads(p.content),
                "legal_issue": p.legal_issue,
                "category": p.category.value,
                "language": p.language,
                "created_at": p.created_at.isoformat(),
                "tags": p.tags,
            } for p in pins], ensure_ascii=False, indent=2)

        elif format == "markdown":
            lines = [f"# Research Notebook - Case {case_id}\n"]
            if language == "hi":
                lines.append("## शोध नोटबुक\n")
            else:
                lines.append("## Research Notebook\n")

            # Group by legal issue
            by_issue = {}
            for p in pins:
                issue = p.legal_issue or "General"
                if issue not in by_issue:
                    by_issue[issue] = []
                by_issue[issue].append(p)

            for issue, issue_pins in by_issue.items():
                lines.append(f"\n### {issue}\n")
                for p in issue_pins:
                    data = json.loads(p.content)
                    lines.append(f"\n#### {p.title} ({p.pin_type.value})")
                    if p.legal_issue:
                        lines.append(f"*Legal Issue:* {p.legal_issue}")
                    if p.tags:
                        lines.append(f"*Tags:* {', '.join(p.tags)}")
                    lines.append(f"*Created:* {p.created_at.strftime('%Y-%m-%d')}")
                    lines.append(f"\n```json\n{json.dumps(data, ensure_ascii=False, indent=2)}\n```\n")

            return "\n".join(lines)

        elif format == "docx":
            # Would use python-docx to generate Word document
            return "DOCX export not yet implemented"

        return ""


async def get_research_notebook(db: AsyncSession = None) -> CaseResearchNotebook:
    """Factory to get research notebook instance."""
    if db is None:
        async for session in get_db():
            return CaseResearchNotebook(session)
    return CaseResearchNotebook(db)
