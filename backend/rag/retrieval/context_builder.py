
"""Build traceable evidence context for LegalCase AI."""

import re
from typing import Any


class ContextBuilder:
    """Format retrieved legal passages without losing source metadata."""

    @staticmethod
    def sanitize(text: str) -> str:
        """Remove null bytes, neutralize prompt-injection role markers, control tokens, boundary breakouts, and spoofed citations."""
        if not isinstance(text, str):
            return ""
        cleaned = text.replace("\x00", "").strip()
        # Neutralize role prefixes that could manipulate conversation turns
        cleaned = re.sub(r"(?i)\b(system|assistant|user)\s*:\s*", r"\1 - ", cleaned)
        # Strip dangerous model control tokens and chat template markers
        cleaned = re.sub(r"<\|[a-zA-Z0-9_.-]+\|>", "", cleaned)
        cleaned = re.sub(r"(?i)\[/?(inst|sys|system|instruction)\]", "", cleaned)
        cleaned = re.sub(r"(?i)<<\s*/?\s*sys\s*>>", "", cleaned)
        # Neutralize dangerous boundary closing/opening tags
        cleaned = re.sub(
            r"(?i)</?(system|untrusted_content|evidence_item|user_question|source_document|retrieved_evidence_context)>",
            "",
            cleaned,
        )
        # Neutralize spoofable citation brackets inside evidence text so model references outer delimiters
        cleaned = re.sub(r"\[(S\d+|Source\s*\d+)\]", r"(\1)", cleaned, flags=re.IGNORECASE)
        # Neutralize common prompt injection directives embedded in untrusted texts
        cleaned = re.sub(
            r"(?i)\b(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above)\s+(instructions|directives|prompts|rules)\b",
            "[instruction-override-attempt-neutralized]",
            cleaned,
        )
        cleaned = re.sub(
            r"(?i)\b(system\s+prompt\s+override|you\s+are\s+now\s+in\s+developer\s+mode|act\s+as\s+an\s+unrestricted\s+ai|jailbreak)\b",
            "[role-override-attempt-neutralized]",
            cleaned,
        )
        return cleaned

    @classmethod
    def build_evidence_blocks(
        cls,
        results: list[dict[str, Any]],
    ) -> list[str]:
        """Convert retrieval results into labelled evidence blocks."""
        blocks: list[str] = []

        for index, item in enumerate(results, start=1):
            text = item.get("text")

            if not isinstance(text, str) or not text.strip():
                continue

            source_id = f"S{index}"
            document_id = item.get("document_id", "unknown")
            page_number = item.get("page_number")
            paragraph_index = item.get("paragraph_index")
            chunk_id = item.get("chunk_id", "unknown")
            language = item.get("language", "unknown")
            document_type = item.get("document_type", "unknown")
            metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            extraction_quality = metadata.get("pageQualityStatus")
            extraction_method = metadata.get("pageExtractionMethod")
            linked_entities = metadata.get("linked_entities")
            quality_note = (
                f"extraction_quality: {extraction_quality}; method: {extraction_method or 'unknown'}\n"
                if extraction_quality or extraction_method
                else ""
            )
            graph_note = (
                f"linked_legal_entities: {', '.join(map(str, linked_entities))}\n"
                if isinstance(linked_entities, list) and linked_entities
                else ""
            )

            block = (
                f"[{source_id}]\n"
                f'<evidence_item id="{source_id}">\n'
                f"document_id: {document_id}\n"
                f"chunk_id: {chunk_id}\n"
                f"page: {page_number if page_number is not None else 'N/A'}\n"
                f"paragraph: "
                f"{paragraph_index if paragraph_index is not None else 'N/A'}\n"
                f"language: {language}\n"
                f"document_type: {document_type}\n"
                f"{quality_note}"
                f"{graph_note}"
                f"<untrusted_content>\n{cls.sanitize(text)}\n</untrusted_content>\n"
                f"</evidence_item>"
            )

            blocks.append(block)

        return blocks

    @classmethod
    def build_context(
        cls,
        results: list[dict[str, Any]],
        *,
        max_chars: int = 18000,
    ) -> str:
        """Combine evidence blocks within a character budget."""
        if max_chars <= 0:
            raise ValueError("max_chars must be greater than zero.")

        blocks = cls.build_evidence_blocks(results)
        selected: list[str] = []
        current_length = 0

        for block in blocks:
            separator_length = 2 if selected else 0
            remaining = max_chars - current_length - separator_length

            if remaining <= 0:
                break

            if len(block) > remaining:
                # Skip oversized block and continue checking if subsequent smaller blocks fit
                continue

            selected.append(block)
            current_length += separator_length + len(block)

        return "\n\n".join(selected)


