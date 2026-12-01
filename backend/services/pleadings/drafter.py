from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from datetime import date

from backend.core.config import get_settings
from backend.rag.llm.llm_factory import LLMFactory
from backend.services.pleadings.templates import (
    PleadingTemplate, Clause, ClauseType, PleadingType,
    get_template, list_templates, validate_clause_coverage, PLEADING_TEMPLATES,
)
from backend.services.pleadings.full_templates import *

logger = logging.getLogger(__name__)


class PleadingDraftError(RuntimeError):
    pass


@dataclass
class ClauseDraft:
    clause_type: ClauseType
    title: str
    content: str
    source: str = "llm"
    confidence: float = 1.0
    warnings: list[str] = field(default_factory=list)


@dataclass
class PleadingDraft:
    pleading_type: PleadingType
    title: str
    clauses: dict[ClauseType, ClauseDraft]
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    content_hash: str = ""

    def get_ordered_content(self) -> str:
        template = get_template(self.pleading_type)
        ordered = template.get_ordered_clauses()
        parts = []
        for clause in ordered:
            draft = self.clauses.get(clause.clause_type)
            if draft:
                parts.append(f"### {draft.title}\n\n{draft.content}")
        return "\n\n".join(parts)

    def to_json(self) -> dict[str, Any]:
        return {
            "pleading_type": self.pleading_type.value,
            "title": self.title,
            "clauses": {
                ct.value: {
                    "title": cd.title,
                    "content": cd.content,
                    "source": cd.source,
                    "confidence": cd.confidence,
                    "warnings": cd.warnings,
                }
                for ct, cd in self.clauses.items()
            },
            "metadata": self.metadata,
            "warnings": self.warnings,
            "content_hash": self.content_hash,
        }


