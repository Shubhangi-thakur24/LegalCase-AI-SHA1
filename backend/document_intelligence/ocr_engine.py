"""OCR engine wrapper using existing implementation."""

from backend.documents import ocr_engine
from backend.documents.ocr_engine import (
    extract_image_text,
    extract_scanned_pdf_text,
    extract_image_object,
    OCRResult,
)


class OCREngine:
    """OCR engine for scanned documents."""

    def __init__(self, language: str = "eng+hin"):
        self.language = language

    def extract_from_image(self, file_path, language: str | None = None):
        return extract_image_text(file_path, language=language or self.language)

    def extract_from_scanned_pdf(self, file_path, language: str | None = None, dpi: int = 200):
        return extract_scanned_pdf_text(file_path, language=language or self.language, dpi=dpi)

    def extract_from_image_object(self, image, language: str | None = None):
        return extract_image_object(image, language=language or self.language)
