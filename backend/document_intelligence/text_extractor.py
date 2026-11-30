"""Text extraction for the document intelligence module.

The work is done by ``backend.documents.processor``. That module holds
the one implementation of the rule this module used to break: a page
that carries a text layer is read from the text layer, and only the
pages that carry no usable text are read with optical character
recognition.

The earlier version of this module read a PDF with optical character
recognition whenever the native extraction returned anything at all,
which read every page a second time and threw away the native text of
the pages that had it. It is kept here only as the name the rest of the
code base already uses.
"""

from pathlib import Path

from backend.documents.processor import process_document


class TextExtractor:
    """Extract text from various document formats."""

    def __init__(self, language: str = "eng+hin"):
        self.language = language

    def extract_from_pdf(self, file_path: str | Path) -> dict:
        """Extract text from a PDF.

        The native text of the pages that carry a text layer is kept.
        Only the pages that carry no usable text are read with optical
        character recognition.
        """

        result = process_document(file_path, language=self.language)

        return {
            "text": result.text,
            "method": result.extraction_method,
            "page_count": result.page_count,
            "pages_with_text": result.pages_with_text,
            "metadata": result.metadata,
            "confidence": result.ocr_confidence,
            "word_count": result.ocr_word_count,
            "language": self.language,
        }

    def extract_from_image(self, file_path: str | Path) -> dict:
        """Extract text from an image using optical character recognition."""

        result = process_document(file_path, language=self.language)

        return {
            "text": result.text,
            "method": result.extraction_method,
            "confidence": result.ocr_confidence,
            "word_count": result.ocr_word_count,
            "language": self.language,
        }