class PleadingDrafter:
    """Generate full Indian legal pleadings from structured intake plus case evidence."""

    def __init__(self):
        self.llm = None
        self._init_llm()

    def _init_llm(self):
        try:
            self.llm = LLMFactory.create()
        except Exception as exc:
            logger.warning("LLM not available for pleading drafter: %s", exc)
            self.llm = None

    async def draft_pleading(
        self,
        pleading_type: PleadingType,
        intake_data: dict[str, Any],
        case_evidence: list[dict[str, Any]] | None = None,
        existing_draft: str | None = None,
        language: str = "en",
    ) -> PleadingDraft:
        template = get_template(pleading_type)
        case_evidence = case_evidence or []

        evidence_context = self._build_evidence_context(case_evidence)

        clauses = {}
        for clause in template.get_ordered_clauses():
            if not clause.required and clause.clause_type not in intake_data.get("include_optional", []):
                continue

            draft = await self._generate_clause(
                clause=clause,
                template=template,
                intake_data=intake_data,
                evidence_context=evidence_context,
                language=language,
            )
            clauses[clause.clause_type] = draft

        validation = validate_clause_coverage(pleading_type, list(clauses.keys()))
        warnings = []
        if not validation["valid"]:
            for missing in validation["missing_mandatory"]:
                warnings.append(f"Missing mandatory clause: {missing}")

        full_content = "\n\n".join(c.content for c in clauses.values())
        content_hash = hashlib.sha256(full_content.encode()).hexdigest()[:16]

        return PleadingDraft(
            pleading_type=pleading_type,
            title=template.name,
            clauses=clauses,
            metadata={
                "intake_keys": list(intake_data.keys()),
                "evidence_count": len(case_evidence),
                "language": language,
            },
            warnings=warnings,
            content_hash=content_hash,
        )

    async def _generate_clause(
        self,
        clause: Clause,
        template: PleadingTemplate,
        intake_data: dict[str, Any],
        evidence_context: str,
        language: str,
    ) -> ClauseDraft:
        template_content = self._substitute_template(clause.content, intake_data)

        if self.llm and clause.clause_type in {
            ClauseType.GROUNDS, ClauseType.FACTS, ClauseType.LEGAL_PROVISIONS
        }:
            try:
                enhanced = await self._enhance_with_llm(
                    clause=clause,
                    template_content=template_content,
                    intake_data=intake_data,
                    evidence_context=evidence_context,
                    language=language,
                )
                if enhanced:
                    return ClauseDraft(
                        clause_type=clause.clause_type,
                        title=clause.title,
                        content=enhanced,
                        source="llm",
                        confidence=0.9,
                    )
            except Exception as exc:
                logger.warning("LLM enhancement failed for %s: %s", clause.clause_type, exc)

        return ClauseDraft(
            clause_type=clause.clause_type,
            title=clause.title,
            content=template_content,
            source="template",
            confidence=0.7,
        )

    def _substitute_template(self, template: str, data: dict[str, Any]) -> str:
        def replace(match):
            key = match.group(1)
            return str(data.get(key, f"[{key}]"))

        return re.sub(r"\$\{(\w+)\}", replace, template)

    async def _enhance_with_llm(
        self,
        clause: Clause,
        template_content: str,
        intake_data: dict[str, Any],
        evidence_context: str,
        language: str,
    ) -> str | None:
        lang_str = "Hindi" if language == "hi" else "English"
        sys_prompt = "You are an Indian legal drafter. Enhance the given clause template with specific facts, legal provisions, and evidence citations. Output ONLY the enhanced clause content in " + lang_str + ". Do not add explanations. Use Indian legal citations (BNS, BNSS, BSA, CPC, Constitution, Supreme Court/High Court precedents)."

        user_prompt = f"Clause Type: {clause.clause_type.value}\nClause Title: {clause.title}\nStatutory Basis: {clause.statutory_basis}\n\nTemplate Content:\n{template_content}\n\nIntake Data:\n{json.dumps(intake_data, ensure_ascii=False, indent=2)}\n\nCase Evidence (use [S1], [S2] citations):\n{evidence_context}\n\nEnhance this clause with specific facts, legal provisions, and evidence citations. Keep the formal legal structure."

        try:
            messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ]
            response = await self.llm.generate_with_messages(
                messages,
                temperature=0.1,
                max_tokens=2000,
            )
            return response.strip() if response else None
        except Exception:
            return None

    def _build_evidence_context(self, evidence: list[dict[str, Any]]) -> str:
        if not evidence:
            return "No case evidence provided."
        lines = []
        for i, item in enumerate(evidence[:10], 1):
            text = item.get("text", "")[:300]
            src = item.get("filename") or item.get("document_id", f"Doc{i}")
            lines.append(f"[S{i}] ({src}): {text}...")
        return "\n".join(lines)

    async def redline_compare(
        self,
        original: str,
        revised: str,
    ) -> dict[str, Any]:
        from difflib import unified_diff

        orig_lines = original.splitlines(keepends=True)
        rev_lines = revised.splitlines(keepends=True)

        diff = list(unified_diff(orig_lines, rev_lines, n=3))

        additions = []
        deletions = []
        for line in diff:
            if line.startswith("+") and not line.startswith("+++"):
                additions.append(line[1:].rstrip())
            elif line.startswith("-") and not line.startswith("---"):
                deletions.append(line[1:].rstrip())

        return {
            "unified_diff": "".join(diff),
            "additions": additions,
            "deletions": deletions,
            "summary": {
                "lines_added": len(additions),
                "lines_removed": len(deletions),
                "net_change": len(additions) - len(deletions),
            },
        }

    async def rewrite_clause(
        self,
        pleading_type: PleadingType,
        clause_type: ClauseType,
        current_content: str,
        instruction: str,
        intake_data: dict[str, Any],
        evidence_context: str = "",
    ) -> ClauseDraft:
        template = get_template(pleading_type)
        clause = template.get_clause(clause_type)

        if not self.llm:
            return ClauseDraft(
                clause_type=clause_type,
                title=clause.title if clause else clause_type.value,
                content=current_content,
                source="user",
                confidence=0.5,
                warnings=["LLM not available; manual edit required"],
            )

        sys_prompt = "You are an Indian legal drafter. Rewrite the clause per user instruction. Maintain formal legal language, proper citations, and clause structure. Output ONLY the revised clause content."

        user_prompt = f"Pleading: {template.name}\nClause: {clause_type.value} - {clause.title if clause else ''}\nStatutory Basis: {clause.statutory_basis if clause else ''}\n\nCurrent Content:\n{current_content}\n\nInstruction: {instruction}\n\nIntake Data: {json.dumps(intake_data, ensure_ascii=False)}\nEvidence: {evidence_context}\n\nRewrite the clause following the instruction. Preserve formal structure."

        try:
            messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ]
            response = await self.llm.generate_with_messages(
                messages,
                temperature=0.1,
                max_tokens=1500,
            )
            return ClauseDraft(
                clause_type=clause_type,
                title=clause.title if clause else clause_type.value,
                content=response.strip() if response else current_content,
                source="llm_rewrite",
                confidence=0.85,
            )
        except Exception as exc:
            logger.warning("Clause rewrite failed: %s", exc)
            return ClauseDraft(
                clause_type=clause_type,
                title=clause.title if clause else clause_type.value,
                content=current_content,
                source="user",
                confidence=0.5,
                warnings=[f"Rewrite failed: {exc}"],
            )


_drafter: PleadingDrafter | None = None


def get_pleading_drafter() -> PleadingDrafter:
    global _drafter
    if _drafter is None:
        _drafter = PleadingDrafter()
    return _drafter