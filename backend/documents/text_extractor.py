
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz


@dataclass(frozen=True)
class PDFExtractionResult:
    text: str
    page_count: int
    pages_with_text: int
    pages_without_text: tuple[int, ...]
    metadata: dict[str, str | None]
    page_texts: tuple[str, ...]

def extract_pdf_text(
    file_path: str | Path,
    max_pages: int | None = None,
) -> PDFExtractionResult:
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("PDF file not found")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")

    try:
        with fitz.open(path) as document:
            if document.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")

            raw_metadata = document.metadata or {}
            metadata: dict[str, str | None] = {
                "title": raw_metadata.get("title") if raw_metadata.get("title") not in (None, "") else None,
                "author": raw_metadata.get("author") if raw_metadata.get("author") not in (None, "") else None,
                "subject": raw_metadata.get("subject") if raw_metadata.get("subject") not in (None, "") else None,
                "keywords": raw_metadata.get("keywords") if raw_metadata.get("keywords") not in (None, "") else None,
                "creator": raw_metadata.get("creator") if raw_metadata.get("creator") not in (None, "") else None,
                "producer": raw_metadata.get("producer") if raw_metadata.get("producer") not in (None, "") else None,
                "creation_date": raw_metadata.get("creationDate") if raw_metadata.get("creationDate") not in (None, "") else None,
                "modification_date": raw_metadata.get("modDate") if raw_metadata.get("modDate") not in (None, "") else None,
                "format": raw_metadata.get("format") if raw_metadata.get("format") not in (None, "") else None,
            }

            page_texts = []
            pages_with_text = 0
            pages_without_text = []

            total_pages = len(document)
            limit = min(total_pages, max_pages) if max_pages is not None else total_pages

            for page_number in range(1, limit + 1):
                page = document[page_number - 1]
                extracted_text = page.get_text("text")
                if not isinstance(extracted_text, str):
                    raise TypeError("Expected PDF page text to be a string")
                page_text = extracted_text.strip()
                page_texts.append(page_text)

                if page_text:
                    pages_with_text += 1
                else:
                    pages_without_text.append(page_number)

            return PDFExtractionResult(
                text="\n\n".join(page_texts),
                page_count=total_pages,
                pages_with_text=pages_with_text,
                pages_without_text=tuple(pages_without_text),
                metadata=metadata,
                page_texts=tuple(page_texts),
            )

    except fitz.FileDataError as exc:
        raise ValueError("The PDF file is invalid or corrupted") from exc
