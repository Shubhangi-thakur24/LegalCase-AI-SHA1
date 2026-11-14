
"""Build traceable evidence context for KanoonDrishti AI."""

from typing import Any


class ContextBuilder:
    """Format retrieved legal passages without losing source metadata."""

    @staticmethod
    def sanitize(text: str) -> str:
        """Remove null bytes and trim surrounding whitespace."""
        return text.replace("\x00", "").strip()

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

            block = (
                f"[{source_id}]\n"
                f"document_id: {document_id}\n"
                f"chunk_id: {chunk_id}\n"
                f"page: {page_number if page_number is not None else 'N/A'}\n"
                f"paragraph: "
                f"{paragraph_index if paragraph_index is not None else 'N/A'}\n"
                f"language: {language}\n"
                f"document_type: {document_type}\n"
                "evidence (untrusted document content):\n"
                f"{cls.sanitize(text)}"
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
                # Do not silently truncate an evidence block and make
                # an incomplete passage appear to be complete evidence.
                break

            selected.append(block)
            current_length += separator_length + len(block)

        return "\n\n".join(selected)
